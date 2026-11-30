# Atlas Gallery Organization (Cline)

When the task touches Atlas `galleries/`, `atlas_gallery_organize`, solo classify, or lane review:

1. **Read the skill first:** `.agents/skills/atlas-gallery-organize/SKILL.md`
2. **Live layout:** dedupe + keeper selection in `stages/10_dup_clean`; sorting in **`lane_review`** beside `stages/` (see skill — numbered wave ladder is retired).
3. **CLI cwd:** `D:\.000_AI\.70_NSFW_Pipeline`
4. **Dry-run before `--apply`** unless the user explicitly said apply/drain.
5. **Never edit** `CHARACTER_PROFILE.json` from gallery org. Never treat org as Score Evidence.
6. **VLM:** unload Comfy before `classify-solo`; use `vlm-nsfw` via `Start_VLM.ps1 -Role nsfw`.
7. **GPU mutex:** `python -m chromatic_router status` before long VLM batches.

Provider tip: ClinePass `mimo-v2.5` for volume; escalate if stage/CLI design is unclear.

Workspace roots that help: `.70_NSFW_Pipeline` + `.101_Persona_Metadata_Atlas` (or a single slug folder).