import { useEffect, useState } from "react";
import type { AnalysisHistory, AnalysisPass, Flag, PhotoSet } from "./types";

function asObj(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}

function asList(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.map((item) => String(item).trim()).filter(Boolean);
}

function asText(value: unknown): string {
  if (value === null || value === undefined) return "";
  return String(value).trim();
}

function hasFlag(flags: Flag[], prefix: string): boolean {
  return flags.some((f) => f.path === prefix || f.path.startsWith(`${prefix}.`));
}

function nonemptyText(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

function isAnalysisPass(value: unknown): value is AnalysisPass {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const pass = value as Record<string, unknown>;
  return (
    nonemptyText(pass.pass_id) !== "" &&
    nonemptyText(pass.kind) !== "" &&
    nonemptyText(pass.source) !== "" &&
    nonemptyText(pass.status) !== "" &&
    !!pass.finding &&
    typeof pass.finding === "object" &&
    !Array.isArray(pass.finding)
  );
}

function analysisPasses(history: AnalysisHistory | null | undefined): AnalysisPass[] {
  if (!Array.isArray(history?.passes)) return [];
  return history.passes.filter(isAnalysisPass);
}

function passFindingSummary(pass: AnalysisPass): string {
  const finding = asObj(pass.finding);
  const stillPass = asObj(finding.still_pass);
  const crossTeam = asObj(finding.cross_team);
  return (
    [
      asText(pass.status),
      asText(finding.bust_action),
      asText(finding.cup_est),
      asText(stillPass.final_direction),
      crossTeam.family_match === true || crossTeam.family_match === false
        ? `family match ${familyMatchText(crossTeam.family_match)}`
        : "",
    ]
      .filter(Boolean)
      .join(" · ") || "—"
  );
}

function passFamilyMismatch(pass: AnalysisPass): boolean {
  return asObj(asObj(pass.finding).cross_team).family_match === false;
}

function familyMatchText(value: unknown): string {
  if (value === true) return "yes";
  if (value === false) return "no";
  return "—";
}

// Curated handwriting fonts installed locally on Windows, tuned for paper stock.
const PAPER_PENS = [
  { font: '"Segoe Script", cursive', scale: 0.84, weight: 400, track: "-0.01em", tiltMin: -7, tiltSpan: 6 },
  { font: '"Ink Free", cursive', scale: 1.04, weight: 400, track: "0.02em", tiltMin: -5, tiltSpan: 7 },
  { font: '"Segoe Print", cursive', scale: 0.88, weight: 400, track: "-0.01em", tiltMin: -4, tiltSpan: 6 },
  { font: '"Bradley Hand ITC", cursive', scale: 1.02, weight: 400, track: "0.01em", tiltMin: -6, tiltSpan: 7 },
  { font: '"Freestyle Script", cursive', scale: 1.38, weight: 400, track: "0.02em", tiltMin: -6, tiltSpan: 6 },
  { font: '"French Script MT", cursive', scale: 1.36, weight: 400, track: "0.01em", tiltMin: -4, tiltSpan: 5 },
  { font: '"Gabriola", cursive', scale: 1.24, weight: 400, track: "0.01em", tiltMin: -5, tiltSpan: 6 },
  { font: '"Lucida Handwriting", cursive', scale: 0.8, weight: 400, track: "-0.02em", tiltMin: -6, tiltSpan: 6 },
  { font: '"Mistral", cursive', scale: 1.18, weight: 400, track: "0.02em", tiltMin: -6, tiltSpan: 6 },
  { font: '"Pristina", cursive', scale: 1.18, weight: 400, track: "0.02em", tiltMin: -7, tiltSpan: 6 },
] as const;

// Dark fountain-pen inks crafted for crisp contrast on warm cotton paper stock.
const PAPER_INKS = [
  "#1b2d4b", // midnight blue fountain pen
  "#5a1e24", // burgundy ink
  "#2e2017", // iron-gall espresso
  "#1e3d2f", // forest ink
  "#3b2647", // deep plum ink
  "#252930", // graphite black
] as const;

const FLOURISHES = [
  null,
  null,
  "M2 7 C 28 2, 66 2, 98 6",
  "M4 4 Q 50 11 96 2",
  "M10 6 L 94 3",
] as const;

function fnv1a(input: string, seed = 2166136261): number {
  let hash = seed >>> 0;
  for (let i = 0; i < input.length; i += 1) {
    hash ^= input.charCodeAt(i);
    hash = Math.imul(hash, 16777619) >>> 0;
  }
  return hash >>> 0;
}

function PaperSignature({ name }: { name: string }) {
  const key = name.trim().toLowerCase();
  const h1 = fnv1a(key, 0x811c9dc5);
  const h2 = fnv1a(key, 0x9e3779b1);
  const h3 = fnv1a(key, 0x85ebca6b);
  const pen = PAPER_PENS[h1 % PAPER_PENS.length];
  const ink = PAPER_INKS[h2 % PAPER_INKS.length];
  const tilt = pen.tiltMin + ((h1 >>> 8) % pen.tiltSpan);
  const flourish = FLOURISHES[(h3 >>> 4) % FLOURISHES.length];

  return (
    <span
      className="paper-sig"
      style={{
        ["--sign-font" as string]: pen.font,
        ["--sign-ink" as string]: ink,
        ["--sign-scale" as string]: String(pen.scale),
        ["--sign-weight" as string]: String(pen.weight),
        ["--sign-track" as string]: pen.track,
        ["--sign-tilt" as string]: `${tilt}deg`,
      }}
    >
      <span>{name}</span>
      {flourish ? (
        <svg viewBox="0 0 100 12" preserveAspectRatio="none" aria-hidden="true">
          <path d={flourish} fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
        </svg>
      ) : null}
    </span>
  );
}

type SliderDef = {
  id: string;
  left: string;
  right: string;
  baseline: number;
};

function buildSpectrum(profile: Record<string, unknown>): { sliders: SliderDef[]; withheld: boolean } {
  const social = asObj(profile.social);
  const desire = asObj(profile.desire);
  const measures = asObj(desire.measures);

  const sliders: SliderDef[] = [];
  if (typeof social.extraversion === "number") {
    sliders.push({ id: "extraversion", left: "Solitary", right: "Social", baseline: social.extraversion });
  }

  const withheld = asText(desire.status) === "withheld";
  if (!withheld) {
    const map: Array<[string, string, string]> = [
      ["dominance", "Yielding", "Dominant"],
      ["novelty", "Grounded", "Novelty-seeking"],
      ["romance", "Guarded", "Romantic"],
      ["exhibition", "Private", "Exhibitionist"],
      ["intensity", "Measured", "Intense"],
    ];
    for (const [k, left, right] of map) {
      if (typeof measures[k] === "number") {
        sliders.push({ id: k, left, right, baseline: measures[k] as number });
      }
    }
  }

  return { sliders, withheld };
}

export default function DossierSheet({
  dossierNumber,
  profile,
  flags,
  priority,
  photos,
  analysis,
  activePhoto,
  onSelectPhoto,
  onOpenLightbox,
}: {
  dossierNumber: number;
  profile: Record<string, unknown>;
  flags: Flag[];
  priority: string;
  photos?: PhotoSet;
  analysis?: AnalysisHistory | null;
  activePhoto: string | null;
  onSelectPhoto: (url: string) => void;
  onOpenLightbox: () => void;
}) {
  const slug = asText(profile.slug);
  const name = asText(profile.name) || slug;
  const trigger = asText(profile.trigger);
  const reviewStatus = asText(profile.review_status) || "unreviewed";
  const personality = asText(profile.personality);
  const bg = asList(profile.background);

  const vitals = asObj(profile.vitals);
  const lifestyle = asObj(profile.lifestyle);
  const lived = asObj(profile.lived);
  const social = asObj(profile.social);
  const veil = asObj(profile.veil_bond);
  const layers = asObj(profile.personality_layers);
  const mbti = asObj(profile.mbti);
  const health = asObj(profile.health);
  const service = asObj(profile.service);
  const desire = asObj(profile.desire);
  const prompt = asObj(profile.prompt_clauses);

  const home = asObj(lived.home);
  const money = asObj(lived.money);
  const rhythm = asObj(lived.rhythm);
  const habits = asObj(lived.habits);
  const presence = asObj(lived.presence);
  const voice = asObj(lived.voice);
  const arc = asObj(lived.arc);
  const rel = asObj(lived.relationship);
  const food = asObj(lived.food);
  const media = asObj(lived.media);
  const places = asObj(lived.places);
  const phone = asObj(lived.phone);
  const pets = asObj(lived.pets);
  const famLife = asObj(lived.family_life);

  const { sliders, withheld } = buildSpectrum(profile);
  const [tuning, setTuning] = useState<Record<string, number>>({});

  useEffect(() => {
    setTuning({});
  }, [slug]);

  const activeKind = photos?.author.find((p) => p.url === activePhoto)?.kind ?? "image";
  const noText = String(dossierNumber).padStart(3, "0");

  const ageText = [asText(vitals.age_years), asText(vitals.age_bracket)].filter(Boolean).join(" · ") || "—";
  const originText = (() => {
    const bp = asText(vitals.birthplace);
    const res = asText(vitals.current_residence);
    if (bp && res && bp !== res) return `${res} (from ${bp})`;
    return res || bp || "—";
  })();
  const rootsText = [asText(vitals.sign), asText(lifestyle.religion_upbringing)].filter(Boolean).join(" · ") || "—";
  const vehicleText = asText(lifestyle.car) || "—";
  const occText = asText(lifestyle.profession) || "—";
  const householdText = asText(lifestyle.upbringing) || asText(vitals.lives_with_family) || "—";
  const eduText = [asText(lifestyle.education_status), asText(lifestyle.college), asText(lifestyle.field)]
    .filter(Boolean)
    .join(" · ");

  // Stamp tags assembled cleanly from real profile fields
  const stamps: Array<{ label: string; tone?: "flagged" | "accent" }> = [];
  if (asText(social.style)) stamps.push({ label: asText(social.style) });
  if (asText(mbti.type)) stamps.push({ label: asText(mbti.type), tone: "accent" });
  if (asText(veil.sister)) stamps.push({ label: `sister: ${asText(veil.sister)}`, tone: "accent" });
  if (asText(vitals.sexuality)) stamps.push({ label: asText(vitals.sexuality) });
  for (const trait of asList(veil.traits).slice(0, 3)) {
    stamps.push({ label: trait });
  }
  if (hasFlag(flags, "vitals.age_bracket")) {
    stamps.push({ label: "age/bracket mismatch", tone: "flagged" });
  }
  if (hasFlag(flags, "lifestyle.car") || hasFlag(flags, "lived.rhythm.commute")) {
    stamps.push({ label: "car / commute conflict", tone: "flagged" });
  }

  const ledgerItems: Array<{ label: string; value: string; path: string }> = [
    {
      label: "Home",
      value: [asText(home.dwelling), asText(home.lives_with), asText(home.neighborhood)].filter(Boolean).join(" · ") || "—",
      path: "lived.home",
    },
    {
      label: "Money",
      value: [asText(money.income_band), asText(money.debt), asText(money.split)].filter(Boolean).join(" · ") || "—",
      path: "lived.money",
    },
    {
      label: "Commute",
      value: asText(rhythm.commute) || "—",
      path: "lived.rhythm.commute",
    },
    {
      label: "Weekday",
      value: asText(rhythm.weekday) || "—",
      path: "lived.rhythm.weekday",
    },
    {
      label: "Weekend",
      value: asText(rhythm.weekend) || "—",
      path: "lived.rhythm.weekend",
    },
    {
      label: "Sleep",
      value: asText(rhythm.sleep) || "—",
      path: "lived.rhythm.sleep",
    },
    {
      label: "Habits",
      value: [asText(habits.drink), asText(habits.smoke), asText(habits.gym)].filter(Boolean).join(" · ") || "—",
      path: "lived.habits",
    },
    {
      label: "Presence",
      value: [asText(presence.height), asText(presence.hair_weekday), asText(presence.marks)].filter(Boolean).join(" · ") || "—",
      path: "lived.presence",
    },
    {
      label: "Voice",
      value: [asText(voice.accent), ...asList(voice.languages), asText(voice.texting)].filter(Boolean).join(" · ") || "—",
      path: "lived.voice",
    },
    {
      label: "Relationship",
      value: [asText(rel.status), asText(rel.note)].filter(Boolean).join(" — ") || "—",
      path: "lived.relationship",
    },
    {
      label: "Family life",
      value: [asText(famLife.closeness), asText(famLife.notes)].filter(Boolean).join(" · ") || "—",
      path: "lived.family_life",
    },
    {
      label: "Food",
      value: [asList(food.likes).join(", "), asText(food.avoids) ? `avoids: ${asText(food.avoids)}` : ""]
        .filter(Boolean)
        .join(" · ") || "—",
      path: "lived.food",
    },
    {
      label: "Media",
      value: [asText(media.music), asText(media.watch)].filter(Boolean).join(" · ") || "—",
      path: "lived.media",
    },
    {
      label: "Places",
      value: asList(places.list).join(", ") || "—",
      path: "lived.places",
    },
    {
      label: "Phone",
      value: [asText(phone.posting), asText(phone.privacy)].filter(Boolean).join(" · ") || "—",
      path: "lived.phone",
    },
    {
      label: "Pets",
      value: [asText(pets.status), asText(pets.detail)].filter(Boolean).join(" · ") || "—",
      path: "lived.pets",
    },
  ];

  const hasTuning = Object.keys(tuning).length > 0;
  const obsText = asText(layers.tertiary) || personality || "No margin observation recorded.";
  const historyPasses = analysisPasses(analysis);

  return (
    <article className="dossier-sheet">
      <header className="sheet-header">
        <div className="sheet-heading-group">
          <div className="sheet-kicker">
            Archival Intake · {reviewStatus}
            {priority ? ` · ${priority.toUpperCase()}` : ""}
          </div>
          <h1 className="sheet-title">
            Dossier No. {noText} — {name}
          </h1>
          <div className="sheet-signature-line">
            <PaperSignature name={name} />
            {trigger ? <span className="sheet-trigger">{trigger}</span> : null}
          </div>
        </div>
        <div className="sheet-stamps">
          <div className="stamp">
            DOB
            <br />
            {asText(vitals.birthday) || "—"}
          </div>
          <div className={flags.length ? "stamp needs-review" : "stamp clean"}>
            {flags.length ? `Needs Review (${flags.length})` : "Clean File"}
          </div>
        </div>
      </header>

      <section className="sheet-top-band">
        <div className="sheet-vitals-col">
          <div className="vitals-grid">
            <div className={hasFlag(flags, "vitals.age") ? "v-cell flagged" : "v-cell"}>
              <div className="v-label">Age / Cohort</div>
              <div className="v-value">{ageText}</div>
            </div>
            <div
              className={
                hasFlag(flags, "vitals.current_residence") || hasFlag(flags, "vitals.birthplace")
                  ? "v-cell flagged"
                  : "v-cell"
              }
            >
              <div className="v-label">Origin / Residence</div>
              <div className="v-value">{originText}</div>
            </div>
            <div className="v-cell">
              <div className="v-label">Sign / Roots</div>
              <div className="v-value">{rootsText}</div>
            </div>
            <div className={hasFlag(flags, "lifestyle.car") ? "v-cell flagged" : "v-cell"}>
              <div className="v-label">Vehicle</div>
              <div className="v-value">{vehicleText}</div>
            </div>
          </div>

          <div className="vitals-subrows">
            <div>
              <strong>OCCUPATION:</strong> {occText}
            </div>
            <div>
              <strong>HOUSEHOLD:</strong> {householdText}
            </div>
            {eduText ? (
              <div>
                <strong>EDUCATION:</strong> {eduText}
              </div>
            ) : null}
          </div>
        </div>

        <button
          type="button"
          className="hero-polaroid"
          onClick={onOpenLightbox}
          title="Open full contact sheet"
          aria-label={`Open full contact sheet for ${name}`}
        >
          {activePhoto && activeKind === "video" ? (
            <div className="polaroid-frame">
              <video src={activePhoto} muted playsInline preload="metadata" />
            </div>
          ) : activePhoto ? (
            <div className="polaroid-frame">
              <img src={activePhoto} alt={`${name} author plate`} loading="eager" decoding="async" fetchPriority="high" />
            </div>
          ) : (
            <div className="polaroid-frame missing">No author plate</div>
          )}
          <div className="polaroid-caption">
            <span>Exhibit A</span>
            <span>{photos?.author.length ?? 0} plates</span>
          </div>
        </button>
      </section>

      {photos?.author.length ? (
        <div className="contact-strip" aria-label="Author contact sheet">
          {photos.author.map((photo) => (
            <button
              type="button"
              key={photo.name}
              className={photo.url === activePhoto ? "contact-thumb active" : "contact-thumb"}
              onClick={() => onSelectPhoto(photo.url)}
              aria-label={`Select plate ${photo.name}`}
            >
              <div className="contact-thumb-inner">
                {photo.kind === "video" ? (
                  <video src={photo.url} muted playsInline preload="metadata" />
                ) : (
                  <img src={`${photo.url}?thumb=1`} alt="" loading="lazy" decoding="async" />
                )}
              </div>
            </button>
          ))}
          <button type="button" className="contact-expand-btn" onClick={onOpenLightbox} title="Open full contact sheet">
            Sheet ↗
          </button>
        </div>
      ) : null}

      {stamps.length ? (
        <div className="stamp-tags">
          {stamps.map((stamp, i) => (
            <span
              className={stamp.tone ? `trait-stamp ${stamp.tone}` : "trait-stamp"}
              key={`${stamp.label}-${i}`}
            >
              {stamp.label}
            </span>
          ))}
        </div>
      ) : null}

      <section className="narrative-band">
        <div>
          <h2 className="section-kicker">Narrative Background</h2>
          <div className="narrative-prose">
            {bg.length ? bg.map((p, i) => <p key={i}>{p}</p>) : <p>—</p>}
          </div>
        </div>
        <aside className="margin-obs">
          <p className="margin-obs-text">“{obsText}”</p>
          <div className="margin-obs-attr">— margin obs.</div>
        </aside>
      </section>

      {(asText(arc.problem) || asText(arc.want)) ? (
        <section className="tension-band">
          <div className="tension-col">
            <h2 className="section-kicker">Core Tension</h2>
            <p className="tension-quote">“{asText(arc.problem) || "—"}”</p>
          </div>
          <div className="tension-col">
            <h2 className="section-kicker">Unstated Want</h2>
            <p className="tension-quote">“{asText(arc.want) || "—"}”</p>
          </div>
        </section>
      ) : null}

      {sliders.length ? (
        <section className="spectrum-band">
          <div className="spectrum-head">
            <h2 className="section-kicker" style={{ margin: 0 }}>
              Psychometric Spectrum (Drag ink dots to preview)
            </h2>
            {hasTuning ? (
              <button type="button" className="spectrum-reset" onClick={() => setTuning({})}>
                reset baseline
              </button>
            ) : null}
          </div>
          <div className="spectrum-list">
            {sliders.map((slider) => (
              <div className="spectrum-row" key={slider.id}>
                <span>{slider.left}</span>
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={tuning[slider.id] ?? slider.baseline}
                  onChange={(event) =>
                    setTuning((curr) => ({ ...curr, [slider.id]: Number(event.target.value) }))
                  }
                  className="spectrum-slider"
                  aria-label={`${slider.left} to ${slider.right}`}
                />
                <span className="spectrum-pole-right">{slider.right}</span>
              </div>
            ))}
          </div>
          {withheld ? (
            <p className="spectrum-note">Desire measures withheld (under-21 gate or unauthored).</p>
          ) : null}
        </section>
      ) : null}

      {historyPasses.length ? (
        <section className="analysis-history-band" aria-label="Analysis history">
          <h2 className="section-kicker">Analysis History</h2>
          <p className="analysis-history-note">Read-only sidecar findings. Canon and review status stay unchanged.</p>
          <div className="analysis-history-grid">
            {historyPasses.map((pass, index) => (
              <div
                className={passFamilyMismatch(pass) ? "analysis-history-row mismatch" : "analysis-history-row"}
                key={`${pass.pass_id}-${index}`}
              >
                <span className="analysis-history-k">Pass</span>
                <span className="analysis-history-v">
                  {pass.pass_id} · {passFindingSummary(pass)}
                </span>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <section className="ledger-band">
        <h2 className="section-kicker">Lived Week Ledger</h2>
        <div className="ledger-grid">
          {ledgerItems.map((item) => (
            <div className={hasFlag(flags, item.path) ? "ledger-row flagged" : "ledger-row"} key={item.label}>
              <span className="ledger-k">{item.label}</span>
              <span className="ledger-v">{item.value}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="folds-band">
        <details className="paper-fold">
          <summary>
            <span>Social Circle & MBTI</span>
            <span>{asText(mbti.type) || `Circle ${asText(social.circle_size) || "—"}`}</span>
          </summary>
          <div className="fold-body">
            <div>
              <strong>Friends:</strong> {asList(social.friends).join(", ") || "—"}
            </div>
            <div>
              <strong>Acquaintances:</strong> {asList(social.acquaintances).join(", ") || "—"}
            </div>
            <div>
              <strong>Exes:</strong> {asList(social.exes).join(", ") || "—"}
            </div>
            {asText(mbti.inspiration) ? (
              <div>
                <strong>MBTI ({asText(mbti.type)}):</strong> {asText(mbti.inspiration)} — {asText(mbti.borrowed)}
                {asText(mbti.why) ? ` (${asText(mbti.why)})` : ""}
              </div>
            ) : null}
          </div>
        </details>

        <details className="paper-fold">
          <summary>
            <span>Veil Bond & Layers</span>
            <span>{asText(veil.role) || asText(veil.sister) || "—"}</span>
          </summary>
          <div className="fold-body">
            <div>
              <strong>Direction:</strong> {asText(veil.direction) || "—"}
            </div>
            <div>
              <strong>Character primary:</strong> {asText(layers.primary) || "—"}
            </div>
            <div>
              <strong>Sister primary:</strong> {asText(layers.sister_primary) || "—"}
            </div>
            <div>
              <strong>Sister tertiary:</strong> {asText(layers.sister_tertiary) || "—"}
            </div>
          </div>
        </details>

        <details className="paper-fold">
          <summary>
            <span>Desire, Health & Service</span>
            <span>
              {asText(desire.status) || "—"} · {asText(health.status) || "none"} · {asText(service.status) || "none"}
            </span>
          </summary>
          <div className="fold-body">
            <div>
              <strong>Desire:</strong>{" "}
              {asText(desire.status) === "withheld"
                ? "Withheld (age-gated)"
                : [
                    asText(desire.experience),
                    asList(desire.attracted_to).join(", "),
                    asList(desire.kinks).length ? `kinks: ${asList(desire.kinks).join(", ")}` : "",
                  ]
                    .filter(Boolean)
                    .join(" · ") || "—"}
            </div>
            <div>
              <strong>Health:</strong>{" "}
              {[asText(health.status), asList(health.conditions).join(", "), asText(health.notes)]
                .filter(Boolean)
                .join(" · ") || "none"}
            </div>
            <div>
              <strong>Service:</strong>{" "}
              {[asText(service.country), asText(service.years), asText(service.kind), asText(service.role), asText(service.note)]
                .filter(Boolean)
                .join(" · ") || "none"}
            </div>
          </div>
        </details>

        <details className="paper-fold">
          <summary>
            <span>Prompt Clauses & Raw JSON</span>
            <span>{slug}</span>
          </summary>
          <div className="fold-body">
            {asText(prompt.appearance) ? <pre className="fold-mono">{asText(prompt.appearance)}</pre> : null}
            {asText(prompt.body) ? <pre className="fold-mono">{asText(prompt.body)}</pre> : null}
            <pre className="fold-mono">{JSON.stringify(profile, null, 2)}</pre>
          </div>
        </details>
      </section>
    </article>
  );
}
