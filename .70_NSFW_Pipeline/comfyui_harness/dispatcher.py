from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from comfyui_harness.registry import WorkflowRecipe

# Re-export for existing callers/tests.
from comfyui_harness.generation_run import COMFY_URL, queue_graph


def build_positive_prompt(recipe: WorkflowRecipe, scene_tags: str = "") -> str:
    """Return pre-composed recipe.positive_prompt, appending scene_tags if provided."""
    if scene_tags:
        return f"{recipe.positive_prompt}, {scene_tags}"
    return recipe.positive_prompt


def build_workflow(
    recipe: WorkflowRecipe,
    seed: int,
    scene_tags: str = "",
    output_prefix: str = "harness/output",
) -> dict:
    """Build API-format ComfyUI graph from WorkflowRecipe via GenerationRun.build_graph."""
    from comfyui_harness.generation_run import GenerationRun, build_graph

    return build_graph(
        GenerationRun(
            run_name="",
            checkpoint_path=recipe.checkpoint_path,
            positive_prompt=build_positive_prompt(recipe, scene_tags),
            negative_prompt=recipe.negative_prompt,
            seed=seed,
            steps=recipe.steps,
            cfg=recipe.cfg,
            sampler=recipe.sampler,
            scheduler=recipe.scheduler,
            width=recipe.width,
            height=recipe.height,
            output_prefix=output_prefix,
            loras=[
                {
                    "name": lora["name"],
                    "weight_model": lora["strength_model"],
                    "weight_clip": lora["strength_clip"],
                }
                for lora in recipe.loras
            ],
        )
    )


def dispatch(workflow: dict, client_id: str = "") -> str:
    """POST workflow to ComfyUI /prompt. Returns prompt_id. Raises on HTTP error."""
    return queue_graph(workflow, client_id=client_id)


def save_workflow_json(workflow: dict, path: Path) -> None:
    """Save workflow JSON for audit/replay."""
    path.write_text(json.dumps(workflow, indent=2))
