"""Hermetic tests for scripts/rly_character_profile.py (ADR 0010)."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_character_profile import (  # noqa: E402
    SOCIAL_OVERRIDES,
    extract_age_years,
    main,
    preserve_lifestyle_fields,
    profile_path_for_slug,
    sun_sign,
    validate_profile,
)

REPO_ROOT = SCRIPTS_DIR.parent
DEFAULT_PROFILE = REPO_ROOT / "docs" / "rly" / "profiles" / "aspen_profile.json"
DEFAULT_SCHEMA = REPO_ROOT / "docs" / "rly" / "character_profile.schema.json"


def _profile() -> dict:
    return json.loads(DEFAULT_PROFILE.read_text(encoding="utf-8"))


def _schema() -> dict:
    return json.loads(DEFAULT_SCHEMA.read_text(encoding="utf-8"))


def test_valid_aspen_profile_passes() -> None:
    assert validate_profile(_profile(), _schema()) == []


def test_invented_locked_repeatable_without_values_fails() -> None:
    profile = _profile()
    profile["prompt_body"]["repeatable"]["status"] = "locked"
    errors = validate_profile(profile, _schema())
    assert errors
    assert any("pinned when locked" in item for item in errors)


def test_unlocked_repeatable_cannot_pin_bust() -> None:
    profile = _profile()
    profile["prompt_body"]["repeatable"]["bust_size_class"] = "large"
    errors = validate_profile(profile, _schema())
    assert errors
    assert any("stay null" in item for item in errors)


def test_cli_validate_aspen_passes() -> None:
    assert main(["validate"]) == 0


def test_cli_validate_all_passes() -> None:
    assert main(["validate", "--all"]) == 0


def test_kendall_sourced_hobbies_are_present() -> None:
    path = REPO_ROOT / "docs" / "rly" / "profiles" / "kendall_profile.json"
    profile = json.loads(path.read_text(encoding="utf-8"))
    assert "hunting" in profile["hobbies"]
    assert validate_profile(profile, _schema()) == []


def test_aspen_authored_veil_canon() -> None:
    profile = _profile()
    assert profile["schema"] == "rly.character_profile.v2"
    assert profile["canon_status"] == "authored"
    assert profile["vitals"]["birthday"] == "2003-05-14"
    assert profile["vitals"]["sign"] == "taurus"
    assert profile["prompt_body"]["measurement_ranges"]["status"] == "authored"
    assert profile["prompt_body"]["measurement_ranges"]["numeric"]["bust"] == "36-38"
    assert profile["prompt_body"]["veil_target"]["status"] == "intended"
    assert profile["prompt_body"]["veil_target"]["bust_shape_hang"] == "heavy_teardrop"


def test_kendall_sourced_age_and_birthplace() -> None:
    path = REPO_ROOT / "docs" / "rly" / "profiles" / "kendall_profile.json"
    profile = json.loads(path.read_text(encoding="utf-8"))
    assert profile["vitals"]["age_years"] == 21
    assert profile["vitals"]["birthplace"] == "a small town in Texas"
    assert profile["vitals"]["lives_with_family"] == "away"


def test_aspen_lists_sister_irena() -> None:
    profile = _profile()
    assert "sister: Irena" in profile["vitals"]["family_members"]


def test_sign_without_birthday_fails() -> None:
    profile = _profile()
    profile["vitals"]["birthday"] = None
    profile["vitals"]["sign"] = "aries"
    errors = validate_profile(profile, _schema())
    assert errors
    assert any("birthday" in item for item in errors)


def test_sun_sign_matches_authored_birthday() -> None:
    assert sun_sign("2003-05-14") == "taurus"
    assert sun_sign("2004-12-02") == "sagittarius"


def test_extract_age_years_reads_explicit_age() -> None:
    assert extract_age_years("Amelia, 22, lives in Sacramento") == 22
    assert extract_age_years("no age here") is None


def test_christine_veil_age_is_22_without_the_old_bio() -> None:
    path = REPO_ROOT / "docs" / "rly" / "profiles" / "christine_profile.json"
    profile = json.loads(path.read_text(encoding="utf-8"))
    bio = " ".join(profile["background"])
    assert profile["vitals"]["age_years"] == 22
    assert profile["vitals"]["birthday"] == "2004-05-30"
    assert "almost 50" not in bio
    assert "earth years" not in bio
    assert "1980s" not in bio


def test_aspen_is_tied_to_solenne() -> None:
    profile = _profile()
    assert profile["veil_bond"]["status"] == "assigned"
    assert profile["veil_bond"]["sister"] == "solenne"
    assert profile["veil_bond"]["traits"]
    assert profile["personality_layers"]["primary"] == profile["personality"]
    assert "comfort" in profile["personality_layers"]["tertiary"] or "looking after" in profile["personality_layers"]["tertiary"]


def test_full_roster_is_authored_and_sister_tied() -> None:
    profiles = sorted((REPO_ROOT / "docs" / "rly" / "profiles").glob("*_profile.json"))
    assert len(profiles) == 78
    sisters = set()
    for path in profiles:
        profile = json.loads(path.read_text(encoding="utf-8"))
        assert profile["canon_status"] == "authored"
        assert profile["veil_bond"]["status"] == "assigned"
        assert profile["vitals"]["birthday"]
        assert profile["vitals"]["sign"]
        assert profile["prompt_body"]["veil_target"]["bust_shape_hang"] == "heavy_teardrop"
        assert profile["personality"] == profile["personality_layers"]["primary"]
        assert profile["personality_layers"]["tertiary"]
        assert profile["personality_layers"]["primary"] != profile["personality_layers"]["tertiary"]
        sisters.add(profile["veil_bond"]["sister"])
    assert sisters == {
        "mira",
        "solenne",
        "vael",
        "lyra",
        "shadow",
        "ashara",
        "nyth",
        "thessa",
        "witness",
    }


def test_social_circles_are_mutual_and_personality_weighted() -> None:
    profiles = {}
    for path in sorted((REPO_ROOT / "docs" / "rly" / "profiles").glob("*_profile.json")):
        profile = json.loads(path.read_text(encoding="utf-8"))
        profiles[profile["slug"]] = profile
    introvert_sizes = []
    extrovert_sizes = []
    for slug, profile in profiles.items():
        social = profile["social"]
        circle = social["friends"] + social["acquaintances"]
        assert 2 <= social["circle_size"] <= 15
        assert social["circle_size"] == len(circle)
        assert slug not in circle
        for other in circle:
            other_social = profiles[other]["social"]
            assert slug in other_social["friends"] + other_social["acquaintances"]
        if social["style"] == "introvert":
            introvert_sizes.append(social["circle_size"])
        if social["style"] == "extrovert":
            extrovert_sizes.append(social["circle_size"])
    assert introvert_sizes and extrovert_sizes
    assert sum(introvert_sizes) / len(introvert_sizes) < sum(extrovert_sizes) / len(extrovert_sizes)
    assert profiles["marin"]["social"]["style"] == "introvert"
    assert profiles["skye"]["social"]["style"] == "extrovert"
    assert profiles["skye"]["social"]["circle_size"] > profiles["marin"]["social"]["circle_size"]
    assert "irena" in profiles["aspen"]["social"]["friends"] + profiles["aspen"]["social"]["acquaintances"]
    assert profiles["skye"]["social"]["exes"] == ["zoe"]
    assert profiles["zoe"]["social"]["exes"] == ["skye"]
    assert profiles["layla"]["social"]["exes"] == ["chelsea"]
    assert profiles["chelsea"]["social"]["exes"] == ["layla"]
    assert profiles["farrah"]["social"]["exes"] == ["bea"]
    assert profiles["bea"]["social"]["exes"] == ["farrah"]
    for slug, profile in profiles.items():
        for other in profile["social"]["exes"]:
            assert slug in profiles[other]["social"]["exes"]
            assert profile["vitals"]["sexuality"] == "bisexual"
            assert profiles[other]["vitals"]["sexuality"] == "bisexual"
            assert other not in profile["social"]["friends"]


def test_desire_is_authored_for_adults_and_withheld_under_21() -> None:
    virgins = []
    withheld = []
    for path in sorted((REPO_ROOT / "docs" / "rly" / "profiles").glob("*_profile.json")):
        profile = json.loads(path.read_text(encoding="utf-8"))
        age = profile["vitals"]["age_years"]
        desire = profile["desire"]
        assert age >= 21
        if age < 21:
            assert desire["status"] == "withheld"
            assert desire["experience"] is None
            assert desire["kinks"] == []
            withheld.append(profile["slug"])
        else:
            assert desire["status"] == "authored"
            assert desire["turn_ons"]
            assert desire["measures"]["romance"] is not None
            if desire["experience"] == "virgin":
                virgins.append(profile["slug"])
    assert withheld == []
    assert set(virgins) == {"esha", "jessi", "nairne"}
    archived = sorted((REPO_ROOT / "docs" / "rly" / "archive" / "under_21" / "profiles").glob("*_profile.json"))
    assert {path.name for path in archived} == {
        "georgia_profile.json",
        "ione_profile.json",
        "taliya_profile.json",
        "winnie_profile.json",
    }


def test_lifestyle_is_authored_for_the_full_roster() -> None:
    religious = []
    no_college = []
    for path in sorted((REPO_ROOT / "docs" / "rly" / "profiles").glob("*_profile.json")):
        profile = json.loads(path.read_text(encoding="utf-8"))
        lifestyle = profile["lifestyle"]
        assert lifestyle["class"]
        assert lifestyle["profession"]
        assert lifestyle["clothes"]
        assert lifestyle["car"]
        if lifestyle["religion_upbringing"]:
            religious.append(profile["slug"])
        if lifestyle["education_status"] in {"none", "dropout"}:
            no_college.append(profile["slug"])
    assert "kendall" in religious
    assert "trish" in religious
    assert "noelle" in religious
    assert len(religious) >= 6
    assert len(no_college) >= 10
    aspen = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "aspen_profile.json").read_text(encoding="utf-8"))
    assert aspen["lifestyle"]["class"] == "wealthy"
    nairne = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "nairne_profile.json").read_text(encoding="utf-8"))
    assert nairne["lifestyle"]["education_status"] == "none"


def test_lived_texture_is_authored_for_the_full_roster() -> None:
    dwellings = set()
    for path in sorted((REPO_ROOT / "docs" / "rly" / "profiles").glob("*_profile.json")):
        profile = json.loads(path.read_text(encoding="utf-8"))
        lived = profile["lived"]
        assert lived["home"]["dwelling"]
        assert lived["money"]["income_band"]
        assert lived["relationship"]["status"]
        assert lived["voice"]["languages"]
        assert lived["places"]
        dwellings.add(lived["home"]["dwelling"])
        age = profile["vitals"]["age_years"]
        if isinstance(age, int) and age < 21:
            assert lived["habits"]["drink"] in {"does not drink", "rarely"}
    aspen = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "aspen_profile.json").read_text(encoding="utf-8"))
    farrah = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "farrah_profile.json").read_text(encoding="utf-8"))
    sienna = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "sienna_profile.json").read_text(encoding="utf-8"))
    assert "yacht" in aspen["lived"]["home"]["dwelling"]
    assert "couch" in farrah["lived"]["home"]["dwelling"]
    assert "penthouse" in sienna["lived"]["home"]["dwelling"]
    assert dwellings


def test_mbti_is_authored_for_the_full_roster() -> None:
    types = set()
    inspirations = set()
    for path in sorted((REPO_ROOT / "docs" / "rly" / "profiles").glob("*_profile.json")):
        profile = json.loads(path.read_text(encoding="utf-8"))
        mbti = profile["mbti"]
        assert mbti["type"]
        assert mbti["inspiration"]
        assert mbti["borrowed"]
        assert mbti["why"]
        types.add(mbti["type"])
        inspirations.add(mbti["inspiration"])
        style = profile["social"]["style"]
        if style == "introvert":
            assert mbti["type"].startswith("I")
        if style == "extrovert":
            assert mbti["type"].startswith("E")
    assert types == {
        "ISTJ",
        "ISFJ",
        "INFJ",
        "INTJ",
        "ISTP",
        "ISFP",
        "INFP",
        "INTP",
        "ESTP",
        "ESFP",
        "ENFP",
        "ENTP",
        "ESTJ",
        "ESFJ",
        "ENFJ",
        "ENTJ",
    }
    aspen = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "aspen_profile.json").read_text(encoding="utf-8"))
    assert aspen["mbti"]["type"] == "ISFP"
    assert aspen["mbti"]["inspiration"] == "Zooey Deschanel"
    assert len(inspirations) >= 40


def test_voice_accents_are_specific_for_tts() -> None:
    accents = set()
    languages = set()
    xtts = {
        "en",
        "es",
        "fr",
        "de",
        "it",
        "pt",
        "pl",
        "tr",
        "ru",
        "nl",
        "cs",
        "ar",
        "zh-cn",
        "ja",
        "hu",
        "ko",
        "hi",
    }
    for path in sorted((REPO_ROOT / "docs" / "rly" / "profiles").glob("*_profile.json")):
        profile = json.loads(path.read_text(encoding="utf-8"))
        voice = profile["lived"]["voice"]
        assert voice["accent"]
        assert voice["accent"] != "local"
        assert voice["tts_language"] in xtts
        assert voice["sample"]
        assert voice["clone_note"]
        accents.add(voice["accent"])
        languages.add(voice["tts_language"])
    amara = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "amara_profile.json").read_text(encoding="utf-8"))
    daxia = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "daxia_profile.json").read_text(encoding="utf-8"))
    jessi = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "jessi_profile.json").read_text(encoding="utf-8"))
    farrah = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "farrah_profile.json").read_text(encoding="utf-8"))
    aspen = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "aspen_profile.json").read_text(encoding="utf-8"))
    assert amara["lived"]["voice"]["accent"] == "Jamaican English"
    assert daxia["lived"]["voice"]["tts_language"] == "zh-cn"
    assert jessi["lived"]["voice"]["tts_language"] == "es"
    assert "American" in farrah["lived"]["voice"]["accent"]
    assert aspen["lived"]["voice"]["accent"] == "Swedish English"
    assert len(accents) >= 40
    assert {"en", "es", "fr", "de", "it", "pt", "cs", "ru", "zh-cn", "ar", "hi"} <= languages
    roster = json.loads((REPO_ROOT / "docs" / "rly" / "voice_roster.json").read_text(encoding="utf-8"))
    assert len(roster["characters"]) == 78


def test_visual_accent_alignment_allows_lived_exceptions() -> None:
    alignments = set()
    for path in sorted((REPO_ROOT / "docs" / "rly" / "profiles").glob("*_profile.json")):
        profile = json.loads(path.read_text(encoding="utf-8"))
        voice = profile["lived"]["voice"]
        assert voice["visual_alignment"] in {"aligned", "lived_elsewhere", "look_differs"}
        assert voice["visual_note"]
        alignments.add(voice["visual_alignment"])
    sable = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "sable_profile.json").read_text(encoding="utf-8"))
    jessi = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "jessi_profile.json").read_text(encoding="utf-8"))
    christine = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "christine_profile.json").read_text(encoding="utf-8"))
    farrah = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "farrah_profile.json").read_text(encoding="utf-8"))
    assert sable["lived"]["voice"]["visual_alignment"] == "lived_elsewhere"
    assert sable["lived"]["voice"]["accent"] == "Pacific Northwest English"
    assert jessi["lived"]["voice"]["visual_alignment"] == "look_differs"
    assert jessi["lived"]["voice"]["tts_language"] == "es"
    assert christine["lived"]["voice"]["visual_alignment"] == "look_differs"
    assert christine["lived"]["voice"]["tts_language"] == "en"
    assert farrah["lived"]["voice"]["visual_alignment"] == "lived_elsewhere"
    assert alignments == {"aligned", "lived_elsewhere", "look_differs"}


def test_preserve_lifestyle_fields_keeps_sourced_lists(tmp_path: Path) -> None:
    existing = tmp_path / "kendall_profile.json"
    existing.write_text(
        json.dumps({"hobbies": ["hunting"], "likes": ["travel"], "dislikes": []}),
        encoding="utf-8",
    )
    fresh = {"hobbies": [], "likes": [], "dislikes": []}
    merged = preserve_lifestyle_fields(fresh, existing)
    assert merged["hobbies"] == ["hunting"]
    assert merged["likes"] == ["travel"]
    assert merged["dislikes"] == []


@pytest.mark.parametrize("bad_date", ["2003-02-30", "2003-13-45"])
def test_invalid_calendar_birthday_rejected(bad_date: str) -> None:
    profile = _profile()
    profile["vitals"]["birthday"] = bad_date
    profile["vitals"]["sign"] = "taurus"
    errors = validate_profile(profile, _schema())
    assert any("valid calendar date" in item for item in errors)


def test_under_21_rejects_non_null_desire_measures() -> None:
    profile = _profile()
    profile["vitals"]["age_years"] = 20
    profile["desire"] = {
        "status": "withheld",
        "experience": None,
        "attracted_to": [],
        "turn_ons": [],
        "turn_offs": [],
        "kinks": [],
        "measures": {
            "dominance": None,
            "novelty": None,
            "romance": 50,
            "exhibition": None,
            "intensity": None,
        },
    }
    errors = validate_profile(profile, _schema())
    assert any("desire.measures.romance" in item and "under 21" in item for item in errors)


def test_virgin_rejects_non_empty_kinks() -> None:
    profile = _profile()
    profile["desire"]["experience"] = "virgin"
    profile["desire"]["kinks"] = ["bondage"]
    errors = validate_profile(profile, _schema())
    assert any("desire.kinks" in item and "virgin" in item for item in errors)


def test_authored_rejects_null_age_years() -> None:
    profile = _profile()
    assert profile["canon_status"] == "authored"
    profile["vitals"]["age_years"] = None
    errors = validate_profile(profile, _schema())
    assert any("vitals.age_years" in item and "authored" in item for item in errors)


def test_nested_extra_keys_rejected() -> None:
    profile = _profile()
    profile["lived"]["home"]["extra_field"] = "unexpected"
    profile["prompt_body"]["veil_target"]["extra_target"] = "unexpected"
    errors = validate_profile(profile, _schema())
    assert any("lived.home unexpected keys: extra_field" in item for item in errors)
    assert any("prompt_body.veil_target unexpected keys: extra_target" in item for item in errors)


def test_lived_places_nonempty_and_social_friends_duplicates_rejected() -> None:
    profile = _profile()
    profile["lived"]["places"] = [""]
    existing_friend = profile["social"]["friends"][0]
    profile["social"]["friends"].append(existing_friend)
    errors = validate_profile(profile, _schema())
    assert any("lived.places[0] must be a non-empty string" in item for item in errors)
    assert any("social.friends contains duplicate entries" in item for item in errors)


@pytest.mark.parametrize("bad_slug", ["../evil", "a/b", "Aspen", "bad slug", ""])
def test_profile_path_for_slug_rejects_invalid_slugs(bad_slug: str) -> None:
    with pytest.raises(ValueError):
        profile_path_for_slug(bad_slug)


def test_preserve_lifestyle_fields_keeps_authored_prompt_clauses(tmp_path: Path) -> None:
    existing = tmp_path / "aspen_profile.json"
    authored_clauses = {
        "appearance": "tall blonde",
        "body": "hourglass build. large bust, heavy teardrop. natural breasts.",
    }
    existing.write_text(
        json.dumps(
            {
                "canon_status": "authored",
                "prompt_clauses": authored_clauses,
                "hobbies": [],
                "likes": [],
                "dislikes": [],
            }
        ),
        encoding="utf-8",
    )
    fresh = {
        "canon_status": "extracted",
        "prompt_clauses": {"appearance": "card appearance", "body": "card body"},
        "hobbies": [],
        "likes": [],
        "dislikes": [],
    }
    merged = preserve_lifestyle_fields(fresh, existing)
    assert merged["prompt_clauses"] == authored_clauses
    assert merged["prompt_clauses"]["body"] == authored_clauses["body"]


def test_validate_profile_rejects_unknown_sister_with_injected_set() -> None:
    profile = _profile()
    errors = validate_profile(profile, _schema(), sisters={"mira", "lyra"})
    assert any("veil_bond.sister" in item and profile["veil_bond"]["sister"] in item for item in errors)


def test_social_overrides_leona_45_and_no_duplicate_keys() -> None:
    assert SOCIAL_OVERRIDES["leona"] == 45
    src = (SCRIPTS_DIR / "rly_character_profile.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    found = False
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "SOCIAL_OVERRIDES":
                    assert isinstance(node.value, ast.Dict)
                    keys = [
                        key.value
                        for key in node.value.keys
                        if isinstance(key, ast.Constant)
                    ]
                    assert len(keys) == len(set(keys))
                    assert "leona" in keys
                    found = True
    assert found


def test_missing_sisters_path_fails_closed(tmp_path: Path, monkeypatch) -> None:
    import rly_character_profile as mod

    monkeypatch.setattr(mod, "SISTERS_PATH", tmp_path / "missing_sisters.json")
    errors = validate_profile(_profile(), _schema())
    assert any("unable to load Veil sisters" in item for item in errors)


def test_circle_size_rejects_bool_on_extracted_profile() -> None:
    profile = _profile()
    profile["canon_status"] = "extracted"
    profile["social"]["friends"] = []
    profile["social"]["acquaintances"] = []
    profile["social"]["circle_size"] = False
    errors = validate_profile(profile, _schema(), sisters={"mira", "solenne", "vael", "lyra", "shadow", "ashara", "nyth", "thessa", "witness"})
    assert any("circle_size" in item for item in errors)


def test_unhashable_social_entry_returns_error_not_typeerror() -> None:
    profile = _profile()
    profile["social"]["friends"] = [{"slug": "irena"}]
    errors = validate_profile(profile, _schema(), sisters={"mira", "solenne", "vael", "lyra", "shadow", "ashara", "nyth", "thessa", "witness"})
    assert errors


def test_health_layers_stay_sparse_and_age_safe() -> None:
    authored = []
    kinds = {"mental": set(), "medical": set(), "unevaluated": set()}
    for path in sorted((REPO_ROOT / "docs" / "rly" / "profiles").glob("*_profile.json")):
        profile = json.loads(path.read_text(encoding="utf-8"))
        health = profile["health"]
        age = profile["vitals"]["age_years"]
        if isinstance(age, int) and age < 21:
            assert health["status"] == "none"
            assert health["conditions"] == []
        if health["status"] == "authored":
            authored.append(profile["slug"])
            for item in health["conditions"]:
                kinds[item["kind"]].add(profile["slug"])
                if item["kind"] == "unevaluated":
                    assert item["evaluated"] is False
    assert set(authored) == {"amelia", "asha", "chloe", "daxia", "jessi", "marley", "nell", "valeria"}
    assert kinds["mental"] == {"amelia", "chloe", "jessi"}
    assert kinds["medical"] == {"asha", "nell", "valeria"}
    assert kinds["unevaluated"] == {"daxia", "marley"}
    chloe = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "chloe_profile.json").read_text(encoding="utf-8"))
    assert chloe["lived"]["habits"]["drink"] == "in recovery, does not drink"


def test_national_service_stays_sparse_and_civic() -> None:
    authored = []
    for path in sorted((REPO_ROOT / "docs" / "rly" / "profiles").glob("*_profile.json")):
        profile = json.loads(path.read_text(encoding="utf-8"))
        service = profile["service"]
        age = profile["vitals"]["age_years"]
        if isinstance(age, int) and age < 21:
            assert service["status"] == "none"
        if service["status"] == "authored":
            authored.append(profile["slug"])
            assert service["country"]
            assert "combat" not in (service["role"] or "").lower()
            assert "civic" in service["note"].lower() or "ordinary" in service["note"].lower()
    assert set(authored) == {"annika", "phoenix"}
    phoenix = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "phoenix_profile.json").read_text(encoding="utf-8"))
    annika = json.loads((REPO_ROOT / "docs" / "rly" / "profiles" / "annika_profile.json").read_text(encoding="utf-8"))
    assert phoenix["service"]["country"] == "Finland"
    assert annika["service"]["country"] == "Denmark"
    assert "Finnish voluntary service" in phoenix["lifestyle"]["past_jobs"]
    assert "Danish national service" in annika["lifestyle"]["past_jobs"]


def test_preserve_lifestyle_fields_keeps_generated_consensus(tmp_path: Path) -> None:
    existing = _profile()
    existing_path = tmp_path / "aspen_profile.json"
    existing_path.write_text(json.dumps(existing), encoding="utf-8")
    fresh = _profile()
    fresh["prompt_body"]["generated_consensus"] = None
    merged = preserve_lifestyle_fields(fresh, existing_path)
    assert merged["prompt_body"]["generated_consensus"] == existing["prompt_body"]["generated_consensus"]
