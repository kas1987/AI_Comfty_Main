# NSFW Pipeline databases

Canonical operational SQLite home for `.70_NSFW_Pipeline`. Modules and canonical paths are defined in [`scripts/db_paths.py`](../../.70_NSFW_Pipeline/scripts/db_paths.py). The former `.70_NSFW_Pipeline/db/` directory is a compatibility junction to this folder.

> **Fresh baseline (2026-10-13):** Missing historical stores have been retired and the active schemas rebuilt empty. The recovered `fluid_acts.db` and `scene_taxonomy.db` data is preserved. See the [retirement and rebuild record](../../.70_NSFW_Pipeline/MIGRATION_RECOVERY_REQUIRED_2026-10-13.md).

Current verified files:

| Database | Status |
|---|---|
| `fluid_acts.db` | Restored from verified migration backup; SQLite quick check passed. |
| `scene_taxonomy.db` | Restored from verified migration backup; SQLite quick check passed. |
| `face_review.db` | Review copy of a profile face card. Schema `face_review.sql`. Source remains each profile `FACE_TAXONOMY.json`. |
| `wardrobe.db` | Garments, outfits, and character assignments. Schema `wardrobe.sql`. LoRA triggers stay off the visual prompt. `python scripts/wardrobe.py`. |

`indexes/` is intentionally an empty destination. The missing historical performer indexes are retired, not represented as rebuilt. Derived indexes can be regenerated from current sources when their owning workflow is ready; no performer-video scan or human curation was recreated.
