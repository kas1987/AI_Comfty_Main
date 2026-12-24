# Studio catalog — workflows, character LoRAs, Ref_Media challenges

Read-only join for the live Art workflow lanes, the adult RLY character LoRA
shelf, and `D:\.116_Ref_Media` catalog prompts. The Ref_Media database is
opened `?mode=ro`. This catalog never writes that tree and never queues GPU
work.

```text
python scripts/rly_studio_catalog.py census
python scripts/rly_studio_catalog.py challenges --act body_only --body-view clothed
python scripts/rly_studio_catalog.py emit-plan --slug aspen --challenge PLATE_ID --out PLAN.json
```

`census` reports workflow counts (including RefLib and RLY graphs), adult
character LoRAs on disk, author `.txt` sidecars, and Ref_Media plate / map
coverage.

`challenges` lists catalog plates that already carry a `prompt_fragment`.
Pose and depth map presence is recorded on each row (`pose_on_disk`,
`depth_on_disk`) and is not required. Fenced source profiles (`georgia_metart`,
`ines_cudna`, `eliza_ibarra`) and partner (`1boy`) plates stay hidden unless
`--include-fenced` or `--include-partner` is set.

`emit-plan` rewrites a challenge into a Krea-2 prose prompt: source performer
name removed wherever it appears as a whole word, RLY trigger and helper words
inserted, headroom clause added. Partner (`1boy`) plates stay excluded unless
`--include-partner` is set.
The plan is `rly.lab_bench_plan.v1` for
[`scripts/rly_lab_bench.py`](../../scripts/rly_lab_bench.py). Default host is
the 2026-12-23 fast daily INT8 seat in [`MODEL_HOSTS.md`](../../MODEL_HOSTS.md).
GPU queueing stays a separate explicit step after `--dry-run`.

RefLib control graphs remain in `Studio/Chromatic_Studio/`
(`01_RefLib_Control_Studio`, `04_RefLib_Control_AB_Bench`). This first try
loop is the T2I prompt challenge. Depth-driven RefLib queues are the next
pass, using the same challenge ids.
