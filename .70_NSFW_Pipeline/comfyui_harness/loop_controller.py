from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from comfyui_harness.consistency import check_output
from comfyui_harness.db import MigaDB
from comfyui_harness.dispatcher import build_workflow, dispatch
from comfyui_harness.poller import poll
from comfyui_harness.registry import HarnessRegistry, WorkflowRecipe
from comfyui_harness.scorer import score_output

CFG_MAX = 7.5
CFG_STEP = 0.5
SEED_VARY = 1000


@dataclass
class LoopConfig:
    ethnicity: str
    act: str
    checkpoint_family: str = "Pony_PMP6"
    seeds: list[int] = field(default_factory=lambda: [4000, 4001, 4002])
    max_iterations: int = 5
    plateau_delta: float = 0.5
    plateau_window: int = 2
    target_grade: str = "A"  # stop when this grade or better is reached
    scene_tags: str = ""


@dataclass
class LoopResult:
    best_run_id: int
    best_score: float
    best_grade: str
    best_png: Path
    iterations: int
    stopped_reason: str  # 'target_reached'|'plateau'|'max_iterations'|'hard_fail'|'no_outputs'


# Grade ordering for comparison
_GRADE_ORDER = {"S": 6, "A": 5, "B": 4, "C": 3, "D": 2, "F": 1}

_TARGET_SCORE = {"S": 9.0, "A": 7.5, "B": 6.0, "C": 4.5, "D": 3.0, "F": 0.0}


class LoopController:
    def __init__(
        self,
        config: LoopConfig,
        registry: HarnessRegistry,
        db: MigaDB,
        session_name: str,
    ) -> None:
        self.config = config
        self.registry = registry
        self.db = db
        self.session_name = session_name
        self._recipe: WorkflowRecipe | None = None

    def _get_recipe(self) -> WorkflowRecipe:
        if self._recipe is None:
            self._recipe = self.registry.get_recipe(
                self.config.ethnicity,
                self.config.act,
                self.config.checkpoint_family,
            )
        return self._recipe

    def run(self) -> LoopResult:
        cfg = self.config
        recipe = self._get_recipe()
        target_numeric = _TARGET_SCORE.get(cfg.target_grade, 7.5)

        best_run_id = -1
        best_score = -1.0
        best_grade = "F"
        best_png: Path | None = None
        iteration = 0
        stopped_reason = "max_iterations"

        current_cfg = recipe.cfg
        seeds = list(cfg.seeds)

        while iteration < cfg.max_iterations:
            seed = seeds[iteration % len(seeds)] if seeds else 4000 + iteration

            # Insert run record
            run_id = self.db.insert_run(
                run_name=f"{self.session_name}_iter{iteration}",
                positive_prompt=recipe.positive_prompt,
                negative_prompt=recipe.negative_prompt,
                seed=seed,
                cfg_scale=current_cfg,
                steps=recipe.steps,
                sampler=recipe.sampler,
                lora_stack_json=json.dumps(recipe.loras),
                session_name=self.session_name,
            )
            self.db.update_run_status(run_id, "running")

            # Build and dispatch workflow
            workflow = build_workflow(
                recipe,
                seed=seed,
                scene_tags=cfg.scene_tags,
                output_prefix=f"harness/{cfg.ethnicity}_{cfg.act}_s{seed}",
            )

            try:
                prompt_id = dispatch(workflow)
            except Exception as exc:
                self.db.update_run_status(run_id, "failed")
                iteration += 1
                continue

            # Poll for completion
            try:
                poll_result = poll(prompt_id, timeout_seconds=300)
            except TimeoutError:
                self.db.update_run_status(run_id, "failed")
                iteration += 1
                continue

            if not poll_result.success or not poll_result.output_paths:
                self.db.update_run_status(run_id, "failed")
                iteration += 1
                continue

            png_path = poll_result.output_paths[0]
            self.db.update_run_complete(run_id, str(png_path), prompt_id)

            # Consistency check
            score_result_pre = score_output(png_path, run_id, cfg.act, cfg.ethnicity, self.db)
            compliance = check_output(
                recipe.checkpoint, cfg.act, score_result_pre.dimensions, self.db, str(png_path)
            )

            if not compliance.passed and compliance.severity == "hard_fail":
                self.db.update_run_status(run_id, "failed")
                self.db.insert_trajectory(
                    self.session_name,
                    run_id,
                    iteration,
                    score_result_pre.numeric_score,
                    score_result_pre.letter_grade,
                    plateau_detected=False,
                )
                stopped_reason = "hard_fail"
                break

            score = score_result_pre.numeric_score
            grade = score_result_pre.letter_grade

            # Track best
            if score > best_score:
                best_score = score
                best_grade = grade
                best_run_id = run_id
                best_png = png_path

            # Record trajectory, then check plateau on the full updated window
            self.db.insert_trajectory(
                self.session_name, run_id, iteration, score, grade, plateau_detected=False
            )

            iteration += 1

            # Stop conditions
            if score >= target_numeric:
                stopped_reason = "target_reached"
                break

            plateau = self.plateau_check(self.db.get_trajectories(self.session_name))
            if plateau:
                stopped_reason = "plateau"
                break

            # Refinement for next iteration
            adjustments = self.refinement_strategy(score_result_pre, iteration)
            current_cfg = min(current_cfg + adjustments.get("cfg_delta", 0.0), CFG_MAX)
            if adjustments.get("seed_vary"):
                seeds = [s + SEED_VARY for s in seeds]

        if best_png is None:
            best_png = Path("")

        return LoopResult(
            best_run_id=best_run_id,
            best_score=best_score,
            best_grade=best_grade,
            best_png=best_png,
            iterations=iteration,
            stopped_reason=stopped_reason,
        )

    def plateau_check(self, trajectories: list[dict]) -> bool:
        """True if last plateau_window scores differ by < plateau_delta."""
        window = self.config.plateau_window
        if len(trajectories) < window:
            return False
        recent = [t["score"] for t in trajectories[-window:]]
        return (max(recent) - min(recent)) < self.config.plateau_delta

    def refinement_strategy(self, score_result: object, iteration: int) -> dict:
        """
        Returns adjustment dict for next iteration:
        - Poor anatomy → increase cfg
        - Poor act_accuracy → vary seed
        - iteration >= 3 → also vary seed
        """
        dims = getattr(score_result, "dimensions", {})
        adjustments: dict = {}

        anatomy = float(dims.get("anatomy", 5.0))
        act_acc = float(dims.get("act_accuracy", 5.0))

        if anatomy < 4.0:
            adjustments["cfg_delta"] = CFG_STEP

        if act_acc < 4.0 or iteration >= 3:
            adjustments["seed_vary"] = True

        return adjustments
