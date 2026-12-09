# Workflow library — audit and repair queue

Audited 2026-12-09 against the live Art runtime (`:8188`, 2,268 node classes) and the 200 weight
files actually on the shelves. Tool: `python scripts/audit_workflows.py`
([reports → `scripts/artifacts/`](../scripts/audit_workflows.py)).

A saved graph fails in exactly three ways, and they are **not** equally cheap to fix. The audit
separates them because "broken workflow" is usually misread as "missing download":

| Verdict | Meaning | Cost to fix |
|---|---|---|
| `OK` | classes resolve, every weight resolves | none |
| `WARN` | loads, but points at a retired family | decide keep or archive |
| `STALE` | weight is **on disk** under a different shelf | path rewrite — no download |
| `BROKEN` | node class or weight file does not exist at all | re-download or archive |

## Where the graphs live (consolidated 2026-12-09)

Four lanes under `ComfyUI-Art/user/default/workflows/` — 88 files, 63 of them graphs:

| Lane | Contents |
|---|---|
| `Studio/` | `StudioShoot/`, `Chromatic_Studio/` — production stills |
| `Bench/` | `Krea2_CharacterLoRA_Lab/`, `Krea2_Extras/`, `Pixaroma_Krea2/`, `RLY/` |
| `Sliders/` | flat shelf — 6 slider graphs + `RANGES.json` (4 archived, see below) |
| `Reference/` | one-off graphs + `retired-catalogs/` (SDXL-era provenance, not runnable) |

Archived to `user/default/workflows_archive_2026-12-09/` (sibling of `workflows/`, so the sidebar
stops offering it; nothing deleted — see that folder's `MANIFEST.md`): `workflows_cut/` (574 files,
387 graphs, 338 broken across 282 distinct issues — Pixaroma Ep01–Ep39 plus superseded StudioShoot
drafts, needing ~20 custom node packs this runtime never had), `Pixaroma_zips/`,
`Pixaroma_Showcase/`, `_legacy_studioshoot_archive/`, and the empty `MatrixSeeding/`.

## What was actually wrong (live folder)

1. **The Krea-2 VAE had been archived as a retired "Qwen-Image" weight.** Krea-2 is
   Qwen-Image-architecture, so `qwen_image_vae.safetensors` is load-bearing: 70 graphs load it.
   Restored to `Models\vae\` 2026-12-09 and `MODEL_HOSTS.md` corrected. Verified live — `VAELoader`
   offers it without a restart, because the combo reads the folder on each `/object_info` call.
2. **Deleted weights — restocked by retargeting, not by downloading.** None of these files are
   anywhere on D: or E:; only the Lora-Manager `.metadata.json` sidecars survive, which is why an
   older inventory still lists them. On 2026-12-09 all **57** affected graphs were repointed at
   checkpoints that *are* on the shelf (`audit_workflows.py --retarget`):

   | Deleted weight | Graphs | Now loads |
   |---|---|---|
   | `Krea-2\NSFW\INT\GonzalesKrea_V1w4a8-int8_v0001.safetensors` (7.61 GB) | 25 | `Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors` |
   | `Krea-2\Official\GGUF\krea2_turbo-Q4_0.gguf` | 10 | `…\FP8 (native 4070)\lustify-v10-krea-turbo-fp8.safetensors` |
   | `Krea-2\Official\NVFP\krea2_turbo_nvfp4.safetensors` | 10 | same `lustify-v10-krea-turbo-fp8` |
   | `Krea-2\NSFW\GGUF\Lusty_Krea-2_NSFW-Q4_K_M.gguf` | 6 | same `lustify-v10-krea-turbo-fp8` |
   | `Krea-2\Official\GGUF\krea2_turbo_edit-Q4_K_M.gguf` | 5 | `Krea-2\NSFW\NVFP\krea2EditSNOFSMerge_v15-nvfp4.safetensors` |
   | `Krea2_turbo_uncensored_edit_v1.1-Q4_K_M.gguf` | 1 | same `krea2EditSNOFSMerge_v15-nvfp4` |

   `lustify-v10-krea-turbo-fp8` is **Civitai model 573152 / version 3112728** — the *same version* as
   the vanished `lustifyNSFWCheckpoint_v10Krea2_3002352.gguf` (fileId 3002352 vs 2997637). That
   retarget is a precision change only. The Q4_K_M that 6 graphs asked for was a **different file**
   (8,316,720,448 B / `e2777c82…` vs 8,311,164,960 B / `29de9543…`), so it was never a rename.

   Two things to watch after this substitution:
   - the 6 edit graphs keep an edit-capable checkpoint on purpose — they carry
     `TextEncodeQwenImageEdit` / `Krea2EditModelPatch`, and a plain txt2img merge would drop the
     reference conditioning. `krea2EditSNOFSMerge_v15-nvfp4` is **NVFP4**: listed by `UNETLoader`,
     but NVFP4 is Blackwell-native and this box is a 4070 (Ada). Confirm it renders before trusting it.
   - the 25 Gonzales graphs now run a **different checkpoint** (`gonzaLomoKrea2_v50_fp8`, not
     `GonzalesKrea_V1w4a8`). `GONZALES_PLAYBOOK.md`'s euler / simple / 12 steps / CFG 1 was tuned for
     the W4A8 file; re-check steps before judging the output.

   `Models\MODEL_INDEX.json` still lists the deleted files, which is how a graph can look valid in an
   older inventory and still fail. Regenerate with `python Models/refresh_model_index.py`.

3. **Moved LoRA shelves — repairable, and repaired.** The slider pack was reorganised into
   `Krea2\.01_NSFW\.001_Sliders\<Grade>\<name>\<name>.safetensors`, character LoRAs into
   `Krea2\characters\RLY_Thot\<Name>\`, and `MOSS\` loras got their own shelf.
   `scripts/reorganize_krea2_nsfw_quant_layout.py` is the change that invalidated them.
   `audit_workflows.py --fix` rewrote **11** unambiguous paths on 2026-12-09 (originals in
   `scripts/artifacts/fix_backup/`); `STALE` is now 0 across the live lanes.

## Folder shells that were promising files they did not contain

All of these moved to `workflows_archive_2026-12-09/dead_pile/` on 2026-12-09:

| Folder | Reality |
|---|---|
| `GameArt/` | READMEs only. The 14 graphs (01_NovaUnreal … 14_ZImage_PhotoClean) never existed here; all are retired SDXL/Z-Image bases anyway. |
| `ProductionPasses/` | README documented 12 files; 1 existed (`06_Upscale_Model_4x.json`, SDXL-era). |
| `MatrixSeeding/` | empty — why it was the only folder missing from the sidebar. |
| `Pixaroma_zips/` | 44 tutorial `.zip` archives, no graphs — 79.6 MB of museum. |
| `_legacy_studioshoot_archive/` | duplicate copies of the `StudioShoot/` graphs. |

## Current state (2026-12-09, after `--fix` + `--retarget`)

```
workflows/   63 graphs    OK 45    STALE 0    BROKEN 13    WARN 1    SKIP 4
```

Nothing is red for a **model** reason any more: 0 missing node classes, 0 stale paths, 0 deleted
weights. All 13 remaining failures are one cause — a `LoadImage` slot pointing at a scratch input
that was never committed:

| Cause | Findings | Why it stays |
|---|---|---|
| Missing input plates | 16 (12 distinct) | `example.png`, `Bunny.jpg`, `source.png`, `ref_anal_front_raw.png` … none are in `ComfyUI-Art\input\` (146 files). Pick a plate on open. `ref_anal_front_raw.png` alone would green three RefEdit graphs. |
| Widget-order drift | 1 | `PerfectLabStudio#25` stores a JSON blob the audit reads positionally. Cosmetic false positive; that graph is broken only by its plate. |

`Sliders\RANGES.json` was repaired in the same pass: its `model_lock.unet` pointed at the deleted
`krea2_turbo_nvfp4` (now `lustify-v10-krea-turbo-fp8`) and 6 of its slider paths predated the
grade-sorted shelf (`…\.001_Sliders\Grade_A__…\<name>\…`). The 4 gone sliders are left in the file so a
matrix run fails loudly on them instead of silently shrinking the sweep.

### Retired 2026-12-09

Everything here was either dead (its weight exists nowhere on D: or E:) or a duplicate:

| Retired | Count | Where it went |
|---|---|---|
| `Bench/MOSS-Image/` | 4 graphs | `dead_pile/MOSS-Image/`. All four wanted `moss_image_base_int8_convrot`, which was never on disk. The **weights** went too — 5.61 GB freed, provenance in `Models\_archive\2026-12-09_retired_moss_image\MANIFEST.md`. |
| `Sliders/01,04,06,10` | 4 graphs | `dead_pile/retired_weights_2026-12-09/` — the four LoRAs are gone from disk and absent from `Models\_archive`. |
| `2. XY Plot - Hang - {Noct,Searing,Tempting}` | 3 graphs | same folder. A variant-comparison graph whose three checkpoints are gone compares nothing. |
| `SickRealism Keep Latent` | 1 graph | same folder. Its GGUF is gone; **`Lusty Keep Latent` is the same recipe** on a live checkpoint. |

Two graphs that looked equally dead were **saved instead**: `Reference\Chrome Framing` was retargeted
`gonzaLomoKrea2_v40_SVDQuant-W4A4` → `gonzaLomoKrea2_v50_fp8` (its 25 siblings already ran v50), which
is the one call the audit cannot make for you — a same-family quant swap.

### The two widget stores — the trap that makes a "fixed" graph stay red

A saved node keeps its widget values twice: positional `widgets_values` **and** a name-keyed
`widgets_values_named`. The frontend prefers the named store when it exists (`treeUtil` canonicalises
with `widgets_values_named ?? …`, and `GraphView`/`appModeStore` read it first). Writing only the
positional array leaves the node holding the deleted file, and an audit that reads only
`widgets_values` calls it healthy.

This bit the 2026-12-09 repair: the first `--retarget` pass fixed 57 graphs positionally and the audit
reported **45 OK**; after teaching the audit to read the named store the same tree measured **27 OK**,
and a second pass was needed for 21 graphs (9 `krea2_turbo-Q4_0`, 6 `krea2_turbo_edit`, 6 Lusty).
`--fix` was never affected — it edits the raw JSON text, so it rewrites every occurrence.

Reproduce the whole repair from scratch (idempotent — a graph whose stores already agree is skipped):

```text
python scripts/audit_workflows.py --root workflows --fix \
  --retarget "Lusty_Krea-2_NSFW-Q4_K_M.gguf=Krea-2\NSFW\FP8 (native 4070)\lustify-v10-krea-turbo-fp8.safetensors" \
  --retarget "krea2_turbo-Q4_0.gguf=Krea-2\NSFW\FP8 (native 4070)\lustify-v10-krea-turbo-fp8.safetensors" \
  --retarget "krea2_turbo_nvfp4.safetensors=Krea-2\NSFW\FP8 (native 4070)\lustify-v10-krea-turbo-fp8.safetensors" \
  --retarget "GonzalesKrea_V1w4a8-int8_v0001.safetensors=Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors" \
  --retarget "krea2_turbo_edit-Q4_K_M.gguf=Krea-2\NSFW\NVFP\krea2EditSNOFSMerge_v15-nvfp4.safetensors" \
  --retarget "Krea2_turbo_uncensored_edit_v1.1-Q4_K_M.gguf=Krea-2\NSFW\NVFP\krea2EditSNOFSMerge_v15-nvfp4.safetensors"
```

`--retarget` keys on the **basename**, so the rules keep working when the shelves move again, and it
only touches `UNETLoader` / `UnetLoaderGGUF` nodes — it can never rewrite a LoRA or VAE slot. When the
target is a `.safetensors` and the graph used the GGUF loader, it also swaps the class and adds the
`weight_dtype` slot, because the class is what decides which extensions the combo offers.

`ComfyUI-Art/` is git-ignored, so **`scripts/artifacts/fix_backup/` is the only undo** for both
modes. It mirrors the tree; copy a file back over to revert one graph.

## Rules this establishes

- A weight that is referenced by any graph is **not** an orphan. Archive a weight only after
  `audit_workflows.py` shows zero references, or it silently breaks graphs instead of tidying shelves.
- Keep the interpreter, delete the packages; keep the sidecar, keep the weight.
- Path drift is not rot: a reorg makes every saved graph wrong at once. Run the audit after any
  `Models\loras` reshuffle, before the next shoot.
- Before retargeting a deleted weight, check the Civitai `modelVersionId` on both sidecars. Same
  version + different `fileId` is a precision swap (safe). Different version is a different model.
