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

## Character identity

- **RLY character**: a generated identity from the RLY Thot series, keyed by slug and trigger. It is not a Persona Metadata Atlas performer.
- **Author plate**: a still in a character's `author/` folder. Face and body ground truth is read from these plates.
- **Trusted face frame**: an author plate that passed the frontal gate (palpebral fissure symmetry and yaw). Only trusted frames enter the face lock.
- **Identity lock**: the tracked recipe that pins one RLY character's trigger, LoRA hash, trusted frames, appearance clauses, and body clauses. Host and strength stay unlocked until a graded sweep writes them.
- **Identity conflict**: a competing source that disagrees with the lock on hair, eyes, bust, or strength. The conflict stays listed until a human revises the lock.
- **Author card**: the live `character.json` on the LoRA shelf. It stays a runtime sidecar and is not the Veil working profile.
- **Character profile**: the tracked hub record for one RLY character. Extracted profiles copy the author card. Authored profiles are Veil canon.
- **Veil canon**: authored character facts on a hub profile, including birthday, sign, family, sexuality, and prompt measurement ranges. It does not rewrite the author card.
- **Profile vitals**: age, birthday, sign, birthplace, residence, family, and sexuality for one RLY character. A sign must match the birthday.
- **Measurement range**: the body-class or numeric span a character prompt is trying to hold. Authored inch ranges are Veil prompt filler, not Atlas tapes.
- **Prompt body**: the body classes a character prompt is trying to hold. Author-card classes and generated-still counts are evidence. The repeatable pin stays unlocked until a controlled repeat prompt pass writes it.
- **Veil body target**: the intended Veil look for a character prompt. The current intended target is natural, large, and heavy teardrop. It stays intended until prompt consistency is proven.
- **Prompt alignment**: the tracked first-run recipe for one RLY LoRA. It pins the card trigger, appearance clause, and author-card body clause. The Veil body stays a separate intended prompt.
- **Veil sister bond**: the tie from one RLY character to one of the Nine Sisters. The bond supplies alignment, traits, and creative direction. It does not rewrite the author card.
- **Personality coin**: the two depths of one Sister. Primary is the dominant side. Tertiary is the other side of that coin, not an opposite. An RLY character's personality layers follow the coin of the Sister they are tied to.
- **Social circle**: the friends and acquaintances one RLY character shares with the rest of the roster. Circle size follows extraversion. Edges are mutual.
- **Ex**: a former partner of an RLY character. Ex ties are mutual. A listed ex is not a current friend.
- **Desire profile**: authored attraction, turn-ons, turn-offs, kinks, and 0-100 measures for an RLY character aged 21 or older. Under-21 profiles keep desire withheld.
- **Lifestyle**: class, upbringing, education, profession, past jobs, clothes, car, and daily life for one RLY character. A few characters also carry a religious upbringing.
- **Lived texture**: home, money, weekly rhythm, relationship, voice, habits, food, media, pets, want and problem, family texture, places, weekday presence, and phone privacy for one RLY character.
- **MBTI inspiration**: a studio personality type plus a famous-person flavor for one RLY character. It is shorthand, not a claim about the real person.
- **Voice roster**: the RLY accent, language, XTTS code, and sample-line map used for TTS exploration. Accent still comes from the speaker reference clip.
- **Visual accent alignment**: whether an RLY look and accent agree, follow a lived move, or differ on purpose.
- **RLY playbook**: [`docs/rly/PLAYBOOK.md`](../rly/PLAYBOOK.md), the cookbook for rebuilding or extending the Veil roster.
- **Veil RLY cast repo**: `D:\.135_Veil_RLY` holds the copy-first Veil cast canon, HITL viewer, and `pipeline/`. Isolated Cast PNGs live in `D:\.136_Veil_RLY_Media`. Dual-read of the playbook above stays open until Phase 4.
- **Host bust prompting**: [`docs/rly/host_bust_prompting.md`](../rly/host_bust_prompting.md), the working Krea 2 and MOSS hang wording. A loaded shape LoRA or size slider carries the look. Loud size words stay off.
- **RLY psychometrics**: deterministic studio scores derived from authored hub profiles. Micro is one character. Macro is the roster, a sister, a social style, or an age band.
- **RLY health layer**: a sparse Veil canon block for mental illness, medical illness, or unevaluated funk. Most profiles stay `none`.
- **RLY service layer**: a sparse Veil canon block for ordinary national or voluntary military service. Most profiles stay `none`.
- **HITL lived-in review**: a timestamped five-profile pass that scores completeness, creativity, realism, and agentic versus human perception, then queues lived-in adjustments.
- **Lock-ready card**: a live RLY card with author plates, at least one trusted face frame, appearance, face shape, body classes, series, SHA-256, and a LoRA file. A card missing any of those stays off the identity-lock roster.
