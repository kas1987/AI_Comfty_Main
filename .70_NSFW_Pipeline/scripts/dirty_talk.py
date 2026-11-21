"""
Dirty talk / act script library + emotion arc mapping.
Storage: scene_taxonomy.db (dirty_talk + emotion_arc tables)

Usage:
  python dirty_talk.py --seed              # populate/update library + emotion arcs
  python dirty_talk.py --list              # show all lines
  python dirty_talk.py --list --act cowgirl --phase climax --heat peak
  python dirty_talk.py --prompt cowgirl climax  # ComfyUI-ready phrase string
  python dirty_talk.py --arc               # print emotion arc table

Python API:
  from dirty_talk import get_lines, random_line, prompt_phrases, get_arc
"""
import argparse, sqlite3, json, random
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB


DB_PATH = SCENE_TAXONOMY_DB

SCHEMA_BASE = """
CREATE TABLE IF NOT EXISTS dirty_talk (
    line_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    act_type     TEXT,
    phase        TEXT NOT NULL,
    intensity    INTEGER NOT NULL,
    pov          TEXT NOT NULL,
    tags         TEXT DEFAULT '[]',
    line         TEXT NOT NULL,
    added_at     TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_dt_act   ON dirty_talk(act_type);
CREATE INDEX IF NOT EXISTS idx_dt_phase ON dirty_talk(phase);
CREATE INDEX IF NOT EXISTS idx_dt_int   ON dirty_talk(intensity);

CREATE TABLE IF NOT EXISTS emotion_arc (
    arc_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    act_type         TEXT,
    phase            TEXT NOT NULL,
    heat_level       TEXT NOT NULL,
    audio_tone       TEXT,
    narrative_notes  TEXT,
    bpm_range        TEXT,
    UNIQUE(act_type, phase, heat_level)
);
"""

MIGRATION = """
ALTER TABLE dirty_talk ADD COLUMN heat_level  TEXT DEFAULT 'warm';
ALTER TABLE dirty_talk ADD COLUMN emotion_arc TEXT DEFAULT NULL;
"""

# ─────────────────────────────────────────────────────────────────────────────
# HEAT / EMOTION MAPPING
# ─────────────────────────────────────────────────────────────────────────────

def _heat(phase: str, intensity: int) -> str:
    if phase == "aftermath":
        return "aftermath_glow"
    if intensity <= 1:
        return "cold"
    if intensity == 2:
        return "warm"
    if intensity == 3:
        return "hot"
    return "peak"


def _emotion(phase: str, pov: str, intensity: int) -> str:
    if phase == "warmup":
        if intensity <= 2:
            return "anticipation"
        return "hunger"
    if phase == "mid_act":
        if pov == "she_speaks" and intensity >= 4:
            return "demand"
        if pov == "she_reacts":
            return "surrender"
        return "surrender" if intensity <= 3 else "demand"
    if phase == "climax":
        if pov == "she_reacts":
            return "shock"
        if pov == "narrator" and intensity >= 4:
            return "ecstasy"
        return "triumph"
    # aftermath
    if pov == "narrator":
        return "satisfaction"
    if intensity <= 3:
        return "tenderness"
    return "triumph"


# ─────────────────────────────────────────────────────────────────────────────
# EMOTION ARC TABLE DATA
# (act_type, phase, heat_level, audio_tone, narrative_notes, bpm_range)
# ─────────────────────────────────────────────────────────────────────────────
EMOTION_ARC_DATA = [
    # ── UNIVERSAL ─────────────────────────────────────────────────────────────
    (None, "warmup",   "cold",          "sparse, curious, breathy",     "slow pan; subject holds camera contact",              "55-70"),
    (None, "warmup",   "warm",          "low anticipation, rising",     "subject engaging, posture open",                      "70-85"),
    (None, "warmup",   "hot",           "building urgency",             "verbal cues start, eye contact intensifies",           "85-100"),
    (None, "mid_act",  "hot",           "rhythmic, driven",             "sync audio beat to action cadence",                   "100-115"),
    (None, "mid_act",  "peak",          "urgent, breathless, vocal",    "vocal peaks ride over music; don't bury them",        "115-130"),
    (None, "climax",   "peak",          "explosive, suspended",         "hold on the peak frame; audio swell then cut",        "130-150"),
    (None, "aftermath","aftermath_glow","soft, satisfied, playful",     "laughter or smile returns; warmth; slow tempo",       "55-75"),

    # ── COWGIRL ───────────────────────────────────────────────────────────────
    ("cowgirl", "warmup",   "warm",     "low hum, settling in",         "she positions herself — camera-forward moment",       "70-80"),
    ("cowgirl", "mid_act",  "hot",      "rhythmic bounce, cyclical",    "audio rhythm matches hip cadence",                    "95-115"),
    ("cowgirl", "mid_act",  "peak",     "driving, relentless",          "no breaks; vocal peaks come fast",                    "115-130"),
    ("cowgirl", "climax",   "peak",     "suspended peak, then release", "freeze-frame energy; the arcing shot if present",     "130-145"),
    ("cowgirl", "aftermath","aftermath_glow","airy, laughing, content", "still on top; look back at camera",                   "60-75"),

    # ── FACIAL CUMSHOT ────────────────────────────────────────────────────────
    ("facial_cumshot", "warmup",  "warm",  "low hum, waiting tension",  "she tilts face upward; camera holds on eyes",         "65-80"),
    ("facial_cumshot", "warmup",  "hot",   "rising anticipation",       "cocks in frame, she watches — held breath moment",    "80-95"),
    ("facial_cumshot", "mid_act", "hot",   "controlled tension",        "audio quiet beneath action — build",                  "90-100"),
    ("facial_cumshot", "climax",  "peak",  "explosive crack, then laugh","the shot — hold 2 frames; her reaction follows",     "140-160"),
    ("facial_cumshot", "aftermath","aftermath_glow","soft triumph, drip","slow music returns; she shows the result",           "55-70"),

    # ── BLOWBANG ──────────────────────────────────────────────────────────────
    ("blowbang", "warmup",  "warm",   "crowd energy, low rumble",      "multiple bodies in frame — scope established",         "75-90"),
    ("blowbang", "mid_act", "hot",    "chaotic rhythm, overlapping",   "audio layers — multiple voices, multiple tempos",      "105-120"),
    ("blowbang", "mid_act", "peak",   "dense, overwhelming, joyful",   "she laughs between — that's the signature moment",    "120-135"),
    ("blowbang", "climax",  "peak",   "multi-peak, staggered",         "each load = its own sub-peak; stack them",            "140-160"),
    ("blowbang", "aftermath","aftermath_glow","triumphant, heavy",     "she's coated — show the result; pause before cut",    "55-70"),

    # ── BUKAKKE COMPETITION (Artemis) ─────────────────────────────────────────
    ("bukakke", "warmup",  "warm",   "low crowd murmur, anticipation",  "the lineup — establish scope; camera pans the room",          "60-75"),
    ("bukakke", "warmup",  "hot",    "competitive tension, clinical",   "Artemis gives instructions — this is a judged event",         "70-85"),
    ("bukakke", "mid_act", "hot",    "procedural, steady, grading",     "each turn = its own micro-beat; her scores are the rhythm",   "80-100"),
    ("bukakke", "mid_act", "peak",   "escalating accumulation, surreal","coverage building — audio understates the visual",            "100-115"),
    ("bukakke", "climax",  "peak",   "collective peak, verdict delivery","her final scoring monologue IS the climax audio",            "120-140"),
    ("bukakke", "aftermath","aftermath_glow","composed, authoritative, amused","she is the only calm entity in the room",             "55-70"),

    # ── ANAL / DAP ────────────────────────────────────────────────────────────
    ("anal", "warmup",   "hot",     "eager, no hesitation",           "she positions herself before being asked — no warmup needed",  "90-105"),
    ("anal", "mid_act",  "hot",     "breathless, driving urgency",    "louder than any other act — she's vocal about every sensation", "105-125"),
    ("anal", "mid_act",  "peak",    "overwhelming, raw, laughing",    "laughter mixed with moaning — signature Alina Lopez state",    "120-140"),
    ("anal", "climax",   "peak",    "explosive, disbelieving triumph","her laughter IS the climax audio — don't bury it",             "140-160"),
    ("anal", "aftermath","aftermath_glow","giddy, processing, alive", "she needs a second — then immediately wants to talk about it", "60-80"),

    # ── DOGGY ─────────────────────────────────────────────────────────────────
    ("doggy", "warmup",  "warm",    "low, animal energy",             "arch of the back — invitation frame",                  "70-85"),
    ("doggy", "mid_act", "hot",     "percussive, skin-slap rhythm",   "clap timing is the audio anchor — sync to it",        "100-120"),
    ("doggy", "mid_act", "peak",    "hard impact cadence",            "the loudest physical audio in any act",               "120-135"),
    ("doggy", "climax",  "peak",    "sharp release, position change", "the pull-out + turn is a beat drop moment",           "130-145"),
    ("doggy", "aftermath","aftermath_glow","low satisfied exhale",    "she looks back — that look is the outro",              "60-75"),
]


# ─────────────────────────────────────────────────────────────────────────────
# LIBRARY — (act_type, phase, intensity, pov, tags, line)
# ─────────────────────────────────────────────────────────────────────────────
LIBRARY = [

    # ── UNIVERSAL ─────────────────────────────────────────────────────────────
    ("universal", "warmup",   1, "she_speaks",  [],  "Look at me"),
    ("universal", "warmup",   1, "she_speaks",  [],  "Hi"),
    ("universal", "warmup",   1, "narrator",    [],  "she settles into frame and looks directly into the camera"),
    ("universal", "warmup",   1, "she_speaks",  [],  "Just watch"),
    ("universal", "warmup",   2, "she_speaks",  [],  "Keep your eyes on me"),
    ("universal", "warmup",   2, "narrator",    [],  "she holds eye contact, never looking away"),
    ("universal", "warmup",   2, "she_speaks",  [],  "Don't look away"),
    ("universal", "warmup",   2, "she_speaks",  [],  "I know you've been waiting for this"),
    ("universal", "warmup",   2, "she_reacts",  [],  "smiling slowly, making sure the camera sees it"),
    ("universal", "warmup",   3, "she_speaks",  [],  "You like what you see?"),
    ("universal", "warmup",   3, "she_speaks",  [],  "Tell me what you want"),
    ("universal", "warmup",   3, "narrator",    [],  "leaning slightly forward, mouth barely open, eyes locked on lens"),
    ("universal", "mid_act",  2, "she_reacts",  [],  "moaning openly, head back, mouth wide"),
    ("universal", "mid_act",  3, "she_speaks",  [],  "Don't you dare stop"),
    ("universal", "mid_act",  3, "she_reacts",  [],  "laughing breathlessly through the pleasure"),
    ("universal", "mid_act",  4, "she_speaks",  [],  "Harder — I said harder"),
    ("universal", "climax",   3, "she_speaks",  [],  "Give it to me"),
    ("universal", "climax",   4, "she_speaks",  [],  "Yes — right now — don't stop"),
    ("universal", "climax",   5, "she_speaks",  [],  "Fucking give it all to me"),
    ("universal", "aftermath",2, "she_speaks",  [],  "I loved every second of that"),
    ("universal", "aftermath",2, "narrator",    [],  "laughing, satisfied, not breaking eye contact"),
    ("universal", "aftermath",1, "she_speaks",  [],  "Wow"),
    ("universal", "aftermath",1, "narrator",    [],  "quiet smile — she lets the moment sit"),

    # ── COWGIRL ───────────────────────────────────────────────────────────────
    ("cowgirl", "warmup",   1, "she_speaks",  ["cowgirl_riding"],  "I've got this"),
    ("cowgirl", "warmup",   1, "narrator",    ["cowgirl_riding"],  "she places her hands on his chest and holds the camera's eye"),
    ("cowgirl", "warmup",   2, "she_speaks",  ["cowgirl_riding"],  "Let me take over"),
    ("cowgirl", "warmup",   2, "narrator",    ["cowgirl_riding"],  "she straddles him and takes full control"),
    ("cowgirl", "warmup",   2, "she_speaks",  ["cowgirl_riding"],  "Just let me do the work"),
    ("cowgirl", "warmup",   3, "she_speaks",  ["cowgirl_riding"],  "I'm going to ride you until I'm done with you"),
    ("cowgirl", "mid_act",  3, "narrator",    ["cowgirl_riding"],  "hips rolling hard, full weight driving down with each stroke"),
    ("cowgirl", "mid_act",  3, "she_speaks",  ["cowgirl_riding"],  "You feel so deep like this"),
    ("cowgirl", "mid_act",  4, "she_speaks",  ["cowgirl_riding"],  "Watch my tits bounce while I ride your cock"),
    ("cowgirl", "mid_act",  4, "narrator",    ["cowgirl_riding"],  "large natural breasts bouncing heavily with every thrust downward"),
    ("cowgirl", "mid_act",  5, "she_speaks",  ["cowgirl_riding"],  "I can feel every inch — don't you dare move"),
    ("cowgirl", "mid_act",  5, "narrator",    ["cowgirl_riding"],  "riding hard and fast, cock fully impaled, thighs slamming down"),
    ("cowgirl", "climax",   3, "she_speaks",  ["cowgirl_riding"],  "Don't pull out — I want to feel it"),
    ("cowgirl", "climax",   4, "she_speaks",  ["cowgirl_riding", "cum_on_face"],       "Cum on my face while I ride you"),
    ("cowgirl", "climax",   5, "narrator",    ["cowgirl_riding", "cum_in_air"],         "still riding as the first rope of cum arcs upward, catching it with an open laughing mouth"),
    ("cowgirl", "aftermath",2, "she_speaks",  ["cowgirl_riding"],  "Did you like that?"),
    ("cowgirl", "aftermath",3, "narrator",    ["cowgirl_riding"],  "still sitting astride him, laughing, breathless"),
    ("cowgirl", "aftermath",1, "she_speaks",  ["cowgirl_riding"],  "That was mine"),

    # ── FACIAL CUMSHOT ────────────────────────────────────────────────────────
    ("facial_cumshot", "warmup",   1, "she_speaks",  ["cock_aimed_face"],  "I'm right here"),
    ("facial_cumshot", "warmup",   1, "narrator",    ["cock_aimed_face"],  "she looks up, eyes open, completely still"),
    ("facial_cumshot", "warmup",   2, "she_speaks",  ["cock_aimed_face"],  "Aim it at my face"),
    ("facial_cumshot", "warmup",   2, "narrator",    ["cock_aimed_face"],  "she tilts her face upward, eyes open, waiting"),
    ("facial_cumshot", "warmup",   2, "she_speaks",  ["cock_aimed_face"],  "I want to watch"),
    ("facial_cumshot", "warmup",   3, "she_speaks",  ["cock_aimed_face"],  "I want to see it come out"),
    ("facial_cumshot", "warmup",   3, "narrator",    ["cock_aimed_face"],  "she tilts her face upward, eyes open, waiting"),
    ("facial_cumshot", "warmup",   4, "she_speaks",  ["cock_aimed_face"],  "Point that cock right at my face and give it all to me"),
    ("facial_cumshot", "mid_act",  3, "narrator",    ["cock_aimed_face"],  "two cocks stroking hard, both aimed directly at her face, inches away"),
    ("facial_cumshot", "mid_act",  4, "she_speaks",  ["cock_aimed_face"],  "Stroke it — I want to watch you get close"),
    ("facial_cumshot", "mid_act",  4, "narrator",    ["cock_aimed_face"],  "she holds eye contact while they stroke, mouth slightly open, smiling"),
    ("facial_cumshot", "climax",   4, "narrator",    ["cum_in_air", "cum_on_face"],          "thick white rope shoots through the air and lands across her cheek"),
    ("facial_cumshot", "climax",   4, "narrator",    ["cum_stream_thick", "cum_on_face"],     "a thick continuous stream catches her forehead and nose"),
    ("facial_cumshot", "climax",   4, "she_reacts",  ["cum_on_face"],                         "flinching slightly as cum hits, then laughing openly"),
    ("facial_cumshot", "climax",   5, "narrator",    ["cum_in_air", "multi_load_simultaneous"],"both men shoot simultaneously — ropes crossing mid-air before landing"),
    ("facial_cumshot", "climax",   5, "narrator",    ["covered_heavy", "cum_on_face"],         "face coated: forehead, cheeks, chin, cum running into her open smiling mouth"),
    ("facial_cumshot", "climax",   4, "she_speaks",  ["cum_on_face"],      "Don't stop — keep going — all of it"),
    ("facial_cumshot", "climax",   5, "she_speaks",  ["cum_on_face"],      "Yes — right on my face — don't waste a drop"),
    ("facial_cumshot", "aftermath",3, "she_speaks",  ["cum_drip", "cum_on_face"],  "I can feel it dripping down my chin"),
    ("facial_cumshot", "aftermath",3, "narrator",    ["cum_drip", "cum_on_face"],  "she lets it drip, laughing, eye contact unbroken"),
    ("facial_cumshot", "aftermath",4, "narrator",    ["cum_pooled", "cum_smeared"],"cum pooled under her chin, smeared across cheek as she wipes it with one finger"),
    ("facial_cumshot", "aftermath",4, "she_speaks",  ["cum_on_tongue"],    "look at this"),
    ("facial_cumshot", "aftermath",5, "narrator",    ["covered_heavy", "cum_drip"],"completely glazed — dripping from her chin onto her chest, still smiling"),
    ("facial_cumshot", "aftermath",1, "she_speaks",  [],                   "Mmm"),
    ("facial_cumshot", "aftermath",2, "narrator",    ["cum_on_face"],      "she makes no move to wipe it — holds the look"),

    # ── BLOWBANG / MULTI-MAN ─────────────────────────────────────────────────
    ("blowbang", "warmup",   1, "she_speaks",  ["blowbang"],  "How many of you are there?"),
    ("blowbang", "warmup",   1, "narrator",    ["blowbang"],  "she looks around slowly at each of them, then back to camera"),
    ("blowbang", "warmup",   2, "narrator",    ["blowbang"],  "three men surrounding her, all stroking toward her mouth"),
    ("blowbang", "warmup",   2, "she_speaks",  ["blowbang"],  "You're all going to have to wait your turn"),
    ("blowbang", "warmup",   3, "she_speaks",  ["blowbang"],  "Who's first?"),
    ("blowbang", "warmup",   3, "narrator",    ["blowbang", "cock_aimed_face"], "she kneels, all cocks in reach, looking up at the camera"),
    ("blowbang", "warmup",   4, "she_speaks",  ["blowbang"],  "Line up — I'll take all of you"),
    ("blowbang", "mid_act",  3, "narrator",    ["blowbang"],  "moving from cock to cock, never pausing, maintaining eye contact throughout"),
    ("blowbang", "mid_act",  4, "narrator",    ["blowbang", "cock_aimed_face"], "two cocks against her cheeks while she strokes a third, all aimed inward"),
    ("blowbang", "mid_act",  4, "she_speaks",  ["blowbang"],  "Don't stop stroking — I want all of you ready"),
    ("blowbang", "mid_act",  5, "narrator",    ["blowbang"],  "laughing between cocks, clearly enjoying having no breaks"),
    ("blowbang", "climax",   4, "narrator",    ["cum_in_air", "multi_load_simultaneous"],   "two loads release simultaneously — arcs crossing in the air above her face"),
    ("blowbang", "climax",   4, "narrator",    ["cum_spray_wide", "cum_on_face"],            "wide spray covers cheek to cheek in a single shot"),
    ("blowbang", "climax",   5, "narrator",    ["multi_load_simultaneous", "covered_heavy"],"three men cum in sequence within seconds, each one catching her face fully"),
    ("blowbang", "climax",   4, "she_speaks",  ["blowbang"],  "All of you — right now — come on"),
    ("blowbang", "climax",   5, "she_reacts",  ["cum_on_face"],"laughing loudly as the third load hits, eyes closed briefly then back open"),
    ("blowbang", "aftermath",3, "narrator",    ["cum_drip", "covered_heavy"],  "face coated from multiple loads, cum dripping from chin to chest"),
    ("blowbang", "aftermath",4, "she_speaks",  ["covered_heavy"],  "I got all of you"),
    ("blowbang", "aftermath",5, "narrator",    ["cum_pooled", "cum_smeared"],  "cum pooled under jaw, running down neck, collecting between her breasts"),
    ("blowbang", "aftermath",2, "she_speaks",  [],  "Was that everyone?"),

    # ── DOGGY ─────────────────────────────────────────────────────────────────
    ("doggy", "warmup",   1, "she_speaks",  ["doggy_style"],  "Come here"),
    ("doggy", "warmup",   1, "narrator",    ["doggy_style"],  "she positions on all fours, looking back over her shoulder into the lens"),
    ("doggy", "warmup",   2, "narrator",    ["doggy_style"],  "she presents from behind, looking back over her shoulder"),
    ("doggy", "warmup",   2, "she_speaks",  ["doggy_style"],  "I want to feel it from behind"),
    ("doggy", "warmup",   3, "she_speaks",  ["doggy_style"],  "Take it from behind"),
    ("doggy", "warmup",   3, "narrator",    ["doggy_style"],  "arching her back, pushing back toward him, waiting"),
    ("doggy", "mid_act",  3, "narrator",    ["doggy_style"],  "hips slamming back to meet each thrust, ass clapping loudly"),
    ("doggy", "mid_act",  3, "she_speaks",  ["doggy_style"],  "Deeper — all the way"),
    ("doggy", "mid_act",  4, "narrator",    ["doggy_style"],  "looking back over shoulder, mouth open, holding eye contact with camera"),
    ("doggy", "mid_act",  4, "she_speaks",  ["doggy_style"],  "Don't stop — don't you dare slow down"),
    ("doggy", "mid_act",  5, "narrator",    ["doggy_style"],  "full weight behind each thrust, breasts swinging with momentum, skin slapping"),
    ("doggy", "climax",   3, "she_speaks",  ["doggy_style"],  "Cum inside — I want to feel it"),
    ("doggy", "climax",   4, "narrator",    ["doggy_style", "cum_on_face"],  "he pulls back — she spins quickly and opens her mouth"),
    ("doggy", "climax",   5, "narrator",    ["doggy_style", "cum_in_air"],   "he pulls out — cum shoots the length of her spine in a single thick arc"),
    ("doggy", "aftermath",2, "narrator",    ["doggy_style"],  "she looks back, satisfied expression, still holding position"),
    ("doggy", "aftermath",3, "she_speaks",  ["doggy_style"],  "That's what I needed"),
    ("doggy", "aftermath",1, "narrator",    ["doggy_style"],  "she drops forward slowly, exhales, then turns to look at the camera"),

    # ── CAS SUMMER SIGNATURE — "The Sloppy Sucker" ───────────────────────────
    # arc_key=arc_cas_summer | submissive | blowbang specialist
    ("blowbang", "warmup",   2, "she_speaks",  ["cas_summer", "sloppy_oral"],         "You know how I like it"),
    ("blowbang", "warmup",   2, "narrator",    ["cas_summer", "sloppy_oral"],         "looking up with her signature grin before opening wide"),
    ("blowbang", "warmup",   3, "she_speaks",  ["cas_summer", "cock_aimed_face"],     "Give me that cock — right on my face first"),
    ("blowbang", "warmup",   3, "she_speaks",  ["cas_summer", "sloppy_oral"],         "Get it nice and wet for me"),
    ("blowbang", "mid_act",  3, "narrator",    ["cas_summer", "cock_slap_face"],      "slapping the cock against her cheek, strings of spit stretching between lips and shaft"),
    ("blowbang", "mid_act",  3, "she_speaks",  ["cas_summer", "cock_slap_face"],      "Slap it on my face — I want to feel it"),
    ("blowbang", "mid_act",  4, "narrator",    ["cas_summer", "sloppy_oral"],         "saliva running down her chin, she laughs and licks it back up without breaking eye contact"),
    ("blowbang", "mid_act",  4, "narrator",    ["cas_summer", "sloppy_oral"],         "stroking it against her tongue, spit coating every surface, grinning through the whole thing"),
    ("blowbang", "mid_act",  4, "she_speaks",  ["cas_summer", "sloppy_oral"],         "I want it messy — give me all of it"),
    ("blowbang", "mid_act",  5, "narrator",    ["cas_summer", "sloppy_oral"],         "drool hanging from chin to cock in thick strings, her grin never wavering"),
    ("blowbang", "mid_act",  4, "she_speaks",  ["cas_summer", "cock_slap_face"],      "Keep slapping it — I love that"),
    ("blowbang", "mid_act",  5, "narrator",    ["cas_summer", "cock_slap_face"],      "cock slapping wetly against her cheek, spit flying, she tilts her face to catch it all"),
    ("blowbang", "climax",   4, "she_speaks",  ["cas_summer", "cum_on_tongue"],       "Down my throat — all of it — I want to swallow every drop"),
    ("blowbang", "climax",   4, "narrator",    ["cas_summer", "cum_on_tongue"],       "mouth wide open, tongue extended, waiting for the load with visible anticipation"),
    ("blowbang", "climax",   5, "she_speaks",  ["cas_summer", "cum_on_tongue"],       "Give it to me — I want to taste every drop of it"),
    ("blowbang", "climax",   5, "she_reacts",  ["cas_summer", "cum_on_tongue"],       "swallowing visibly, licking lips, immediately looking for more"),
    ("blowbang", "climax",   5, "narrator",    ["cas_summer", "cum_in_mouth"],        "cum landing on tongue and the back of her throat, she swallows without closing her mouth"),
    ("blowbang", "aftermath",3, "she_speaks",  ["cas_summer"],                        "I got every drop"),
    ("blowbang", "aftermath",4, "narrator",    ["cas_summer", "sloppy_oral"],         "wiping spit and cum from her chin with one finger, licking it clean, holding eye contact"),
    ("blowbang", "aftermath",2, "she_speaks",  ["cas_summer"],                        "That's how you do it"),
    ("blowbang", "aftermath",3, "narrator",    ["cas_summer", "sloppy_oral"],         "face glazed with spit and cum, grinning wide — completely satisfied with the mess she made"),

    # ── ALINA LOPEZ SIGNATURE — "The Sorority Slut" | anal / DAP ────────────
    # arc_key=arc_alina_lopez | bratty | passionate-from-start | anal specialist
    ("anal", "warmup",   3, "she_speaks",  ["alina_lopez", "anal"],            "You're putting it in my ass — that's non-negotiable"),
    ("anal", "warmup",   3, "narrator",    ["alina_lopez", "anal"],            "she reaches back and positions herself with zero hesitation, grinning at the camera"),
    ("anal", "warmup",   3, "she_speaks",  ["alina_lopez", "anal"],            "I've been thinking about this all day"),
    ("anal", "warmup",   4, "she_speaks",  ["alina_lopez", "anal"],            "Come on — I don't need the warmup, just put it in"),
    ("anal", "warmup",   4, "narrator",    ["alina_lopez", "anal"],            "no patience for teasing — she's already positioning, already excited, already gripping the sheets"),
    ("anal", "mid_act",  3, "she_speaks",  ["alina_lopez", "anal"],            "Oh my god — yes — harder"),
    ("anal", "mid_act",  4, "she_speaks",  ["alina_lopez", "anal"],            "Deeper — I can take it — don't go easy on me"),
    ("anal", "mid_act",  4, "narrator",    ["alina_lopez", "anal"],            "pushing back hard to meet every thrust, laughing between moans — completely in her element"),
    ("anal", "mid_act",  5, "she_speaks",  ["alina_lopez", "anal"],            "Fuck — yes — that's exactly it"),
    ("anal", "mid_act",  5, "narrator",    ["alina_lopez", "anal"],            "her whole body rocking forward with each impact, face pressed into the mattress — not slowing down"),
    # DAP lines
    ("anal", "warmup",   4, "she_speaks",  ["alina_lopez", "dap"],             "Wait — two of you? Both in my ass?"),
    ("anal", "warmup",   5, "narrator",    ["alina_lopez", "dap"],             "she looks between them with wide eyes and that sorority-girl grin — already decided"),
    ("anal", "warmup",   5, "she_speaks",  ["alina_lopez", "dap"],             "Okay but I want to try — both of you — at the same time"),
    ("anal", "mid_act",  4, "she_reacts",  ["alina_lopez", "dap"],             "eyes wide, laughing breathlessly — 'I can actually feel both of you'"),
    ("anal", "mid_act",  5, "narrator",    ["alina_lopez", "dap"],             "two cocks simultaneously in her ass — she grips the headboard and pushes back anyway"),
    ("anal", "mid_act",  5, "she_speaks",  ["alina_lopez", "dap"],             "Don't stop — I want to feel what this is like all the way"),
    ("anal", "mid_act",  4, "she_speaks",  ["alina_lopez", "dap"],             "This is insane — keep going"),
    ("anal", "climax",   4, "she_speaks",  ["alina_lopez", "anal"],            "Cum inside — I want to feel it in my ass"),
    ("anal", "climax",   5, "she_speaks",  ["alina_lopez", "dap"],             "Both of you — cum in my ass — I want it from both sides"),
    ("anal", "climax",   5, "narrator",    ["alina_lopez", "dap"],             "both men cumming simultaneously — she holds position, laughing through the overwhelm"),
    ("anal", "climax",   4, "she_reacts",  ["alina_lopez", "anal"],            "laughing loudly, voice cracking — 'oh my god oh my god'"),
    ("anal", "aftermath",3, "she_speaks",  ["alina_lopez", "anal"],            "I need to call my sorority sisters about this"),
    ("anal", "aftermath",4, "narrator",    ["alina_lopez", "anal"],            "she collapses forward laughing, immediately rolling to look at the camera — thrilled"),
    ("anal", "aftermath",3, "she_speaks",  ["alina_lopez", "dap"],             "I cannot believe I just did that — that was incredible"),
    ("anal", "aftermath",4, "narrator",    ["alina_lopez", "dap"],             "still grinning, shaking slightly — processing what just happened and clearly wanting to do it again"),

    # ── ARTEMIS CARMONA SIGNATURE — "The Judge" | cumshot competition host ───
    # arc_key=arc_artemis_carmona | dominant | sensual-steady | 20+ man group
    # Unique mechanic: she holds all loads in mouth, grades each shot, awards winners
    ("bukakke", "warmup",   2, "she_speaks",  ["artemis_carmona", "cum_judge"],       "Line up — single file — I'll tell you when it's your turn"),
    ("bukakke", "warmup",   2, "narrator",    ["artemis_carmona", "cum_judge"],       "she sits center frame, completely composed — the one who decided how this would go"),
    ("bukakke", "warmup",   3, "she_speaks",  ["artemis_carmona", "cum_judge"],       "I'm grading all of you. Volume, trajectory, landing zone. Best shot wins."),
    ("bukakke", "warmup",   3, "she_speaks",  ["artemis_carmona", "cum_judge"],       "Do not rush — you'll ruin your shot if you rush"),
    ("bukakke", "warmup",   3, "narrator",    ["artemis_carmona", "cum_judge"],       "twenty men in line, she's already assessed each one — she already knows who's going to win"),
    ("bukakke", "warmup",   4, "she_speaks",  ["artemis_carmona", "cum_judge"],       "I have held more than you can produce. Trust me."),
    ("bukakke", "warmup",   4, "narrator",    ["artemis_carmona", "large_group"],     "mouth open, chin tilted up, waiting — no apprehension, no performance — this is just her event"),
    # mid_act = individual competitors taking their turns, her grading
    ("bukakke", "mid_act",  2, "she_speaks",  ["artemis_carmona", "cum_judge"],       "Next"),
    ("bukakke", "mid_act",  3, "narrator",    ["artemis_carmona", "cum_judge"],       "she holds perfectly still as another man takes his turn — expression unchanged, professional"),
    ("bukakke", "mid_act",  3, "she_speaks",  ["artemis_carmona", "cum_judge"],       "Decent arc. Six out of ten. Next."),
    ("bukakke", "mid_act",  3, "she_speaks",  ["artemis_carmona", "cum_judge"],       "I felt that one — better than the last. Step aside."),
    ("bukakke", "mid_act",  3, "narrator",    ["artemis_carmona", "cum_judge", "cum_on_face"],  "mouth accumulating load after load, utterly unbothered, eye contact with the next man already"),
    ("bukakke", "mid_act",  4, "she_speaks",  ["artemis_carmona", "cum_judge"],       "You're nervous — I can tell — just let it go naturally"),
    ("bukakke", "mid_act",  4, "narrator",    ["artemis_carmona", "cum_judge"],       "between contestants she tilts her head, assessing coverage, then looks back up — 'next'"),
    ("bukakke", "mid_act",  4, "she_speaks",  ["artemis_carmona", "cum_judge"],       "That's a nine. Strong arc, good landing. That's what you're all competing against."),
    ("bukakke", "mid_act",  5, "narrator",    ["artemis_carmona", "large_group", "covered_heavy"], "face building with load after load — she has not broken composure through fifteen men"),
    ("bukakke", "mid_act",  4, "she_speaks",  ["artemis_carmona", "cum_judge"],       "Three out of ten — I've seen better from amateurs. Next."),
    ("bukakke", "mid_act",  5, "she_speaks",  ["artemis_carmona", "large_group"],     "Keep going — I said twenty — we are not stopping at fifteen"),
    # climax = final round / mass shot / the full competition result
    ("bukakke", "climax",   4, "she_speaks",  ["artemis_carmona", "cum_judge", "large_group"],  "Everyone still in line — final round — you have one more chance to change your score"),
    ("bukakke", "climax",   5, "narrator",    ["artemis_carmona", "covered_heavy", "cum_on_face"], "face completely coated from twenty-plus men — she hasn't broken composure once"),
    ("bukakke", "climax",   5, "she_speaks",  ["artemis_carmona", "cum_judge"],       "I've had worse. I've had better. On average? Seven out of ten, gentlemen."),
    ("bukakke", "climax",   4, "she_reacts",  ["artemis_carmona", "covered_heavy"],   "surveying the result the way someone surveys a finished painting — methodical, pleased"),
    ("bukakke", "climax",   5, "narrator",    ["artemis_carmona", "cum_judge", "cum_in_mouth"], "she holds every load collected in her mouth — twenty-plus men worth — and does not swallow yet"),
    ("bukakke", "climax",   5, "she_speaks",  ["artemis_carmona", "cum_judge"],       "The winner knows who he is. The rest of you have homework."),
    # aftermath = final verdict, results, dismissal
    ("bukakke", "aftermath",3, "she_speaks",  ["artemis_carmona", "cum_judge"],       "Final scores will be posted."),
    ("bukakke", "aftermath",4, "narrator",    ["artemis_carmona", "covered_heavy"],   "she lets the cum sit — cataloguing it, unhurried — already planning next time"),
    ("bukakke", "aftermath",3, "she_speaks",  ["artemis_carmona", "cum_judge"],       "I'll be back next weekend. I expect improvement."),
    ("bukakke", "aftermath",4, "she_speaks",  ["artemis_carmona", "large_group"],     "Same rules apply. Twenty minimum. Anyone who finishes early disqualifies themselves."),
    ("bukakke", "aftermath",5, "narrator",    ["artemis_carmona", "cum_judge"],       "she stands, wipes nothing, nods once at the room — competition adjourned"),
    ("bukakke", "aftermath",2, "she_speaks",  ["artemis_carmona"],                    "Same time next week"),
    # — Cum Walk — post-competition public exhibition, still coated, big smile
    ("bukakke", "aftermath",3, "narrator",    ["artemis_carmona", "cum_walk", "public"],  "she walks out into the corridor still covered — not rushing, not hiding — eye contact with everyone she passes"),
    ("bukakke", "aftermath",3, "she_speaks",  ["artemis_carmona", "cum_walk"],            "Don't stare — actually, go ahead. Stare."),
    ("bukakke", "aftermath",3, "narrator",    ["artemis_carmona", "cum_walk", "public"],  "front door, sidewalk, full sunlight — completely coated, nodding at a neighbor who stops mid-sentence"),
    ("bukakke", "aftermath",4, "narrator",    ["artemis_carmona", "cum_walk", "public"],  "she makes eye contact with every person she passes and holds it — the smile never breaks"),
    ("bukakke", "aftermath",3, "she_speaks",  ["artemis_carmona", "cum_walk"],            "Yes, you can take a picture"),
    ("bukakke", "aftermath",4, "she_speaks",  ["artemis_carmona", "cum_walk"],            "This is what winning looks like"),
    ("bukakke", "aftermath",3, "she_reacts",  ["artemis_carmona", "cum_walk", "public"],  "catching a stranger's expression and laughing quietly to herself — she expected exactly that"),
    ("bukakke", "aftermath",4, "narrator",    ["artemis_carmona", "cum_walk", "public"],  "waving at a passing car with the same smile she'd wave from any front porch — covered head to chin"),
    ("bukakke", "aftermath",3, "she_speaks",  ["artemis_carmona", "cum_walk"],            "I like that you're watching"),
    ("bukakke", "aftermath",5, "narrator",    ["artemis_carmona", "cum_walk", "covered_heavy"],  "twenty-plus loads on her face, walking through public — she treats this as a victory lap, because that's exactly what it is"),

    # ── ASHLEY ADAMS SIGNATURE — dominant, public-facing blowbang coach ──────
    # arc_key=arc_ashley_adams | dominant | coaches men in public settings
    ("blowbang", "warmup",   2, "she_speaks",  ["ashley_adams", "public"],            "You — yes you — come here"),
    ("blowbang", "warmup",   2, "narrator",    ["ashley_adams", "public"],            "she makes eye contact with a stranger, nods once — an unmistakable invitation"),
    ("blowbang", "warmup",   3, "she_speaks",  ["ashley_adams", "cock_aimed_face"],   "If you want to cum on my face, get in line"),
    ("blowbang", "warmup",   3, "narrator",    ["ashley_adams", "public"],            "hand on his belt, pulling him closer, completely unbothered by the audience"),
    ("blowbang", "warmup",   4, "she_speaks",  ["ashley_adams", "public"],            "You — get your cock out — and you — you're next"),
    ("blowbang", "mid_act",  3, "she_speaks",  ["ashley_adams", "cock_aimed_face"],   "Aim it right here — at my face — don't miss"),
    ("blowbang", "mid_act",  3, "narrator",    ["ashley_adams", "public"],            "she directs each one with total authority, positioning them where she wants them"),
    ("blowbang", "mid_act",  4, "she_speaks",  ["ashley_adams"],                      "I said harder — you can do better than that"),
    ("blowbang", "mid_act",  4, "narrator",    ["ashley_adams", "public"],            "more men drifting in from the edges — she doesn't break stride, just nods them over"),
    ("blowbang", "mid_act",  5, "she_speaks",  ["ashley_adams", "cock_aimed_face"],   "Everyone aiming at my face — I want to feel all of you"),
    ("blowbang", "mid_act",  5, "narrator",    ["ashley_adams", "public"],            "she orchestrates each man by hand and direction — this is her production"),
    ("blowbang", "climax",   4, "she_speaks",  ["ashley_adams", "cum_on_face"],       "Now — all of you — right on my face — don't hold back"),
    ("blowbang", "climax",   5, "she_speaks",  ["ashley_adams", "multi_load_simultaneous"], "Everyone at once — I want you all to cum on me at the same time"),
    ("blowbang", "climax",   5, "narrator",    ["ashley_adams", "cum_on_face"],       "she tips her face up and holds perfectly still — giving them the target"),
    ("blowbang", "climax",   4, "narrator",    ["ashley_adams", "public"],            "strangers and familiar faces alike, all aimed at her — she called this into being"),
    ("blowbang", "aftermath",3, "she_speaks",  ["ashley_adams"],                      "That's what I came for"),
    ("blowbang", "aftermath",4, "narrator",    ["ashley_adams", "cum_on_face"],       "face coated, completely unashamed — she holds the look directly at the camera"),
    ("blowbang", "aftermath",3, "she_speaks",  ["ashley_adams", "public"],            "Next time you see me in public, you know what I want"),
    ("blowbang", "aftermath",5, "narrator",    ["ashley_adams", "public"],            "she stands, wipes nothing away, and walks back out — entirely satisfied"),

    # ── CUM GEOMETRY — visual narrator lines ─────────────────────────────────
    (None, "climax",   4, "narrator", ["cum_in_air"],                  "cum visibly in mid-air, thick stream catching the light before landing"),
    (None, "climax",   4, "narrator", ["cum_in_air", "cum_on_face"],   "rope of cum arcing across the frame, landing directly on her upturned face"),
    (None, "climax",   5, "narrator", ["cum_stream_thick"],            "a thick continuous stream, not a spray — a single heavy rope"),
    (None, "climax",   4, "narrator", ["cum_spray_wide"],              "wide fan spray, distributed across cheek to jaw in one shot"),
    (None, "climax",   4, "narrator", ["cum_landing"],                 "visible impact moment — cum hitting skin, splashing slightly on contact"),
    (None, "climax",   5, "narrator", ["multi_load_simultaneous"],     "multiple streams arriving from different angles simultaneously"),
    (None, "aftermath",3, "narrator", ["cum_drip"],                    "cum running in a slow line down from cheekbone to jaw"),
    (None, "aftermath",3, "narrator", ["cum_on_chin"],                 "single drip hanging from chin, not yet falling"),
    (None, "aftermath",4, "narrator", ["cum_on_tongue", "cum_in_mouth"],"tongue extended, cum pooled visibly on it, looking straight at camera"),
    (None, "aftermath",4, "narrator", ["cum_smeared"],                 "cum spread across cheek by her own finger, making eye contact while doing it"),
    (None, "aftermath",5, "narrator", ["covered_heavy"],               "completely glazed — every surface from forehead to chin coated"),
    (None, "aftermath",3, "narrator", ["cum_on_breasts"],              "cum dripping from chin collecting between her breasts"),
]


# ─────────────────────────────────────────────────────────────────────────────

def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_BASE)
    # add columns + indexes only after table exists
    cols = {r[1] for r in conn.execute("PRAGMA table_info(dirty_talk)").fetchall()}
    if "heat_level" not in cols:
        conn.execute("ALTER TABLE dirty_talk ADD COLUMN heat_level TEXT DEFAULT 'warm'")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_dt_heat ON dirty_talk(heat_level)")
    if "emotion_arc" not in cols:
        conn.execute("ALTER TABLE dirty_talk ADD COLUMN emotion_arc TEXT DEFAULT NULL")
    conn.commit()
    return conn


def seed(conn: sqlite3.Connection):
    cur = conn.cursor()
    inserted = updated = 0
    for act, phase, intensity, pov, tags, line in LIBRARY:
        heat = _heat(phase, intensity)
        emotion = _emotion(phase, pov, intensity)
        existing = cur.execute(
            "SELECT line_id FROM dirty_talk WHERE line = ?", (line,)
        ).fetchone()
        if existing:
            cur.execute(
                "UPDATE dirty_talk SET heat_level=?, emotion_arc=? WHERE line_id=?",
                (heat, emotion, existing[0])
            )
            updated += 1
        else:
            cur.execute(
                "INSERT INTO dirty_talk (act_type, phase, intensity, pov, tags, heat_level, emotion_arc, line) VALUES (?,?,?,?,?,?,?,?)",
                (act, phase, intensity, pov, json.dumps(tags), heat, emotion, line)
            )
            inserted += 1
    conn.commit()

    # seed emotion_arc table
    arc_inserted = 0
    for row in EMOTION_ARC_DATA:
        act, phase, heat, audio, notes, bpm = row
        cur.execute(
            "INSERT OR IGNORE INTO emotion_arc (act_type, phase, heat_level, audio_tone, narrative_notes, bpm_range) VALUES (?,?,?,?,?,?)",
            (act, phase, heat, audio, notes, bpm)
        )
        if cur.lastrowid:
            arc_inserted += 1
    conn.commit()
    print(f"dirty_talk: {inserted} new, {updated} backfilled  |  emotion_arc: {arc_inserted} new arcs")


def get_lines(
    conn: sqlite3.Connection,
    act: str = None,
    phase: str = None,
    intensity_min: int = 1,
    intensity_max: int = 5,
    pov: str = None,
    tag: str = None,
    heat: str = None,
    emotion: str = None,
    limit: int = 100,
) -> list[dict]:
    where = ["intensity BETWEEN ? AND ?"]
    params: list = [intensity_min, intensity_max]
    if act:
        where.append("(act_type = ? OR act_type IS NULL)")
        params.append(act)
    if phase:
        where.append("phase = ?")
        params.append(phase)
    if pov:
        where.append("pov = ?")
        params.append(pov)
    if tag:
        where.append("tags LIKE ?")
        params.append(f'%"{tag}"%')
    if heat:
        where.append("heat_level = ?")
        params.append(heat)
    if emotion:
        where.append("emotion_arc = ?")
        params.append(emotion)
    sql = (f"SELECT * FROM dirty_talk WHERE {' AND '.join(where)} "
           f"ORDER BY act_type, phase, intensity LIMIT ?")
    params.append(limit)
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def random_line(
    conn: sqlite3.Connection,
    act: str = None,
    phase: str = None,
    intensity_min: int = 3,
    intensity_max: int = 5,
) -> str | None:
    rows = get_lines(conn, act=act, phase=phase,
                     intensity_min=intensity_min, intensity_max=intensity_max)
    return random.choice(rows)["line"] if rows else None


def prompt_phrases(
    conn: sqlite3.Connection,
    act: str,
    phase: str,
    intensity_min: int = 3,
    intensity_max: int = 5,
    n: int = 3,
) -> str:
    """Return comma-separated narrator phrases suitable for ComfyUI prompt injection."""
    rows = get_lines(conn, act=act, phase=phase, pov="narrator",
                     intensity_min=intensity_min, intensity_max=intensity_max)
    if not rows:
        return ""
    chosen = random.sample(rows, min(n, len(rows)))
    return ", ".join(r["line"] for r in chosen)


def get_arc(
    conn: sqlite3.Connection,
    act: str = None,
    phase: str = None,
    heat: str = None,
) -> list[dict]:
    where, params = [], []
    if act:
        where.append("(act_type = ? OR act_type IS NULL)")
        params.append(act)
    if phase:
        where.append("phase = ?")
        params.append(phase)
    if heat:
        where.append("heat_level = ?")
        params.append(heat)
    base = "SELECT * FROM emotion_arc"
    if where:
        base += " WHERE " + " AND ".join(where)
    base += " ORDER BY act_type, phase, heat_level"
    return [dict(r) for r in conn.execute(base, params).fetchall()]


# ─────────────────────────────────────────────────────────────────────────────

def _print_lines(rows: list[dict]):
    if not rows:
        print("  (no results)")
        return
    print(f"\n{'ID':>4}  {'Act':16s} {'Phase':10s} {'Heat':14s} {'Arc':14s} {'POV':12s}  Line")
    print("-" * 115)
    for r in rows:
        act = r["act_type"] or "—"
        tags = json.loads(r["tags"]) if r["tags"] else []
        tag_str = f"  [{', '.join(tags[:2])}]" if tags else ""
        heat = r.get("heat_level") or "?"
        emotion = r.get("emotion_arc") or "?"
        print(f"  {r['line_id']:3d}  {act:16s} {r['phase']:10s} {heat:14s} {emotion:14s} {r['pov']:12s}  {r['line'][:60]}{tag_str}")


def _print_arcs(rows: list[dict]):
    if not rows:
        print("  (no arc data)")
        return
    print(f"\n{'Act':16s} {'Phase':10s} {'Heat':16s} {'BPM':8s} {'Audio Tone':30s}  Notes")
    print("-" * 120)
    for r in rows:
        act = r["act_type"] or "universal"
        print(f"  {act:14s} {r['phase']:10s} {r['heat_level']:16s} {r['bpm_range']:8s} {(r['audio_tone'] or ''):30s}  {r['narrative_notes'] or ''}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed",    action="store_true")
    parser.add_argument("--list",    action="store_true")
    parser.add_argument("--arc",     action="store_true",   help="Print emotion arc table")
    parser.add_argument("--prompt",  nargs=2, metavar=("ACT", "PHASE"))
    parser.add_argument("--act",     metavar="ACT")
    parser.add_argument("--phase",   metavar="PHASE")
    parser.add_argument("--pov",     metavar="POV")
    parser.add_argument("--tag",     metavar="TAG")
    parser.add_argument("--heat",    metavar="HEAT")
    parser.add_argument("--emotion", metavar="EMOTION")
    parser.add_argument("--imin",    type=int, default=1)
    parser.add_argument("--imax",    type=int, default=5)
    parser.add_argument("--n",       type=int, default=3)
    args = parser.parse_args()

    conn = connect()

    if args.seed or not any([args.list, args.arc, args.prompt]):
        seed(conn)

    if args.list:
        rows = get_lines(conn, act=args.act, phase=args.phase, pov=args.pov,
                         tag=args.tag, heat=args.heat, emotion=args.emotion,
                         intensity_min=args.imin, intensity_max=args.imax)
        _print_lines(rows)
        print(f"\n  {len(rows)} lines")

    if args.arc:
        rows = get_arc(conn, act=args.act, phase=args.phase, heat=args.heat)
        _print_arcs(rows)

    if args.prompt:
        act, phase = args.prompt
        out = prompt_phrases(conn, act, phase, n=args.n,
                             intensity_min=args.imin, intensity_max=args.imax)
        print(f"\n--- ComfyUI prompt phrases [{act} / {phase}] ---")
        print(out)

    conn.close()


if __name__ == "__main__":
    main()
