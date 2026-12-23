# Face stack & CPU/GPU routing

Agent-facing map for face **weights**, **CPU grading**, and **Comfy/Atlas workflows** on this hub. Cross-repo narrative: [`D:\.000_Studio_Brain\30-Models-and-Workflows\Face_Stack_and_CPU_Pipeline\README.md`](file:///D:/.000_Studio_Brain/30-Models-and-Workflows/Face_Stack_and_CPU_Pipeline/README.md).

**Mutex:** Before GPU tagging or VLM, run Chromatic Router (`python -m chromatic_router status`). Comfy Art `:8188` and LM Studio share the 4070.

## Weight layout (`Models/`)

| Path | Role |
| --- | --- |
| `insightface/models/buffalo_l/` | Legacy ArcFace pack; use `FrameGradePolicy.legacy_buffalo()` for parity with old JSON |
| `insightface/models/antelopev2/` | **Default** for new `grade_frame` / taxonomy regen (`FrameGradePolicy.default()`) |
| `insightface/inswapper_128.onnx` | Legacy swapper (superseded by HyperSwap for ONNX path) |
| `hyperswap/hyperswap_1{a,b,c}_256.onnx` | Fast ONNX swap trio |
| `facedetection/bisenet_resnet_34.onnx` | Skin mask for pore/sharpness scoring |
| `facerestore_models/` | GPEN, RestoreFormer_PP, CodeFormer, GFPGAN |
| `geometry_estimation/` | Depth Anything v2 + DA3 mono |
| `face_landmarker.task` | MediaPipe 478-pt (also symlinked from `face_analysis/weights/`) |
| `face_analysis/` | Dedicated `.venv`, clones, `compare_face_lock.py`, local [`STACK.md`](../Models/face_analysis/STACK.md). Promoted specialist SHA-256s: [`FACE_SPECIALISTS.md`](FACE_SPECIALISTS.md) |

Comfy sees these via `ComfyUI-Art/extra_model_paths.yaml`. **Do not** duplicate full face hosts into `HuggingFace/`.

## Pipeline scripts (metadata lab)

Lab root: `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts\`

| Module / script | Purpose |
| --- | --- |
| **`face_grade/`** (`grade_frame`, `InsightFaceEmbedder`) | Single-image face grade seam — crop, geometry, labels; packs `buffalo_l` \| `antelopev2` |
| `face_taxonomy_analyzer.py` | Build/update per-slug `FACE_TAXONOMY.json` |
| `face_taxonomy_enricher.py` | Merge taxonomy into profile sidecars |
| `face_cpu_chain.py` | Queued CPU chain per Atlas slug (`CUDA_VISIBLE_DEVICES=-1`) |
| `still_review.py` | Comfy render review sheet (buffalo_l + optional VLM) |

Atlas profiles: `D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles\{slug}\`.

Face-lock compare (hub venv):

```powershell
D:\.000_CUI\Models\face_analysis\.venv\Scripts\python.exe `
  D:\.000_CUI\Models\face_analysis\compare_face_lock.py
```

Edit `LOCK_DIR` / `REF_PATH` in the script for non–`kira_queen` folders.

## ComfyUI (Art `:8188`)

- **ReActor:** `comfyui-reactor-node` — `ReActorFaceSwap`; weights under `Models/insightface/`.
- **Atlas custom node:** Face Lock Hold (buffalo_l cosine vs keeper folder), anthropometry, identity coherence — see `COMFYUI_HUB.md`.

**Identity priority:** Prefer Krea-2 native paths (character LoRA / ref latents / edit merge) over HyperSwap for hero likeness; use HyperSwap + GPEN for batch or background rescue.

## CPU-first ingest pattern (background)

Recommended order while Comfy renders:

1. SHA-256 → dHash (Hamming ≤ 5) at 640px proxy  
2. MediaPipe framing / expression gates  
3. BiSeNet skin mask + DoG sharpness  
4. On keepers only: InsightFace embed (CPU); optional DINOv2 for semantic near-dupes  
5. GPU batches (WD-Tagger, Qwen3-VL) only when router allows  

Reference Studio (`:8199`) implements overlapping CPU gates for ref media — keep thresholds aligned when sharing SQLite or slug coverage.

## Skills & MCP

- Cursor skill `still-review` — gate, sheet JSON, headless VLM checklist.  
- MCP tools under `.70_NSFW_Pipeline/mcp/still_review/` when the lab MCP server is connected.

## Verification (quick)

```powershell
# InsightFace buffalo_l CPU smoke (face_analysis venv)
$py = 'D:\.000_CUI\Models\face_analysis\.venv\Scripts\python.exe'
& $py -c "from insightface.app import FaceAnalysis; a=FaceAnalysis(name='buffalo_l', root=r'D:\.000_CUI\Models\insightface', providers=['CPUExecutionProvider']); a.prepare(ctx_id=-1); print(list(a.models))"
```

Expect five buffalo_l models loaded. For antelopev2 smoke, use `name='antelopev2'` (pack must exist under `models/antelopev2/`).

Promoted ONNX specialists and their full SHA-256s are recorded in [`FACE_SPECIALISTS.md`](FACE_SPECIALISTS.md). The `.onnx` files stay under git-ignored `Models/face_analysis/`.

## Ingested reference

2026-12-09 Gemini note archived at [`D:\.000_Studio_Brain\_per_Gemini\12-9-26 - Face`](file:///D:/.000_Studio_Brain/_per_Gemini/12-9-26%20-%20Face) with pointer to the Studio Brain pack above.