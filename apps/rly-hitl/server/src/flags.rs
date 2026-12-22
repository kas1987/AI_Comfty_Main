use serde::Serialize;
use serde_json::Value;

#[derive(Clone, Debug, Serialize)]
pub struct Flag {
    pub path: String,
    pub severity: String,
    pub reason: String,
}

const WEEKEND: &str = "errands, one social plan, and whatever the job did not finish";
const SLEEP: &str = "late if the week allows, earlier when the job starts early";
const TEXTING: &str = "normal phone pace";
const HEIGHT: &str = "about 5'6\"";
const HAIR: &str = "the usual hair, less done than a shoot";
const HOUSING: &str = "pays rent or housing from current work";
const DEBT: &str = "ordinary, not crushing";
const PETS: &str = "no pet right now";
const RELATIONSHIP: &str = "not currently partnered";
const RADIO: &str = "whatever is on the local radio";
const WATCH: &str = "a show in the background";

const THIN_SLUGS: &[&str] = &[
    "marisol", "raquel", "steph", "trinity", "briana", "esme", "irena", "luna", "roxy", "tessa",
    "mabel", "charlie", "asha", "nevaeh",
];

fn text<'a>(value: &'a Value, path: &[&str]) -> &'a str {
    let mut current = value;
    for key in path {
        current = match current.get(*key) {
            Some(next) => next,
            None => return "",
        };
    }
    current.as_str().unwrap_or("")
}

fn int_at(value: &Value, path: &[&str]) -> Option<i64> {
    let mut current = value;
    for key in path {
        current = current.get(*key)?;
    }
    current.as_i64()
}

fn string_list(value: &Value, path: &[&str]) -> Vec<String> {
    let mut current = value;
    for key in path {
        current = match current.get(*key) {
            Some(next) => next,
            None => return Vec::new(),
        };
    }
    current
        .as_array()
        .map(|items| {
            items
                .iter()
                .filter_map(|item| item.as_str().map(str::to_string))
                .collect()
        })
        .unwrap_or_default()
}

fn push(flags: &mut Vec<Flag>, path: &str, severity: &str, reason: &str) {
    flags.push(Flag {
        path: path.to_string(),
        severity: severity.to_string(),
        reason: reason.to_string(),
    });
}

fn car_is_daily(car: &str) -> bool {
    let lower = car.to_lowercase();
    !(lower.contains("no car")
        || lower.contains("no daily")
        || lower.contains("no current")
        || lower.contains("borrowed")
        || lower.is_empty())
}

fn commute_mentions_vehicle(commute: &str) -> bool {
    let lower = commute.to_lowercase();
    ["car", "drive", "truck", "driver"].iter().any(|token| lower.contains(token))
}

fn commute_is_rides_or_bike(commute: &str) -> bool {
    let lower = commute.to_lowercase();
    ["rides", "bike"].iter().any(|token| lower.contains(token))
}

fn commute_is_transit(commute: &str) -> bool {
    let lower = commute.to_lowercase();
    [
        "transit", "bus", "metro", "tube", "subway", "tram", "dart", "green line", "red line",
        "the t", "the el",
    ]
    .iter()
    .any(|token| lower.contains(token))
}

pub fn flags_for(profile: &Value) -> Vec<Flag> {
    let mut flags = Vec::new();
    let slug = text(profile, &["slug"]);
    let age = int_at(profile, &["vitals", "age_years"]);
    let bracket = text(profile, &["vitals", "age_bracket"]);
    let birthplace = text(profile, &["vitals", "birthplace"]);
    let neighborhood = text(profile, &["lived", "home", "neighborhood"]);
    let weekend = text(profile, &["lived", "rhythm", "weekend"]);
    let sleep = text(profile, &["lived", "rhythm", "sleep"]);
    let commute = text(profile, &["lived", "rhythm", "commute"]);
    let texting = text(profile, &["lived", "voice", "texting"]);
    let tell = text(profile, &["lived", "voice", "tell"]);
    let visual_note = text(profile, &["lived", "voice", "visual_note"]);
    let height = text(profile, &["lived", "presence", "height"]);
    let hair = text(profile, &["lived", "presence", "hair_weekday"]);
    let housing = text(profile, &["lived", "money", "housing"]);
    let debt = text(profile, &["lived", "money", "debt"]);
    let income = text(profile, &["lived", "money", "income_band"]);
    let pets = text(profile, &["lived", "pets", "detail"]);
    let relationship = text(profile, &["lived", "relationship", "note"]);
    let stress = text(profile, &["lived", "habits", "stress"]);
    let ritual = text(profile, &["lived", "habits", "ritual"]);
    let drink = text(profile, &["lived", "habits", "drink"]);
    let smoke = text(profile, &["lived", "habits", "smoke"]);
    let car = text(profile, &["lifestyle", "car"]);
    let profession = text(profile, &["lifestyle", "profession"]);
    let family_notes = text(profile, &["lived", "family_life", "notes"]);
    let desire_status = text(profile, &["desire", "status"]);
    let music = string_list(profile, &["lived", "media", "music"]);
    let watch = string_list(profile, &["lived", "media", "watch"]);
    let places = string_list(profile, &["lived", "places"]);
    let family_members = string_list(profile, &["vitals", "family_members"]);
    let background = string_list(profile, &["background"]).join(" ").to_lowercase();

    if weekend == WEEKEND {
        push(
            &mut flags,
            "lived.rhythm.weekend",
            "p2",
            "Template weekend. Write the actual Saturday.",
        );
    }
    if sleep == SLEEP {
        push(
            &mut flags,
            "lived.rhythm.sleep",
            "p2",
            "Template sleep line. Name the real hours.",
        );
    }
    if texting == TEXTING {
        push(
            &mut flags,
            "lived.voice.texting",
            "p2",
            "Texting is still the roster default.",
        );
    }
    if tell.starts_with("sounds like:") {
        push(
            &mut flags,
            "lived.voice.tell",
            "p2",
            "Tell restates the personality line.",
        );
    }
    if height == HEIGHT {
        push(
            &mut flags,
            "lived.presence.height",
            "p2",
            "Default height. Give a lived measurement.",
        );
    }
    if hair == HAIR {
        push(
            &mut flags,
            "lived.presence.hair_weekday",
            "p2",
            "Default weekday hair.",
        );
    }
    if housing == HOUSING {
        push(
            &mut flags,
            "lived.money.housing",
            "p2",
            "Generic housing line.",
        );
    }
    if debt == DEBT {
        push(
            &mut flags,
            "lived.money.debt",
            "p2",
            "Generic debt line.",
        );
    }
    if pets == PETS {
        push(
            &mut flags,
            "lived.pets.detail",
            "p2",
            "Default pet line.",
        );
    }
    if relationship == RELATIONSHIP {
        push(
            &mut flags,
            "lived.relationship.note",
            "p2",
            "Default relationship note.",
        );
    }
    if music.iter().any(|item| item == RADIO) {
        push(
            &mut flags,
            "lived.media.music",
            "p2",
            "Music is still local radio.",
        );
    }
    if watch.iter().any(|item| item == WATCH) {
        push(
            &mut flags,
            "lived.media.watch",
            "p2",
            "Watch list is still a background show.",
        );
    }
    if stress.starts_with("falls back on being") {
        push(
            &mut flags,
            "lived.habits.stress",
            "p2",
            "Stress restates a trait.",
        );
    }
    if ritual.starts_with("a private reset after") {
        push(
            &mut flags,
            "lived.habits.ritual",
            "p2",
            "Ritual is still the template reset.",
        );
    }
    if places
        .first()
        .is_some_and(|place| place.starts_with("a local spot"))
    {
        push(
            &mut flags,
            "lived.places",
            "p1",
            "Places are still a local spot plus a late cafe.",
        );
    }
    if visual_note.contains("Author look:") {
        push(
            &mut flags,
            "lived.voice.visual_note",
            "p3",
            "Visual note pastes the full appearance clause.",
        );
    }

    let vague_home = matches!(
        neighborhood,
        "Finland" | "Australia" | "Spain" | "the international modeling circuit"
    ) || neighborhood.contains("still learning")
        || neighborhood == birthplace && !birthplace.contains(',');
    if vague_home {
        push(
            &mut flags,
            "lived.home.neighborhood",
            "p1",
            "Home is a country, circuit, or unnamed city.",
        );
    }

    if car_is_daily(car) {
        if commute_is_rides_or_bike(commute) {
            push(
                &mut flags,
                "lived.rhythm.commute",
                "p0",
                "Commute ignores the car on the lifestyle card.",
            );
            push(
                &mut flags,
                "lifestyle.car",
                "p0",
                "Car and commute disagree.",
            );
        } else if commute_is_transit(commute) && !commute_mentions_vehicle(commute) {
            push(
                &mut flags,
                "lived.rhythm.commute",
                "p1",
                "Lifestyle lists a car, but the lived commute is transit.",
            );
        }
    }

    if background.contains("drink") && background.contains("fish") && drink == "socially" {
        push(
            &mut flags,
            "lived.habits.drink",
            "p0",
            "Author card says she drinks like a fish.",
        );
    }
    if (background.contains("vape") || background.contains("tobacco") || background.contains("chews"))
        && smoke == "does not smoke"
    {
        push(
            &mut flags,
            "lived.habits.smoke",
            "p0",
            "Author card names tobacco or vaping.",
        );
    }

    if let Some(years) = age {
        if years < 20 && bracket == "20s" {
            push(
                &mut flags,
                "vitals.age_bracket",
                "p0",
                "Age bracket says 20s while she is still a teen.",
            );
        }
        if years < 21 {
            if desire_status != "withheld" && !desire_status.is_empty() {
                push(
                    &mut flags,
                    "desire.status",
                    "p0",
                    "Under-21 desire must stay withheld.",
                );
            }
            push(
                &mut flags,
                "vitals.age_years",
                "p1",
                "Under-21 card. Keep the week non-sexual and health/service none.",
            );
        }
    }

    let family_or_private = profession.contains("no job")
        || profession.contains("family money")
        || profession.contains("private");
    if family_or_private && housing == HOUSING {
        push(
            &mut flags,
            "lived.money.housing",
            "p0",
            "Housing says current work, but the money is family or private.",
        );
    }
    if (profession.to_lowercase().contains("supermodel")
        || profession.to_lowercase().contains("star chef"))
        && income == "low"
    {
        push(
            &mut flags,
            "lived.money.income_band",
            "p0",
            "Income band is low for this profession.",
        );
    }
    if profession.contains("between jobs") && income == "middle" {
        push(
            &mut flags,
            "lived.money.income_band",
            "p0",
            "Between-jobs week still carries a middle income.",
        );
    }

    if family_members.is_empty() || family_notes == "no named family on the roster" {
        push(
            &mut flags,
            "lived.family_life.notes",
            "p3",
            "Family is unnamed. Add people if the bio already has them.",
        );
    }

    if THIN_SLUGS.contains(&slug) {
        push(
            &mut flags,
            "slug",
            "p1",
            "Thin lived card from the 2026-12-21 roster review.",
        );
    }
    if slug == "jessi" {
        push(
            &mut flags,
            "social.friends",
            "p0",
            "Keep local ties. Do not invent instant cross-country friendship.",
        );
    }
    if slug == "phoenix" {
        push(
            &mut flags,
            "vitals.current_residence",
            "p0",
            "Name a Finnish city, and check the hair motif against the white-haired card.",
        );
    }
    if slug == "winnie" {
        push(
            &mut flags,
            "lived.phone.posting",
            "p0",
            "Under-21 posting line still needs a human pass.",
        );
    }

    flags
}

pub fn priority_for(flags: &[Flag]) -> String {
    for level in ["p0", "p1", "p2", "p3"] {
        if flags.iter().any(|flag| flag.severity == level) {
            return level.to_string();
        }
    }
    "ok".to_string()
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn winnie_gets_p0_age_and_car_flags() {
        let profile = json!({
            "slug": "winnie",
            "background": ["Winnie is a 19y/o bikini barista"],
            "vitals": {
                "age_years": 19,
                "age_bracket": "20s",
                "current_residence": "Santa Barbara, California",
                "birthplace": "Santa Barbara, California",
                "family_members": []
            },
            "lifestyle": { "car": "old Honda Civic", "profession": "barista" },
            "lived": {
                "home": { "neighborhood": "near the Santa Barbara beach" },
                "money": { "housing": "split rent", "debt": "small", "income_band": "low" },
                "rhythm": { "weekend": "the beach", "sleep": "early", "commute": "rides or a bike" },
                "voice": { "texting": "normal phone pace", "tell": "sounds like: Easy", "visual_note": "Author look: blonde" },
                "presence": { "height": "about 5'6\"", "hair_weekday": "the usual hair, less done than a shoot" },
                "pets": { "detail": "no pet right now" },
                "relationship": { "note": "not dating anyone in public" },
                "habits": { "stress": "falls back on being easy", "ritual": "a private reset after bikini barista shifts", "drink": "does not drink", "smoke": "does not smoke" },
                "media": { "music": ["whatever is on the local radio"], "watch": ["a show in the background"] },
                "places": ["The Coconut Shack"],
                "family_life": { "notes": "no named family on the roster" },
                "phone": { "posting": "posts sometimes" }
            },
            "desire": { "status": "withheld" }
        });
        let flags = flags_for(&profile);
        assert_eq!(priority_for(&flags), "p0");
        assert!(flags.iter().any(|flag| flag.path == "vitals.age_bracket"));
        assert!(flags.iter().any(|flag| flag.path == "lived.rhythm.commute"));
    }

    #[test]
    fn aspen_is_not_p0() {
        let profile = json!({
            "slug": "aspen",
            "background": ["She's spoiled."],
            "vitals": {
                "age_years": 23,
                "age_bracket": "20s",
                "current_residence": "Mediterranean yacht circuit",
                "birthplace": "Stockholm, Sweden",
                "family_members": ["sister: Irena"]
            },
            "lifestyle": { "car": "no daily car; drivers and tenders", "profession": "model and yacht guest" },
            "lived": {
                "home": { "neighborhood": "Mediterranean yacht circuit" },
                "money": { "housing": "hosts and shoots cover the cabin", "debt": "none that she admits", "income_band": "high" },
                "rhythm": { "weekend": "whoever is hosting", "sleep": "late on the water", "commute": "tenders and drivers" },
                "voice": { "texting": "warm, short, plant photos", "tell": "talks about the plants before the party", "visual_note": "Look, origin, and accent agree. Author look: blonde" },
                "presence": { "height": "5'8\"", "hair_weekday": "loose, salt-soft" },
                "pets": { "detail": "wants a cat in a real apartment someday" },
                "relationship": { "note": "collects attention; does not keep a public partner" },
                "habits": { "stress": "falls back on being soft", "ritual": "a private reset after conservatory gardening", "drink": "socially", "smoke": "does not smoke" },
                "media": { "music": ["quiet acoustic"], "watch": ["almost nothing"] },
                "places": ["a yacht salon"],
                "family_life": { "notes": "sister: Irena" }
            },
            "desire": { "status": "authored" }
        });
        let flags = flags_for(&profile);
        assert_ne!(priority_for(&flags), "p0");
        assert!(flags.iter().any(|flag| flag.path == "lived.habits.stress"));
    }
}
