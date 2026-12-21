# ComfyUI Runtime Glossary

ComfyUI on this hub: one checkout, multiple **runtime profiles**, saved graphs on disk, and a single active **image host** per GPU session.

## Profiles and hosts

- **Runtime profile**: a named ComfyUI operating mode—Art, Audio, or Studio—that selects where it listens, where it stores generated files and user data, and which custom-node packs and browser extensions it expects.
- **Profile readiness**: read-only evidence that one runtime profile responds with valid health and queue data and has its required node types and browser extensions registered. A ready profile may have queued work and is not a claim that the GPU is safe for another generation.
- **Pack allowlist**: the subset of installed custom-node packs a **runtime profile** may load. Art starts with a deny-by-default list; an all-packs launcher is still one checkout, not a second **image host**.
- **Withheld pack**: an installed custom-node pack intentionally left out of a runtime profile's allowlist until its behavior is reconciled with operating policy. `chromatic_guard` is currently withheld from Art.

## Graphs, editor state, and execution

- **Saved graph**: a workflow JSON under `ComfyUI-Art/user/default/workflows/` (or an archive tree). This is the file agents edit and `audit_workflows.py` checks.
- **Open graph**: the in-memory canvas tab in the ComfyUI UI. It can lag behind its **saved graph** until you reload from the browser or reopen the file.
- **Graph integrity**: every node input `link` id points at a row in `links` whose target node and slot match that input. Integrity failures surface as “required input missing” even when the **saved graph** on disk is already fixed.
- **Queued prompt**: one submission to the **image host** queue—possibly a pruned subset of the **open graph** (for example after a **pause gate**). It is not the same object as the **saved graph** file.
- **Guarded stop**: a **runtime profile** stop that refuses to terminate the **image host** while the queue is running or pending, or while listener ownership is uncertain. Clearing or interrupting the queue comes first.

## Studio multi-pass workflows

- **Studio phase**: a labeled stage in a StudioShoot graph (for example Pass 1 base lock, Pass 2 img2img refine, Pass 3 XY sweep). Phases are a authoring convention; ComfyUI still runs one **queued prompt** unless **pause gates** or bypass/mute modes split execution.
- **Pause gate**: an inline stop (`PixaromaPauseImage`) on an IMAGE wire. On Pause, the run halts for human review; Continue runs only downstream using the snapshot image, not a separate **studio phase** scheduler.
- **Node bypass**: a ComfyUI editor mode that skips a node but keeps it in the graph. Bypass is not a **pause gate**; bypassed nodes do not show an image or offer Continue.

## Workflow library

- **Workflow lane**: a first-level folder under `workflows/` (for example `Studio/`, `Bench/`, `MOSS/`). The ComfyUI sidebar lists every lane; a red graph in one lane does not imply the whole hub is unusable.
- **Production lane**: the small set of **saved graphs** you treat as shoot-ready without repair. For Krea stills this is mostly `Studio/StudioShoot/` graphs that audit as `OK` against the live **image host**.
- **Museum tree**: graphs kept for provenance or tutorials but not shoot-ready—typically under the sibling `workflows_archive_*` folder (hidden from the sidebar) or, if misplaced, under `workflows/_archive/` (still visible and often red).
- **Workflow verdict**: the audit label `OK`, `WARN`, `STALE`, or `BROKEN` from `audit_workflows.py`. `BROKEN` from a missing `LoadImage` plate is often “pick a plate on open,” not a missing **weight**.
- **Interjection seam**: a typed wire boundary (`MODEL`, `LATENT`, or `IMAGE`) inside a **saved graph** where a **loop template** can be pasted without rewiring the rest of the pipeline.
- **Loop template**: a small copy-in subgraph under `Studio/Templates/` (for example pause/compare, crop/stitch, BlockLab, or XY sweep). It may intentionally leave outer seam sockets open and is not a **queued prompt** until pasted into an active graph.

## Calibration generation

- **Calibration run spec**: the versioned render recipe for one cohort cell—cell key, framing, pitch, seeds, checkpoint name and SHA-256, sampler pins, workflow hash, and sibling contract versions. A spec missing a pin is a render log, not a calibration cohort.
- **Renderer pin**: the checkpoint file name and SHA-256, plus the rest of the run-spec recipe, that ties a still to the host that made it. A retarget or precision swap is a new run row.
- **Replay receipt**: the still file SHA-256 stored as `still_id`. A later hash mismatch is a named finding that the renderer changed.
