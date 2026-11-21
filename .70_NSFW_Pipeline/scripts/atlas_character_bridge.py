#!/usr/bin/env python3
"""Bridge Atlas CHARACTER_PROFILE → Reproduction Card (CARD.md + character.json).

Joins Atlas identity, Aurora warehouse metrics, and Checkpoint Taxonomy keepers
from AURORA_CHECKPOINT_BRIDGE.json. Emits a Freeones-style CARD focused on
ComfyUI reproduce — not a fourth SoT.

Usage:
  python scripts/atlas_character_bridge.py kay_lovely_2 --write
  python scripts/atlas_character_bridge.py kira_queen --write --age 26
  python scripts/atlas_character_bridge.py kira_queen --write --include-trigger
  python scripts/atlas_character_bridge.py kira_queen --scene balcony

Does not train or load Character LoRAs. trigger_word stays metadata unless
--include-trigger (usually only with a Char LoRA later).
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
from comfyui_harness.atlas_profile_paths import images_root, profile_metadata_path
_PIPELINE = _SCRIPTS.parent
_CHARS = _PIPELINE / "manual_analysis" / "characters"
_BRIDGE_JSON = (
    _PIPELINE / "manual_analysis" / "cookbooks" / "body" / "AURORA_CHECKPOINT_BRIDGE.json"
)
_DEFAULT_ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")

# Fallback cup→size when warehouse soft_size is missing (no cup tokens in POS).
_CUP_TO_BAND = {
    "a": "small",
    "b": "medium",
    "c": "medium",
    "d": "large",
    "dd": "large",
    "e": "very_large",
    "f": "very_large",
    "g": "very_large",
    "h": "very_large",
}

_NAT_MAP = {
    "russia": "russian woman",
    "russian": "russian woman",
    "poland": "polish woman",
    "polish": "polish woman",
    "ukraine": "ukrainian woman",
    "ukrainian": "ukrainian woman",
    "united states": "american woman",
    "usa": "american woman",
    "american": "american woman",
    "czech": "czech woman",
    "czechia": "czech woman",
}

_TRIAD = {
    "ultra_bsy": {
        "id": "ultra_bsy",
        "family": "sdxl",
        "checkpoint": ".01_Best\\Ultra_Realistic_BSY_XL_V2_Patreon_Pro_Fp16_C45.safetensors",
        "quality": "raw photo, photorealistic, nsfw, candid, natural skin",
        "neg_base": (
            "anime, cartoon, studio seamless backdrop, professional studio lighting, "
            "watermark, phone, smartphone, cellphone, holding phone, implants, "
            "perky breasts, fake breasts, balloon breasts"
        ),
        "steps": 30,
        "cfg": 6.0,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
        "size_mode": "atlas",
    },
    "crp_v17": {
        "id": "crp_v17",
        "family": "pony",
        "checkpoint": "Pony\\cyberrealisticPony_v170.safetensors",
        "quality": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
        "neg_base": (
            "anime, cartoon, studio seamless backdrop, professional studio lighting, "
            "watermark, phone, smartphone, cellphone, holding phone, implants, "
            "perky breasts, fake breasts, balloon breasts"
        ),
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "size_mode": "atlas",
    },
    "crp_v18": {
        "id": "crp_v18",
        "family": "pony",
        "checkpoint": "Pony\\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors",
        "quality": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
        "neg_base": (
            "anime, cartoon, studio seamless backdrop, professional studio lighting, "
            "watermark, phone, smartphone, cellphone, holding phone, implants, "
            "perky breasts, fake breasts, balloon breasts"
        ),
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "size_mode": "restrain",
        "size_override": "large natural breasts",
    },
    "perfection_ilxl": {
        "id": "perfection_ilxl",
        "family": "illustrious",
        "checkpoint": "SDXL\\perfectionRealisticILXL_60.safetensors",
        "quality": "masterpiece, best quality, semi-realistic, muted colors, photographic",
        "neg_base": "worst quality, anime, cartoon, illustration, 3d render, unreal engine, watermark, text, logo, phone, elf ears, pointed ears, glowing runes, magic circle",
        "steps": 30,
        "cfg": 5.0,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
        "size_mode": "atlas",
    },
}

_SCENES = {
    "balcony": {
        "camera": "balcony, city morning, candid snapshot, natural light",
        "act": "1girl, solo, looking at viewer, clothed, cowboy shot",
        "outfit": "wearing cozy sweater, casual clothes",
        "clothed": True,
    },
    "portrait": {
        "camera": "eye level, portrait, soft window light, 85mm, simple indoor",
        "act": "1girl, solo, looking at viewer, upper body, portrait",
        "outfit": "",
        "clothed": False,
    },
    "lived_mirror": {
        "camera": "bathroom mirror, vanity clutter, harsh bathroom light, candid snapshot, mirror in frame",
        "act": "1girl, solo, looking at viewer, mirror reflection, clothed, cowboy shot",
        "outfit": "wearing casual clothes, everyday outfit",
        "clothed": True,
    },
    "body_cast": {
        "camera": "standing, three-quarter view, bedroom, soft window light",
        "act": "1girl, solo, looking at viewer, nude, standing, full body",
        "outfit": "",
        "clothed": False,
    },
}

_FACE_KEEP = (
    "angular face",
    "high cheekbones",
    "full lips",
    "narrow jaw",
    "round eyes",
)


def _load_bridge() -> dict:
    if not _BRIDGE_JSON.is_file():
        raise SystemExit(f"Missing Checkpoint bridge JSON: {_BRIDGE_JSON}")
    return json.loads(_BRIDGE_JSON.read_text(encoding="utf-8"))


def _atlas_profile(atlas_root: Path, slug: str) -> dict:
    path = _profile_path(atlas_root, slug)
    if not path.is_file():
        raise SystemExit(f"Missing Atlas profile: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _profile_path(atlas_root: Path, slug: str) -> Path:
    root = atlas_root.resolve()
    path = profile_metadata_path(slug, "CHARACTER_PROFILE.json", root).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError("Atlas slug must resolve inside the Atlas root") from exc
    return path


def _warehouse_row(slug: str) -> dict | None:
    try:
        from db_paths import ATLAS_AURORA_METRICS_DB
    except ImportError:
        return None
    if not ATLAS_AURORA_METRICS_DB.is_file():
        return None
    con = sqlite3.connect(ATLAS_AURORA_METRICS_DB)
    con.row_factory = sqlite3.Row
    row = con.execute(
        "SELECT * FROM metrics WHERE slug = ?", (slug,)
    ).fetchone()
    con.close()
    return dict(row) if row else None


def _age_from_profile(profile: dict) -> int | None:
    dob = ((profile.get("freeones") or {}).get("dob") or "").strip()
    if not dob:
        dob = ((profile.get("personal") or {}).get("dob") or "").strip()
    if not dob:
        return None
    m = re.search(r"(19|20)\d{2}", dob)
    if not m:
        return None
    year = int(m.group(0))
    return max(18, date.today().year - year)


def _nationality_phrase(raw: str) -> str:
    key = (raw or "").strip().lower()
    if key in _NAT_MAP:
        return _NAT_MAP[key]
    if key.endswith("ian") or key.endswith("ese") or key.endswith("ish"):
        return f"{key} woman"
    return f"{key} woman" if key else "woman"


def _skin_phrase(ethnicity: str) -> str:
    e = (ethnicity or "").lower()
    if "black" in e or "african" in e:
        return "dark skin"
    if "latina" in e or "latin" in e or "hispanic" in e:
        return "olive skin"
    if "east asian" in e or "asian" in e:
        return "fair skin"
    return "fair skin"


def _cup_letter(profile: dict) -> str:
    phys = profile.get("physical") or {}
    letter = (phys.get("cup_letter") or "").strip().lower()
    if not letter:
        cls = (phys.get("cup_size_class") or "").lower()
        m = re.search(r"\b([a-h]|dd)\b", cls)
        letter = m.group(1) if m else "d"
    return "DD" if letter == "dd" else letter.upper()


def _face_thin(tags: list) -> list[str]:
    have = {t.strip().lower(): t.strip() for t in (tags or []) if t}
    out = []
    for want in _FACE_KEEP:
        if want in have:
            out.append(have[want])
    return out[:4]


def _display_name(slug: str, profile: dict) -> str:
    tw = (profile.get("trigger_word") or slug.replace("_", " ")).strip()
    # Drop trailing numeric disambiguators like kay_lovely_2 → kay lovely
    tw = re.sub(r"_\d+$", "", tw.replace(" ", "_")).replace("_", " ")
    return " ".join(w.capitalize() for w in tw.split())


def _resolve_quadrant(profile: dict, warehouse: dict | None) -> str:
    if warehouse and warehouse.get("quadrant"):
        return str(warehouse["quadrant"]).strip().upper()
    q = (
        (profile.get("aurora") or {}).get("aurora_quadrant")
        or profile.get("aurora_quadrant")
        or "Q3"
    )
    # Normalize "Q4 - Hip…" → Q4
    m = re.match(r"(Q[1-4])", str(q).strip(), re.I)
    return m.group(1).upper() if m else "Q3"


def _soft_size_band(
    profile: dict, warehouse: dict | None, bridge: dict
) -> tuple[str, str]:
    """Return (band, POS phrase). Prefer warehouse soft_size."""
    phrases = bridge.get("soft_size_phrases") or {}
    band = None
    if warehouse and warehouse.get("soft_size"):
        band = str(warehouse["soft_size"]).strip().lower()
    if not band or band == "unknown":
        letter = _cup_letter(profile).lower()
        if letter == "dd":
            letter = "dd"
        band = _CUP_TO_BAND.get(letter, "large")
    phrase = phrases.get(band) or "large natural breasts"
    return band, phrase


def _silhouette_cast(q: str, warehouse: dict | None, bridge: dict) -> dict:
    qrow = (bridge.get("quadrants") or {}).get(q) or (bridge.get("quadrants") or {})["Q3"]
    pos_bits = [qrow["pos"]]
    for opt in qrow.get("pos_optional") or []:
        # Q4: optional wide hips reinforce. Never auto-add athletic (fitness-type only).
        if q == "Q4" and opt == "wide hips":
            pos_bits.append(opt)
            break
    return {
        "quadrant": q,
        "cast_id": qrow.get("cast_id"),
        "cast_label": qrow.get("cast_label"),
        "body_type_ref": qrow.get("body_type_ref"),
        "confidence": qrow.get("confidence"),
        "pos": ", ".join(pos_bits),
        "neg": qrow.get("neg") or "",
        "avoid_pos": list(qrow.get("avoid_pos") or []),
        "notes": qrow.get("notes") or "",
    }


def _aurora_block(
    profile: dict, warehouse: dict | None, q: str, soft_band: str
) -> dict:
    pa = profile.get("aurora") or {}
    if warehouse and warehouse.get("has_bwh"):
        return {
            "quadrant": warehouse.get("quadrant") or q,
            "whr": warehouse.get("whr"),
            "tier": warehouse.get("whr_tier"),
            "soft_size": warehouse.get("soft_size") or soft_band,
            "bwh": warehouse.get("bwh"),
            "delta_bust": warehouse.get("delta_bust"),
            "delta_hip": warehouse.get("delta_hip"),
            "curve_driver": warehouse.get("curve_driver"),
            "bust_in": warehouse.get("bust"),
            "waist_in": warehouse.get("waist"),
            "hip_in": warehouse.get("hip"),
            "tier_reconcile": warehouse.get("tier_reconcile"),
            "hang": warehouse.get("hang"),
            "natural_hang_affinity": warehouse.get("natural_hang_affinity"),
            "source": "atlas_aurora_metrics.db",
        }
    return {
        "quadrant": q,
        "whr": pa.get("whr"),
        "tier": pa.get("tier") or profile.get("aurora_tier"),
        "soft_size": pa.get("soft_size") or soft_band,
        "bwh": pa.get("bwh"),
        "curve_driver": pa.get("curve_driver"),
        "hang": pa.get("hang") or profile.get("hang"),
        "natural_hang_affinity": pa.get("natural_hang_affinity"),
        "tier_reconcile": "missing_warehouse" if warehouse is None else "missing_bwh",
        "source": "atlas_profile",
    }


def bridge(
    profile: dict,
    slug: str,
    *,
    include_trigger: bool,
    age_override: int | None = None,
    atlas_root: Path | None = None,
) -> dict:
    atlas_root = atlas_root or _DEFAULT_ATLAS
    bridge_cfg = _load_bridge()
    warehouse = _warehouse_row(slug)
    phys = profile.get("physical") or {}
    age = age_override if age_override is not None else _age_from_profile(profile)
    nat = _nationality_phrase(phys.get("nationality") or "")
    skin = _skin_phrase(phys.get("ethnicity") or "")
    hair = f"long {phys.get('hair_color') or 'dark'} hair"
    eyes = f"{phys.get('eye_color') or 'brown'} eyes"
    cup_letter = _cup_letter(profile)
    q = _resolve_quadrant(profile, warehouse)
    soft_band, size_atlas = _soft_size_band(profile, warehouse, bridge_cfg)
    sil = _silhouette_cast(q, warehouse, bridge_cfg)
    face_bits = _face_thin(profile.get("face_generation_tags") or [])
    glue = bridge_cfg.get("soft_size_glue") or "soft natural hang, subtle asymmetry"
    dead_pos = list(bridge_cfg.get("dead_pos") or [])
    screening = bridge_cfg.get("screening_default") or {}
    body_ckpts = list(screening.get("body_cast") or ["crp_v17", "ultra_bsy"])

    core_parts = ["1girl"]
    if age:
        core_parts.append(str(age))
    core_parts.extend([skin, nat, hair, eyes])
    if include_trigger and profile.get("trigger_word"):
        core_parts.insert(1, profile["trigger_word"])
    core_parts.extend(face_bits)
    if sil["pos"]:
        core_parts.append(sil["pos"])

    prompt_lock_subject = ", ".join(core_parts)
    neg_identity = (
        f"{sil['neg']}, flat chest, small breasts, implants, perky breasts, "
        f"fake breasts, balloon breasts"
        if sil["neg"]
        else "flat chest, small breasts, implants, perky breasts, fake breasts, balloon breasts"
    )

    name = _display_name(slug, profile)
    handle = "@" + re.sub(r"_\d+$", "", slug).replace("_", ".")
    age_note = ""
    if age_override is not None:
        age_note = f" Age locked at {age_override} (era prompt; DOB-derived age ignored)."
    aurora = _aurora_block(profile, warehouse, q, soft_band)
    bio = (
        f"{name}. Atlas → Aurora → Checkpoint Reproduction Card. "
        f"{nat.replace(' woman', '').title()}, {phys.get('hair_color')} hair, "
        f"{phys.get('eye_color')} eyes. Grade Aurora {q} "
        f"({aurora.get('tier') or '?'}); Soft Size `{soft_band}` → `{size_atlas}`. "
        f"Cup letter {cup_letter} is Atlas source only — never POS.{age_note}"
    )

    adapters = {}
    for ckpt_id, base in _TRIAD.items():
        row = dict(base)
        if row.get("size_mode") == "restrain":
            size = row.get("size_override") or "large natural breasts"
        else:
            size = size_atlas
        row["size"] = size
        row["size_glue"] = glue
        row["do"] = list(
            {
                "ultra_bsy": [
                    "Prefer clothed lived-in for social read",
                    f"Soft Size → {size_atlas} (band {soft_band})",
                ],
                "crp_v17": [
                    "Clothes lock: outfit in subject + NEG nude when clothed",
                    "Discovery-pair default for body-cast boards",
                ],
                "crp_v18": [
                    "Restrain size vs Atlas F+ — large natural not very large pile",
                    "Editorial prior; keep prompt thin",
                ],
                "perfection_ilxl": [
                    "Use Perfection family quality tags from fantasy_peek_real evidence",
                    "Treat as soft-real/photo-adjacent, not a CRP drop-in",
                ],
            }[ckpt_id]
        )
        row["dont"] = list(
            {
                "ultra_bsy": ["Paste cup letters", "Dump full face_generation_tags", "Aurora compounds in POS"],
                "crp_v17": ["Act-only clothed without subject outfit", "Cup letters", "Aurora Q names in POS"],
                "crp_v18": [
                    "Soft Size pile / pendulous weights by default",
                    "Include trigger_word without Char LoRA",
                ],
                "perfection_ilxl": [
                    "Use Pony quality tags",
                    "Treat Aurora taxonomy as literal prompt tokens",
                ],
            }[ckpt_id]
        )
        for k in ("size_mode", "size_override"):
            row.pop(k, None)
        adapters[ckpt_id] = row

    # Paste recipes for preferred Discovery-pair ckpts
    paste_recipes = {}
    for ckpt_id in body_ckpts:
        ad = adapters[ckpt_id]
        bits = [ad["quality"], prompt_lock_subject, ad["size"], ad["size_glue"]]
        paste_recipes[ckpt_id] = ", ".join(bits)

    checkpoint_cast = {
        "silhouette_pos": sil["pos"],
        "silhouette_neg": sil["neg"],
        "soft_size_band": soft_band,
        "soft_size_phrase": size_atlas,
        "soft_size_glue": glue,
        "dead_pos": dead_pos,
        "avoid_pos": sil["avoid_pos"],
        "confidence": sil["confidence"],
        "bridge_json": str(_BRIDGE_JSON.as_posix()),
        "notes": sil["notes"],
    }

    return {
        "schema_version": 2,
        "slug": slug,
        "display_name": name,
        "handle": handle,
        "age": age,
        "nationality": (phys.get("nationality") or "").title(),
        "role": "atlas_bridge",
        "bio": bio,
        "atlas": {
            "atlas_slug": slug,
            "atlas_path": str(profile_metadata_path(slug, "CHARACTER_PROFILE.json", atlas_root)),
            "trigger_word": profile.get("trigger_word"),
            "aurora_quadrant": q,
            "aurora_tier": aurora.get("tier"),
            "cup_letter_source": cup_letter,
            "include_trigger_in_prompt": include_trigger,
            "age_override": age_override,
            "age_from_dob": _age_from_profile(profile),
            "images_dir": str(images_root(slug, atlas_root)),
            "freeones_slug": (profile.get("freeones") or {}).get("slug"),
            "freeones_url": (profile.get("freeones") or {}).get("profile_url")
            or profile.get("source_url"),
        },
        "aurora": aurora,
        "checkpoint_cast": checkpoint_cast,
        "prompt_lock": {
            "subject": prompt_lock_subject,
            "notes": (
                "Bridged from Atlas: nationality + skin + hair/eyes + thin face + "
                "Checkpoint silhouette keepers (not Aurora compounds). "
                "No cup letters. Soft Size is a separate ladder phrase. "
                "trigger_word omitted unless include_trigger."
            ),
            "neg_identity": neg_identity,
        },
        "body_type_ref": sil.get("body_type_ref"),
        "size_defaults": {
            "atlas_soft_size": size_atlas,
            "soft_size_band": soft_band,
            "lived_in_clothed": (
                size_atlas
                if soft_band in {"small", "medium", "large"}
                else "large natural breasts"
            ),
            "lived_in_glue": glue,
            "avoid_default": [
                f"{cup_letter} cup",
                "cup letters",
                "(pendulous:1.2)",
                "teardrop weights",
                *dead_pos[:5],
            ],
            "evidence": (
                "cookbooks/body/AURORA.md + AURORA_CHECKPOINT_BRIDGE.json + "
                "silhouette_word_ablation/GRADES.md"
            ),
        },
        "reproduce": {
            "screening_mode": "discovery_pair",
            "default_ckpts": body_ckpts,
            "triad_ckpts": list(screening.get("likeness_lived_in") or list(_TRIAD)),
            "seed_role": "screening",
            "paste_recipes": paste_recipes,
            "compose_order": ["quality", "camera", "subject", "act"],
            "scene_default": "body_cast",
        },
        "ckpt_adapters": adapters,
        "compose": {
            "part_order": ["quality", "camera", "subject", "act"],
            "global_avoid_tokens": [
                "phone",
                "smartphone",
                "cellphone",
                "holding phone",
            ],
        },
        "do": [
            "Read Atlas via this Reproduction Card — do not paste identity_tags raw",
            "Grade in Aurora; prompt only with Checkpoint keepers + Soft Size ladder",
            "Discovery pair (CRP v17 + Ultra) for body-cast boards",
            "One silhouette set only — no Q1+Q4 mix",
        ],
        "dont": [
            "Paste cup letters into POS",
            "Paste Aurora compounds / Q names into POS",
            "Dump all face_generation_tags (token soup)",
            "Put trigger_word in POS without Char LoRA",
            *dead_pos,
        ],
        "updated_at": date.today().isoformat(),
    }


def build_run_context(
    slug: str, checkpoint_path: str, *, atlas_root: Path | None = None
) -> dict:
    """Compile the live Atlas, Aurora, and checkpoint evidence to pin to one run.

    This snapshot is run metadata, not a new source of truth. Profile and bridge
    files remain canonical; Aurora metrics remain a derived warehouse projection.
    """
    import hashlib
    from datetime import datetime, timezone

    atlas_root = atlas_root or _DEFAULT_ATLAS
    profile_path = _profile_path(atlas_root, slug)
    if not profile_path.is_file():
        raise ValueError(f"Missing Atlas profile: {profile_path}")
    profile_bytes = profile_path.read_bytes()
    profile = json.loads(profile_bytes.decode("utf-8"))
    pack = bridge(profile, slug, include_trigger=False, atlas_root=atlas_root)
    bridge_bytes = _BRIDGE_JSON.read_bytes()
    warehouse = _warehouse_row(slug)

    def normalized_path(value: str) -> str:
        return str(value).replace("/", "\\").casefold()

    wanted = normalized_path(checkpoint_path)
    adapter = next(
        (
            row
            for row in pack["ckpt_adapters"].values()
            if normalized_path(row.get("checkpoint", "")) == wanted
        ),
        None,
    )
    models_root = (_PIPELINE.parent / "Models" / "checkpoints").resolve()
    model_path = (models_root / checkpoint_path.replace("\\", "/")).resolve()
    try:
        model_path.relative_to(models_root)
    except ValueError:
        model_path = None
    model_file = {"path": str(model_path) if model_path else None, "exists": False}
    if model_path and model_path.is_file():
        stat = model_path.stat()
        model_file.update(
            exists=True,
            size_bytes=stat.st_size,
            modified_at_utc=datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
        )
    bridge_config = json.loads(bridge_bytes.decode("utf-8"))
    schema_path = _PIPELINE / "manual_analysis" / "matrices" / "body_calib" / "AURORA_BODY_SCHEMA.json"
    schema_bytes = schema_path.read_bytes() if schema_path.is_file() else b""
    aurora_row = warehouse or pack["aurora"]
    warehouse_path = _warehouse_path()
    warehouse_mtime = None
    if warehouse_path and warehouse_path.is_file():
        warehouse_mtime = datetime.fromtimestamp(
            warehouse_path.stat().st_mtime, timezone.utc
        ).isoformat()
    aurora_row_bytes = json.dumps(aurora_row, sort_keys=True, separators=(",", ":")).encode("utf-8")
    snapshot = {
        "schema_version": 1,
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "atlas": {
            "slug": slug,
            "profile_path": str(profile_path),
            "profile_sha256": hashlib.sha256(profile_bytes).hexdigest(),
        },
        "aurora": {
            "metrics": pack["aurora"],
            "source": pack["aurora"].get("source"),
            "warehouse_path": str(warehouse_path) if warehouse_path else None,
            "warehouse_file_mtime_utc": warehouse_mtime,
            "row_sha256": hashlib.sha256(aurora_row_bytes).hexdigest(),
            "schema_path": str(schema_path),
            "schema_sha256": hashlib.sha256(schema_bytes).hexdigest() if schema_bytes else None,
        },
        "checkpoint_taxonomy": {
            "selected_path": checkpoint_path,
            "adapter_id": adapter.get("id") if adapter else None,
            "adapter": adapter,
            "comfyui_model_file": model_file,
            "bridge_path": str(_BRIDGE_JSON),
            "bridge_sha256": hashlib.sha256(bridge_bytes).hexdigest(),
            "taxonomy_version": bridge_config.get("schema_version"),
        },
        "prompt_lock": pack["prompt_lock"],
        "checkpoint_cast": pack["checkpoint_cast"],
    }
    fingerprint_payload = {key: value for key, value in snapshot.items() if key != "captured_at_utc"}
    canonical = json.dumps(fingerprint_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    snapshot["snapshot_sha256"] = hashlib.sha256(canonical).hexdigest()
    return snapshot


def _warehouse_path() -> Path | None:
    try:
        from db_paths import ATLAS_AURORA_METRICS_DB
    except ImportError:
        return None
    return ATLAS_AURORA_METRICS_DB


def render_triad(pack: dict, scene_id: str) -> dict:
    scene = _SCENES[scene_id]
    out = {}
    for ckpt_id, ad in pack["ckpt_adapters"].items():
        size = ad.get("size") or pack["size_defaults"]["atlas_soft_size"]
        glue = ad.get("size_glue") or pack["size_defaults"]["lived_in_glue"]
        subj_bits = [pack["prompt_lock"]["subject"]]
        if scene.get("outfit"):
            subj_bits.append(scene["outfit"])
        subj_bits.extend([size, glue])
        subject = ", ".join(subj_bits)
        parts = {
            "quality": ad["quality"],
            "camera": scene["camera"],
            "subject": subject,
            "act": scene["act"],
        }
        order = pack["compose"]["part_order"]
        positive = ", ".join(parts[k] for k in order if parts.get(k))
        negs = [ad["neg_base"], pack["prompt_lock"]["neg_identity"]]
        if scene.get("clothed"):
            negs.append("nude, topless, naked")
        negative = ", ".join(negs)
        out[ckpt_id] = {
            "checkpoint": ad["checkpoint"],
            "family": ad["family"],
            "steps": ad["steps"],
            "cfg": ad["cfg"],
            "sampler": ad["sampler"],
            "scheduler": ad["scheduler"],
            "positive": positive,
            "negative": negative,
            "parts": parts,
        }
    return out


def _gallery_stats(slug: str, atlas_root: Path) -> tuple[int, list[str]]:
    gdir = images_root(slug, atlas_root)
    if not gdir.is_dir():
        return 0, []
    imgs = sorted(
        p for p in gdir.rglob("*")
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        and not {"archive", "duplicates"}.intersection(part.lower() for part in p.relative_to(gdir).parts)
    )
    return len(imgs), [str(p) for p in imgs[:6]]


def _render_card(pack: dict, renders: dict, scene_id: str, n_gal: int) -> str:
    a = pack["aurora"]
    cc = pack["checkpoint_cast"]
    atlas = pack["atlas"]
    repro = pack["reproduce"]
    era = ""
    if atlas.get("age_override") is not None:
        era = (
            f" · era age **{atlas['age_override']}** "
            f"(DOB age {atlas.get('age_from_dob')})"
        )
    fo = atlas.get("freeones_url") or ""
    fo_line = f"[Freeones]({fo})" if fo else "—"

    bwh = a.get("bwh") or "—"
    whr = a.get("whr")
    whr_s = f"{whr:.3f}" if isinstance(whr, (int, float)) else (whr or "—")

    lines = [
        f"# {pack['display_name']} · Reproduction Card",
        "",
        f"{pack['handle']} · **{pack.get('age') or '?'}**{era} · "
        f"{pack.get('nationality') or '?'} · Atlas `{atlas['atlas_slug']}`",
        "",
        "---",
        "",
        "## About",
        "",
        pack["bio"],
        "",
        f"- Freeones: {fo_line}",
        f"- Trigger (metadata only): `{atlas.get('trigger_word') or '—'}`",
        f"- Gallery stills: **{n_gal}** (grade / future LoRA — not default img2img)",
        "",
        "## Aurora stats (grade / cast — not POS)",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Quadrant | **{a.get('quadrant') or '—'}** |",
        f"| WHR tier | {a.get('tier') or '—'} (WHR {whr_s}) |",
        f"| Soft Size band | `{a.get('soft_size') or cc.get('soft_size_band')}` |",
        f"| BWH (inches) | `{bwh}` |",
        f"| Curve driver | {a.get('curve_driver') or '—'} |",
        f"| Tier reconcile | {a.get('tier_reconcile') or '—'} |",
        f"| Source cup (Atlas only) | {atlas.get('cup_letter_source')} — never POS |",
        "",
        f"Body type ref: [`{pack.get('body_type_ref')}`]"
        f"(../{pack.get('body_type_ref')}/) · "
        f"Aurora source: `{a.get('source')}`",
        "",
        "## Reproduce (Checkpoint Taxonomy)",
        "",
        f"**Screening mode:** `{repro.get('screening_mode')}` · "
        f"ckpts: {', '.join(f'`{c}`' for c in repro.get('default_ckpts') or [])}",
        "",
        f"**Prompt lock:** `{pack['prompt_lock']['subject']}`",
        "",
        f"**Silhouette keepers:** `{cc.get('silhouette_pos')}`  ",
        f"**Silhouette NEG:** `{cc.get('silhouette_neg')}`  ",
        f"**Soft Size POS:** `{cc.get('soft_size_phrase')}` + `{cc.get('soft_size_glue')}`",
        "",
        f"Confidence: {cc.get('confidence') or '—'}  ",
        f"Notes: {cc.get('notes') or '—'}",
        "",
        "### Paste recipes (Discovery pair)",
        "",
    ]
    for ckpt_id in repro.get("default_ckpts") or []:
        recipe = (repro.get("paste_recipes") or {}).get(ckpt_id)
        if not recipe:
            continue
        ad = pack["ckpt_adapters"][ckpt_id]
        lines += [
            f"#### {ckpt_id}",
            "",
            f"- checkpoint: `{ad['checkpoint']}`",
            f"- {ad['steps']} steps · CFG {ad['cfg']} · {ad['sampler']}/{ad['scheduler']}",
            "",
            "```",
            recipe,
            "```",
            "",
        ]

    lines += [
        f"Full scene renders (`{scene_id}`) → [`TRIAD_PROMPTS.md`](TRIAD_PROMPTS.md)",
        "",
        "## Do / Don't",
        "",
        "**Do**",
        "",
    ]
    for d in pack.get("do") or []:
        lines.append(f"- {d}")
    lines += ["", "**Don't**", ""]
    for d in (pack.get("dont") or [])[:12]:
        lines.append(f"- `{d}`" if d in (cc.get("dead_pos") or []) else f"- {d}")

    lines += [
        "",
        "## Links",
        "",
        f"- Atlas: `{atlas['atlas_path']}`",
        f"- Machine pack: [`character.json`](character.json)",
        f"- Bridge JSON: [`AURORA_CHECKPOINT_BRIDGE.json`]"
        f"(../../cookbooks/body/AURORA_CHECKPOINT_BRIDGE.json)",
        f"- Prose bridge: [`AURORA.md`](../../cookbooks/body/AURORA.md)",
        f"- Refs: [`REFS.md`](REFS.md)",
        "",
        f"_Generated {pack.get('updated_at')} by `atlas_character_bridge.py` — "
        f"compile only; Atlas / Aurora warehouse / cookbooks remain SoT._",
        "",
    ]
    return "\n".join(lines)


def _render_sheet_stub(pack: dict) -> str:
    a = pack["aurora"]
    return f"""# {pack['display_name']} · {pack['handle']}

**{pack.get('age') or '?'}** · {pack.get('nationality') or '?'} · Aurora {a.get('quadrant')} · Soft Size `{a.get('soft_size')}`

{pack['bio']}

Full Freeones-style reproduce card → [`CARD.md`](CARD.md) · machine → [`character.json`](character.json)
"""


def _merge_preserved(pack: dict, existing: dict) -> None:
    """Keep human-graded likeness / hang notes when regenerating a pack."""
    for key in ("likeness", "provenance", "seeds"):
        if key in existing and key not in pack:
            pack[key] = existing[key]
    old_size = existing.get("size_defaults") or {}
    new_size = pack.setdefault("size_defaults", {})
    for k in ("hang_act", "hang_act_notes", "preferred_bwh", "preferred_aurora_q", "preferred_whr"):
        if k in old_size and k not in new_size:
            new_size[k] = old_size[k]
    # Prefer existing body_type_ref when it is a hang specialist
    old_ref = existing.get("body_type_ref")
    if old_ref and "hang" in str(old_ref) and not (pack.get("body_type_ref") or "").endswith("hang"):
        pack["body_type_ref"] = old_ref


def write_pack(
    pack: dict,
    renders: dict,
    scene_id: str,
    *,
    atlas_root: Path | None = None,
) -> Path:
    atlas_root = atlas_root or _DEFAULT_ATLAS
    out_dir = _CHARS / pack["slug"]
    out_dir.mkdir(parents=True, exist_ok=True)
    existing_path = out_dir / "character.json"
    if existing_path.is_file():
        try:
            _merge_preserved(pack, json.loads(existing_path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            pass
    n_gal, sample = _gallery_stats(pack["slug"], atlas_root)
    pack["atlas"]["gallery_image_count"] = n_gal
    pack["atlas"]["gallery_sample"] = sample
    pack["refs_policy"] = {
        "use_for": [
            "VLM / human likeness grade vs gens",
            "future Char LoRA dataset shortlist",
            "optional IP-Adapter lane if Art whitelist adds it",
        ],
        "not_default": [
            "plain img2img for new scenes — holds pose/composition more than identity",
            "dumping gallery captions into POS",
        ],
        "note": (
            "IP-Adapter / InstantID not on ComfyUI-Art whitelist today "
            "(see agents/research/2026-10-03-character-consistency-local.md). "
            "Until then: prompt_lock + gallery grade; Char LoRA later."
        ),
    }
    (out_dir / "character.json").write_text(
        json.dumps(pack, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "CARD.md").write_text(
        _render_card(pack, renders, scene_id, n_gal), encoding="utf-8"
    )
    (out_dir / "SHEET.md").write_text(_render_sheet_stub(pack), encoding="utf-8")

    lines = [
        f"# {pack['display_name']} — Screening Triad prompts",
        "",
        f"Scene: `{scene_id}` · Reproduction Card from Atlas `{pack['atlas']['atlas_slug']}`",
        "",
        "Part order: quality → camera → subject → act",
        "",
        "Human card → [`CARD.md`](CARD.md)",
        "",
    ]
    preferred = set(pack.get("reproduce", {}).get("default_ckpts") or [])
    for ckpt_id, r in renders.items():
        mark = " · Discovery pair" if ckpt_id in preferred else ""
        lines += [
            f"## {ckpt_id}{mark}",
            "",
            f"- checkpoint: `{r['checkpoint']}`",
            f"- {r['steps']} steps · CFG {r['cfg']} · {r['sampler']}/{r['scheduler']}",
            "",
            "**Positive**",
            "",
            "```",
            r["positive"],
            "```",
            "",
            "**Negative**",
            "",
            "```",
            r["negative"],
            "```",
            "",
        ]
    (out_dir / "TRIAD_PROMPTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    ref_lines = [
        f"# {pack['display_name']} — refs",
        "",
        f"Atlas profile: `{pack['atlas']['atlas_path']}`",
        f"Galleries: `{pack['atlas'].get('galleries_dir')}` ({n_gal} images)",
        f"Reproduction Card: [`CARD.md`](CARD.md)",
        "",
        "## How to use images",
        "",
        "| Use | Now? | Why |",
        "|---|---|---|",
        "| Human / VLM likeness grade | **yes** | side-by-side vs gens |",
        "| Char LoRA dataset shortlist | later | curated face/body picks |",
        "| IP-Adapter / InstantID | **not yet** | not on ComfyUI-Art whitelist |",
        "| Plain img2img | usually **no** | locks pose/scene more than face identity |",
        "",
        pack["refs_policy"]["note"],
        "",
        "## Sample gallery paths",
        "",
    ]
    for p in sample:
        ref_lines.append(f"- `{p}`")
    if not sample:
        ref_lines.append("- _(no gallery images found)_")
    ref_lines.append("")
    (out_dir / "REFS.md").write_text("\n".join(ref_lines), encoding="utf-8")
    return out_dir


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("slug", help="Atlas persona slug, e.g. kay_lovely_2")
    ap.add_argument("--atlas", type=Path, default=_DEFAULT_ATLAS)
    ap.add_argument("--write", action="store_true", help="Write characters/{slug}/ pack")
    ap.add_argument(
        "--include-trigger",
        action="store_true",
        help="Put trigger_word into subject (Char LoRA path only)",
    )
    ap.add_argument(
        "--scene",
        default="body_cast",
        choices=sorted(_SCENES),
        help="Demo scene for TRIAD_PROMPTS render (default: body_cast)",
    )
    ap.add_argument(
        "--age",
        type=int,
        default=None,
        help="Override age in prompt (era lock, e.g. 26). Default: from Atlas DOB.",
    )
    args = ap.parse_args()
    profile = _atlas_profile(args.atlas, args.slug)
    pack = bridge(
        profile,
        args.slug,
        include_trigger=args.include_trigger,
        age_override=args.age,
        atlas_root=args.atlas,
    )
    renders = render_triad(pack, args.scene)
    print(
        json.dumps(
            {
                "slug": args.slug,
                "aurora": pack["aurora"],
                "checkpoint_cast": {
                    k: pack["checkpoint_cast"][k]
                    for k in (
                        "silhouette_pos",
                        "soft_size_phrase",
                        "soft_size_band",
                        "dead_pos",
                    )
                },
                "prompt_lock": pack["prompt_lock"],
                "sizes": {k: v.get("size") for k, v in pack["ckpt_adapters"].items()},
            },
            indent=2,
        )
    )
    print("\n=== DISCOVERY-PAIR PASTE ===\n")
    for ckpt_id, recipe in (pack["reproduce"].get("paste_recipes") or {}).items():
        print(f"--- {ckpt_id} ---")
        print(recipe)
        print()
    if args.write:
        out = write_pack(pack, renders, args.scene, atlas_root=args.atlas)
        print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
