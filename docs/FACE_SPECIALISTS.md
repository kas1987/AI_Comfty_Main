# Face-analysis specialist SHA-256 mirror

Tracked audit record for the three promoted ONNX specialists that live under
git-ignored `Models/face_analysis/`. Weights stay on disk. This file records
the live hashes so a clone can verify them without committing `.onnx` files.

Measured 2026-12-23 on this workstation from the files below. Live SHA-256
and byte size match each specialist's `model_card.json`.

Runtime runner (sibling repo, not this hub):
`D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts\specialist_runner.py`

Local stack notes (git-ignored): [`Models/face_analysis/STACK.md`](../Models/face_analysis/STACK.md)

Hub map: [`FACE_STACK.md`](FACE_STACK.md)

## Promoted specialists

| File | Bytes | SHA-256 | Role | Promoted |
|---|---:|---|---|---|
| `aftermath_fluid_effb0_v1.onnx` | 16036258 | `2597acd40d3b2ddb405010555390be1475cca506b480c3a0684d805d3e4223d8` | `promoted_review_prefilter` | 2026-12-22 |
| `partner_present_effb0_v1.onnx` | 16027939 | `28c359988ab92a5859b33a2c11346e83138e638e454cd6487c88ffcc86e35711` | `promoted_review_prefilter` | 2026-12-22 |
| `breast_coverage_effb0_v2.onnx` | 16037536 | `c4e263ca9285e34b3e6f57cd49129a7b58631201284bc89056bcacd4ca4aeeba` | `ensemble_companion_to_nudenet` | 2026-12-22 |

On-disk paths:

- `Models/face_analysis/weights/specialists/aftermath_fluid/aftermath_fluid_effb0_v1.onnx`
- `Models/face_analysis/weights/specialists/partner_present/partner_present_effb0_v1.onnx`
- `Models/face_analysis/weights/specialists/breast_coverage/breast_coverage_effb0_v2.onnx`

Each directory also holds `model_card.json` and `training_report.json`.

## `aftermath_fluid_effb0_v1`

- **Task:** `aftermath_fluid`
- **Architecture:** EfficientNet-B0, ImageNet pretrained, frozen backbone, linear head
- **Crop contract:** `2.1x` padded NudeNet `FACE_FEMALE` box (fallback MediaPipe `face.box_px`), EXIF transposed, resized to `224x224` RGB
- **IO:** input `images` `[batch, 3, 224, 224]` float32; output `prob_pos` `[batch]`
- **Holdout (HITL-corrected v8, unseen personas `melissa_moore`, `kira_queen`, `n=50`):** ROC AUC `0.8785`, F1 `@0.50` `0.8519`, precision `0.92`, recall `0.793`, TP/FP/FN `23/2/6`
- **Other card metrics:** val ROC AUC `0.8819`; spit/shower FP `@0.50` `0/29`; milk FP `0/3`; ONNX CPU parity max abs diff `3.5762786865234375e-07`
- **Card SHA-256 / bytes:** `2597acd40d3b2ddb405010555390be1475cca506b480c3a0684d805d3e4223d8` / `16036258`

## `partner_present_effb0_v1`

- **Task:** `partner_present`
- **Architecture:** EfficientNet-B0, ImageNet pretrained, frozen backbone, weighted linear head
- **Crop contract:** full-frame RGB, EXIF transposed, resized directly to `224x224`
- **IO:** input `images` `[batch, 3, 224, 224]` float32; output `prob_pos` `[batch]`
- **Holdout (unseen personas `marry_queen`, `whitney_westgate`, `n=261`):** ROC AUC `0.8368`; `@0.20` F1 `0.7386`, precision `0.6953`, recall `0.7876`, hard Stage-1-miss recall `12/23`
- **Other card metrics:** hard NB FF11 prob `0.9985`; ONNX CPU parity max abs diff `8.046627044677734e-07`
- **Card SHA-256 / bytes:** `28c359988ab92a5859b33a2c11346e83138e638e454cd6487c88ffcc86e35711` / `16027939`

## `breast_coverage_effb0_v2`

- **Task:** `breast_coverage_3class` (`covered_bra_bikini`, `covered_sheer_mesh`, `bare_with_garment`)
- **Architecture:** EfficientNet-B0, ImageNet pretrained, frozen backbone, L2 logistic head exported to ONNX
- **Crop contract:** `1.40x` padded union of NudeNet `FEMALE_BREAST_EXPOSED` + `FEMALE_BREAST_COVERED` boxes (`conf>=0.15`, `min_frac>=0.04`, `aspect_safe=0.78`), fallback central upper torso, EXIF transposed, resized to `224x224`
- **IO:** input `images` `[batch, 3, 224, 224]` float32; output `probs` `[batch, 3]`
- **Holdout / CV (`5`-fold gallery-grouped, `n=339`):** 3-class acc `0.7345`; bare-vs-covered AUC from 3-class `0.8984`; direct binary AUC `0.9033`
- **Hard-slice ensemble (`n=131` human-audited):** ensemble ROC AUC `0.8835` vs NudeNet-only `0.8432`; ONNX CPU parity max abs diff `5.960464477539063e-08`
- **Card SHA-256 / bytes:** `c4e263ca9285e34b3e6f57cd49129a7b58631201284bc89056bcacd4ca4aeeba` / `16037536`

## Verify

```text
D:\.000_CUI\ComfyUI-Art\.venv\Scripts\python.exe -c "import hashlib, pathlib; p=pathlib.Path(r'D:\.000_CUI\Models\face_analysis\weights\specialists\aftermath_fluid\aftermath_fluid_effb0_v1.onnx'); b=p.read_bytes(); print(len(b), hashlib.sha256(b).hexdigest())"
```

Repeat for the other two files. A mismatch means the ignored weight on disk is
not the promoted card recorded here.
