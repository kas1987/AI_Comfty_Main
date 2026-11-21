from __future__ import annotations

from pathlib import Path
import sqlite3

MIGA_DB = Path(__file__).resolve().parents[1] / "db" / "miga.db"


class MigaDB:
    def __init__(self, path: Path = MIGA_DB):
        self._path = path
        self._conn: sqlite3.Connection | None = None

    def __enter__(self) -> "MigaDB":
        self._conn = sqlite3.connect(str(self._path))
        self._conn.row_factory = sqlite3.Row
        return self

    def __exit__(self, *_args: object) -> None:
        if self._conn:
            self._conn.commit()
            self._conn.close()
            self._conn = None

    @property
    def _c(self) -> sqlite3.Connection:
        assert self._conn is not None, "MigaDB used outside 'with' block"
        return self._conn

    def insert_run(
        self,
        run_name: str | None,
        positive_prompt: str,
        negative_prompt: str,
        seed: int,
        cfg_scale: float,
        steps: int,
        sampler: str,
        lora_stack_json: str | None = None,
        session_name: str | None = None,
        metadata_json: str | None = None,
    ) -> int:
        """Insert into generation_runs with status='pending'. Returns id."""
        cur = self._c.execute(
            """INSERT INTO generation_runs
               (run_name, positive_prompt, negative_prompt, seed, cfg_scale,
                steps, sampler, lora_stack, session_name, metadata, status)
               VALUES (?,?,?,?,?,?,?,?,?,?,'pending')""",
            (
                run_name,
                positive_prompt,
                negative_prompt,
                seed,
                cfg_scale,
                steps,
                sampler,
                lora_stack_json,
                session_name,
                metadata_json,
            ),
        )
        row_id = cur.lastrowid
        assert row_id is not None
        return row_id

    def update_run_status(self, run_id: int, status: str) -> None:
        """Update status: pending|running|completed|failed"""
        self._c.execute("UPDATE generation_runs SET status=? WHERE id=?", (status, run_id))

    def update_run_complete(self, run_id: int, output_path: str, comfyui_prompt_id: str) -> None:
        self._c.execute(
            """UPDATE generation_runs
               SET status='completed', output_path=?, comfyui_prompt_id=?,
                   completed_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')
               WHERE id=?""",
            (output_path, comfyui_prompt_id, run_id),
        )

    def insert_score(
        self,
        run_id: int,
        scorer: str,
        letter_grade: str,
        numeric_score: float,
        dimensions_json: str | None = None,
        model_used: str | None = None,
        notes: str | None = None,
    ) -> None:
        self._c.execute(
            """INSERT INTO run_scores
               (run_id, scorer, model_used, letter_grade, numeric_score, dimensions, notes)
               VALUES (?,?,?,?,?,?,?)""",
            (run_id, scorer, model_used, letter_grade, numeric_score, dimensions_json, notes),
        )

    def insert_trajectory(
        self,
        session_name: str,
        run_id: int,
        iteration: int,
        score: float,
        grade: str,
        plateau_detected: bool,
    ) -> None:
        self._c.execute(
            """INSERT INTO score_trajectories
               (session_name, run_id, iteration, score, grade, plateau_detected)
               VALUES (?,?,?,?,?,?)""",
            (session_name, run_id, iteration, score, grade, int(plateau_detected)),
        )

    def insert_compliance_failure(
        self,
        prompt_pattern: str,
        failure_type: str,
        severity: str,
        notes: str | None = None,
        checkpoint_id: int | None = None,
    ) -> None:
        self._c.execute(
            """INSERT INTO checkpoint_compliance
               (checkpoint_id, prompt_pattern, failure_type, severity, notes)
               VALUES (?,?,?,?,?)""",
            (checkpoint_id, prompt_pattern, failure_type, severity, notes),
        )

    def get_trajectories(self, session_name: str) -> list[dict]:
        cur = self._c.execute(
            """SELECT run_id, iteration, score, grade, plateau_detected
               FROM score_trajectories WHERE session_name=? ORDER BY iteration""",
            (session_name,),
        )
        return [dict(row) for row in cur.fetchall()]

    def get_compliance_failures(self, failure_type: str | None = None) -> list[dict]:
        if failure_type:
            cur = self._c.execute(
                "SELECT * FROM checkpoint_compliance WHERE failure_type=? AND severity='hard_fail'",
                (failure_type,),
            )
        else:
            cur = self._c.execute("SELECT * FROM checkpoint_compliance WHERE severity='hard_fail'")
        return [dict(row) for row in cur.fetchall()]
