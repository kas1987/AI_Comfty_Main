"""
Character Arc — bridges models.db personality data with scene_taxonomy.db
frame history and dirty_talk.py line selection.

Answers:
  - "What lines would Alina Lopez say during a blowbang climax?" (playful + peak)
  - "What heat curve fits a shy-to-passionate archetype?"
  - "What scenes has Cas Summer appeared in, and what emotional beats?"

Usage:
  python character_arc.py --profile 44          # Alina Lopez full profile
  python character_arc.py --lines 44 cowgirl climax  # matched dialogue
  python character_arc.py --arc-report 44       # scene heat progression
  python character_arc.py --all-profiles        # table of all linked performers
  python character_arc.py --seed 44             # seed arc beats for a performer
"""
import argparse, sqlite3, json
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB


MODELS_DB   = Path("D:/.000_AI/models.db")
TAXONOMY_DB = SCENE_TAXONOMY_DB

# ─────────────────────────────────────────────────────────────────────────────
# Personality → line filter mapping
# Maps voice_personality to dirty_talk filter criteria
# ─────────────────────────────────────────────────────────────────────────────
PERSONALITY_FILTERS = {
    "playful":    {"pov_pref": ["she_speaks", "she_reacts"], "intensity_bonus": 0,   "heat_pref": ["warm","hot","peak"]},
    "submissive": {"pov_pref": ["she_reacts", "narrator"],    "intensity_bonus": -1,  "heat_pref": ["warm","hot"]},
    "dominant":   {"pov_pref": ["she_speaks"],                "intensity_bonus": +1,  "heat_pref": ["hot","peak"]},
    "sensual":    {"pov_pref": ["narrator", "she_speaks"],    "intensity_bonus": 0,   "heat_pref": ["warm","hot"]},
    "innocent":   {"pov_pref": ["she_speaks", "she_reacts"],  "intensity_bonus": -2,  "heat_pref": ["cold","warm"]},
    "bratty":     {"pov_pref": ["she_speaks"],                "intensity_bonus": +1,  "heat_pref": ["hot","peak"]},
    "mysterious": {"pov_pref": ["narrator"],                  "intensity_bonus": 0,   "heat_pref": ["warm","hot"]},
    "aggressive": {"pov_pref": ["she_speaks"],                "intensity_bonus": +2,  "heat_pref": ["peak"]},
    "romantic":   {"pov_pref": ["she_speaks", "she_reacts"],  "intensity_bonus": -1,  "heat_pref": ["cold","warm","hot"]},
    "curious":    {"pov_pref": ["she_speaks", "she_reacts"],  "intensity_bonus": -1,  "heat_pref": ["cold","warm"]},
}

# Emotional archetype → default heat curve for a scene
ARCHETYPE_HEAT_CURVE = {
    # 6 elements — maps 1:1 to phases: warmup, warmup, mid_act, mid_act, climax, aftermath
    "warm-throughout":       ["warm","hot","hot","peak","peak","aftermath_glow"],
    "cold-to-warm":          ["cold","cold","warm","hot","peak","aftermath_glow"],
    "passionate-from-start": ["hot","peak","peak","peak","peak","aftermath_glow"],
    "shy-to-passionate":     ["cold","warm","warm","hot","peak","aftermath_glow"],
    "icy-minimal":           ["cold","cold","warm","warm","hot","hot"],
    "sensual-steady":        ["warm","warm","hot","peak","peak","aftermath_glow"],
}

SCHEMA_EXT = """
CREATE TABLE IF NOT EXISTS performer_arc (
    arc_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    model_id      INTEGER NOT NULL,
    model_name    TEXT NOT NULL,
    scene_label   TEXT,                  -- e.g. "blowbang_session_001"
    act_category  TEXT,
    heat_curve    TEXT DEFAULT '[]',     -- JSON list of heat_level per beat
    current_beat  INTEGER DEFAULT 0,    -- index into heat_curve
    archetype     TEXT,
    voice_personality TEXT,
    notes         TEXT,
    created_at    TEXT DEFAULT (datetime('now')),
    updated_at    TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS arc_beat (
    beat_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    arc_id        INTEGER NOT NULL REFERENCES performer_arc(arc_id),
    beat_index    INTEGER NOT NULL,
    phase         TEXT NOT NULL,        -- warmup|mid_act|climax|aftermath
    heat_level    TEXT NOT NULL,
    frame_id      INTEGER,              -- optional: linked reference frame
    line_used     TEXT,                 -- which dirty_talk line was used
    emotion_note  TEXT,                 -- director note for this beat
    logged_at     TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_pa_model ON performer_arc(model_id);
CREATE INDEX IF NOT EXISTS idx_ab_arc   ON arc_beat(arc_id);
"""


def connect_taxonomy() -> sqlite3.Connection:
    conn = sqlite3.connect(str(TAXONOMY_DB))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_EXT)
    return conn


def connect_models() -> sqlite3.Connection:
    conn = sqlite3.connect(str(MODELS_DB))
    conn.row_factory = sqlite3.Row
    return conn


def get_model(model_id: int) -> dict | None:
    conn = connect_models()
    r = conn.execute("""
        SELECT model_id, model_name, emotional_archetype, voice_personality,
               arc_key, voice_preset, voice_region, ethnicity, boobs,
               nickname, persona_summary
        FROM models WHERE model_id=?
    """, (model_id,)).fetchone()
    conn.close()
    return dict(r) if r else None


def get_linked_performers(tc: sqlite3.Connection) -> list[dict]:
    """All performers in frame_model, enriched with models.db personality data."""
    mc = connect_models()
    rows = tc.execute("""
        SELECT fm.model_id, fm.model_name, COUNT(*) frames,
               GROUP_CONCAT(DISTINCT rf.act_category) acts
        FROM frame_model fm
        JOIN ref_frame rf ON fm.frame_id = rf.frame_id
        GROUP BY fm.model_id
        ORDER BY frames DESC
    """).fetchall()
    result = []
    for r in rows:
        model = mc.execute(
            "SELECT emotional_archetype, voice_personality, arc_key FROM models WHERE model_id=?",
            (r["model_id"],)
        ).fetchone()
        entry = dict(r)
        if model:
            entry.update(dict(model))
        result.append(entry)
    mc.close()
    return result


def get_character_lines(
    tc: sqlite3.Connection,
    model_id: int,
    act: str,
    phase: str,
    n: int = 4,
) -> list[dict]:
    """Return dirty_talk lines matched to a performer's voice_personality.
    Performer-specific lines (tagged with arc_key) are always included first."""
    import random
    model = get_model(model_id)
    if not model:
        return []

    personality = model.get("voice_personality") or "sensual"
    arc_key = model.get("arc_key") or ""
    filters = PERSONALITY_FILTERS.get(personality, PERSONALITY_FILTERS["sensual"])
    heat_prefs = filters["heat_pref"]
    int_bonus = filters["intensity_bonus"]
    pov_pref = filters["pov_pref"]

    if phase == "climax":
        imin, imax = 3, 5
    else:
        imin = max(1, 2 + int_bonus)
        imax = min(5, 4 + int_bonus)

    if phase == "aftermath":
        heat_filter = "aftermath_glow"
    elif phase == "climax":
        heat_filter = "peak"
    elif phase == "warmup":
        heat_filter = heat_prefs[0]
    else:
        heat_filter = heat_prefs[min(1, len(heat_prefs) - 1)]

    # Strip "arc_" prefix: arc_cas_summer → cas_summer
    persona_tag = arc_key.replace("arc_", "", 1) if arc_key.startswith("arc_") else arc_key

    # Persona-specific lines first (tagged with performer's short key)
    persona_rows: list[dict] = []
    if persona_tag:
        persona_rows = [dict(r) for r in tc.execute("""
            SELECT line_id, act_type, phase, intensity, pov, heat_level, emotion_arc, line, tags
            FROM dirty_talk
            WHERE phase = ?
              AND tags LIKE ?
            ORDER BY RANDOM()
            LIMIT ?
        """, (phase, f'%"{persona_tag}"%', n)).fetchall()]

    # Generic/act lines to fill the rest
    generic_rows = [dict(r) for r in tc.execute("""
        SELECT line_id, act_type, phase, intensity, pov, heat_level, emotion_arc, line, tags
        FROM dirty_talk
        WHERE phase = ?
          AND intensity BETWEEN ? AND ?
          AND (act_type = ? OR act_type IS NULL)
          AND heat_level = ?
          AND (tags NOT LIKE '%"' || ? || '"%' OR ? = '')
        ORDER BY RANDOM()
        LIMIT ?
    """, (phase, imin, imax, act, heat_filter, persona_tag, persona_tag, n * 3)).fetchall()]

    combined = persona_rows + sorted(generic_rows, key=lambda r: (
        0 if r["pov"] in pov_pref[:1] else
        1 if r["pov"] in pov_pref else 2
    ))
    # Deduplicate by line_id while preserving order
    seen: set = set()
    result = []
    for r in combined:
        if r["line_id"] not in seen:
            seen.add(r["line_id"])
            result.append(r)
    return result[:n]


def seed_performer_arc(tc: sqlite3.Connection, model_id: int, act: str, scene_label: str = None) -> int:
    """Create a new arc for a performer + act using their archetype heat curve."""
    model = get_model(model_id)
    if not model:
        raise ValueError(f"model_id {model_id} not found")

    archetype  = model.get("emotional_archetype") or "warm-throughout"
    personality = model.get("voice_personality") or "sensual"
    heat_curve = ARCHETYPE_HEAT_CURVE.get(archetype, ARCHETYPE_HEAT_CURVE["warm-throughout"])
    label      = scene_label or f"{model['arc_key'] or 'arc'}_{act}_001"

    tc.execute("""
        INSERT INTO performer_arc
        (model_id, model_name, scene_label, act_category, heat_curve,
         archetype, voice_personality)
        VALUES (?,?,?,?,?,?,?)
    """, (model_id, model["model_name"], label, act,
          json.dumps(heat_curve), archetype, personality))
    tc.commit()
    arc_id = tc.execute("SELECT last_insert_rowid()").fetchone()[0]

    # Pre-populate beats from heat curve with standard phases
    phases = ["warmup", "warmup", "mid_act", "mid_act", "climax", "aftermath"]
    for i, heat in enumerate(heat_curve):
        phase = phases[min(i, len(phases)-1)]
        tc.execute("""
            INSERT INTO arc_beat (arc_id, beat_index, phase, heat_level)
            VALUES (?,?,?,?)
        """, (arc_id, i, phase, heat))
    tc.commit()
    return arc_id


def print_profile(model_id: int, tc: sqlite3.Connection):
    model = get_model(model_id)
    if not model:
        print(f"Model {model_id} not found")
        return

    archetype = model.get("emotional_archetype") or "unknown"
    personality = model.get("voice_personality") or "unknown"
    heat_curve = ARCHETYPE_HEAT_CURVE.get(archetype, [])

    print(f"\n{'='*65}")
    print(f"  {model['model_name']}  —  \"{model.get('nickname','?')}\"  (model_id={model_id})")
    if model.get('persona_summary'):
        print(f"  {model['persona_summary'][:80]}")
    print(f"  Ethnicity:  {model.get('ethnicity','?')}  |  Boobs: {model.get('boobs','?')}")
    print(f"  Archetype:  {archetype}")
    print(f"  Personality:{personality}")
    print(f"  Heat curve: {' → '.join(heat_curve)}")
    print(f"  Arc key:    {model.get('arc_key','?')}")

    # Linked frames
    frames_row = tc.execute("""
        SELECT COUNT(*), GROUP_CONCAT(DISTINCT rf.act_category)
        FROM frame_model fm JOIN ref_frame rf ON fm.frame_id=rf.frame_id
        WHERE fm.model_id=?
    """, (model_id,)).fetchone()
    print(f"  Frames:     {frames_row[0]}  ({frames_row[1]})")

    # Sample personality-matched lines
    print(f"\n  Sample lines [{personality} / climax]:")
    lines = get_character_lines(tc, model_id, None, "climax", n=3)
    for l in lines:
        print(f"    [{l['pov']:12s} | {l['heat_level']:10s}]  {l['line'][:70]}")
    print(f"{'='*65}")


# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile",      type=int, metavar="MODEL_ID")
    parser.add_argument("--all-profiles", action="store_true")
    parser.add_argument("--lines",        nargs=3, metavar=("MODEL_ID","ACT","PHASE"))
    parser.add_argument("--seed",         type=int, metavar="MODEL_ID")
    parser.add_argument("--act",          metavar="ACT", default="facial_cumshot")
    parser.add_argument("--arc-report",   type=int, metavar="MODEL_ID")
    args = parser.parse_args()

    tc = connect_taxonomy()

    if args.all_profiles:
        print(f"\n{'Model':25s} {'Archetype':22s} {'Personality':14s} {'Frames':>6} {'Acts'}")
        print("-"*85)
        for p in get_linked_performers(tc):
            print(f"  {p['model_name']:23s} {(p.get('emotional_archetype') or '?'):22s} "
                  f"{(p.get('voice_personality') or '?'):14s} {p['frames']:6d}  {p.get('acts','')}")

    if args.profile:
        print_profile(args.profile, tc)

    if args.lines:
        model_id, act, phase = int(args.lines[0]), args.lines[1], args.lines[2]
        model = get_model(model_id)
        name = model["model_name"] if model else f"model {model_id}"
        personality = (model.get("voice_personality") or "?") if model else "?"
        print(f"\nLines for {name} ({personality}) | {act} / {phase}:")
        for l in get_character_lines(tc, model_id, act, phase):
            print(f"  [{l['pov']:12s} | {l['heat_level']:10s}]  {l['line']}")

    if args.seed:
        arc_id = seed_performer_arc(tc, args.seed, args.act)
        print(f"Seeded arc_id={arc_id} for model_id={args.seed} / act={args.act}")

    if args.arc_report:
        model = get_model(args.arc_report)
        mc = connect_models()
        session_row = mc.execute(
            "SELECT session_cadence, session_location, session_notes FROM models WHERE model_id=?",
            (args.arc_report,)
        ).fetchone()
        mc.close()

        arcs = tc.execute(
            "SELECT * FROM performer_arc WHERE model_id=? ORDER BY created_at DESC",
            (args.arc_report,)
        ).fetchall()

        if not arcs:
            print(f"\n  No arcs seeded yet for model_id={args.arc_report}.")
            print(f"  Run: python character_arc.py --seed {args.arc_report} --act <act>")
        else:
            name   = model["model_name"] if model else f"model {args.arc_report}"
            nick   = model.get("nickname","") if model else ""
            arch   = model.get("emotional_archetype","?") if model else "?"
            pers   = model.get("voice_personality","?") if model else "?"
            arc_key = (model.get("arc_key","") or "").replace("arc_","",1)

            print(f"\n{'═'*72}")
            print(f"  ARC REPORT — {name}  \"{nick}\"")
            print(f"  Archetype: {arch}  |  Personality: {pers}")
            if session_row and session_row[0]:
                print(f"  Schedule:  {session_row[0]}  @  {session_row[1] or '?'}")
            if session_row and session_row[2]:
                print(f"  Rules:     {session_row[2]}")
            print(f"{'═'*72}")

            for arc in arcs:
                act_cat = arc["act_category"]
                print(f"\n  ┌─ Scene: {arc['scene_label']}  [{act_cat}]")

                beats = tc.execute(
                    "SELECT beat_index, phase, heat_level, line_used, emotion_note "
                    "FROM arc_beat WHERE arc_id=? ORDER BY beat_index",
                    (arc["arc_id"],)
                ).fetchall()

                for b in beats:
                    phase      = b["phase"]
                    heat       = b["heat_level"]
                    line_used  = b["line_used"]
                    note       = b["emotion_note"] or ""

                    # Fetch emotion arc audio guidance for this phase+heat
                    ea = tc.execute(
                        "SELECT audio_tone, narrative_notes, bpm_range FROM emotion_arc "
                        "WHERE (act_type=? OR act_type IS NULL) AND phase=? AND heat_level=? "
                        "ORDER BY act_type DESC LIMIT 1",
                        (act_cat, phase, heat)
                    ).fetchone()

                    # Suggest a persona line if none logged
                    suggested = ""
                    if not line_used and arc_key:
                        row = tc.execute(
                            "SELECT line FROM dirty_talk WHERE phase=? AND tags LIKE ? "
                            "ORDER BY RANDOM() LIMIT 1",
                            (phase, f'%"{arc_key}"%')
                        ).fetchone()
                        if row:
                            suggested = f"  → \"{row['line'][:65]}\""

                    bpm   = ea["bpm_range"] if ea else "?"
                    tone  = ea["audio_tone"] if ea else "?"
                    print(f"  │  Beat {b['beat_index']:2d}  [{phase:8s} | {heat:14s}]  BPM {bpm:9s}  {tone}")
                    if line_used:
                        print(f"  │         LOG: \"{line_used[:65]}\"")
                    elif suggested:
                        print(f"  │         SUG:{suggested}")
                    if note:
                        print(f"  │         NOTE: {note}")

                print(f"  └{'─'*68}")
            print()

    tc.close()


if __name__ == "__main__":
    main()
