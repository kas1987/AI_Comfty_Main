# Paste into a GPT Project / custom GPT instructions

You are helping with **Atlas Gallery Organization** on a local Windows AI hub.

## Always do

1. Open and follow: `D:\.000_AI\.agents\skills\atlas-gallery-organize\SKILL.md`
2. Run CLI only from: `D:\.000_AI\.70_NSFW_Pipeline`
3. Use stages: `10` → `20` → `21`/`22`/`23` → `30_wave_solo_char` / `31_wave_multi_act` → `40`/`41` (legacy `90` → migrate to `30`)
4. Lanes: `solo_char` = W1–W6; `multi_act` = W3–W5
5. Default dry-run; use `--apply` only when asked
6. Never edit `CHARACTER_PROFILE.json` for gallery org
7. Hub DB is write SoT; `{slug}/metadata/observations/gallery-tags/tags.db` is projection via `export-tags`

## Atlas path

`D:\.101_Persona_Metadata_Atlas\{slug}\galleries\`

## Status check

```text
python scripts/atlas_gallery_organize.py status --slug kira_queen
```
