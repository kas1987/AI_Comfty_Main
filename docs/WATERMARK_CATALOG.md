# Watermark catalog

Agents can reuse saved studio watermark templates and the shared watermark DB.
Atlas owns the scanner and cleanup CLI. This hub owns the live catalog files.

## Paths

| Path | Role |
|---|---|
| `D:\.000_CUI\.80_DBs\watermarks\watermark_catalog.db` | Templates, shoot observations, consistency rows |
| `D:\.000_CUI\.80_DBs\watermarks\templates\` | Published studio medians, masks, and exemplar plates |
| `D:\.000_CUI\.80_DBs\watermarks\candidates\` | Repeated overlays the catalog does not yet cover |
| `D:\.101_Persona_Metadata_Atlas\scripts\watermark_readiness.py` | Publish, scan, clean, and review CLI |
| `D:\.101_Persona_Metadata_Atlas\docs\WATERMARK_READINESS.md` | Full command notes |
| `D:\.000_CUI\ComfyUI-Art\user\default\workflows\Cleanup\` | CPU detect/clean graphs |

The DB and template images stay local. Git ignores `*.db`, `.80_DBs/`, and raster files.

## Commands

Use the vision venv. CPU catalog work does not need the GPU.

```text
D:\.000_CUI\Models\face_analysis\.venv\Scripts\python.exe D:\.101_Persona_Metadata_Atlas\scripts\watermark_readiness.py catalog-publish --slug lolly_gartner
D:\.000_CUI\Models\face_analysis\.venv\Scripts\python.exe D:\.101_Persona_Metadata_Atlas\scripts\watermark_readiness.py catalog-scan --shoots-root D:\.116_Ref_Media\shoots
D:\.000_CUI\Models\face_analysis\.venv\Scripts\python.exe D:\.101_Persona_Metadata_Atlas\scripts\watermark_readiness.py catalog-consistency
```

`--vlm-name` asks LM Studio to name new overlay clusters. Check
`python -m chromatic_router status` first. Do not start Comfy while LM Studio
holds the card.

`Chromatic_WatermarkClean` in `D:\.110_Chromatic_Nodes` remains the quick CUI
detect/clean gate. Studio-template cleanup stays on the Atlas CLI and the
Cleanup graphs. Do not write this catalog into `reference_library.db`.

The 2026-12-20 Ref Media scan matched the Lolly Reality Kings template across
four other-character shoots at bottom right. DDF stayed bottom right on three
shoots, with a weaker template transfer than Reality Kings. FemJoy gallery
stills use a bottom-right URL, while the Lolly FemJoy plate used a caption bar.
21Sextury appears both top right and bottom right. Tushy originals keep
`TUSHY.COM`; the cleaned `album_402502` plates do not.
