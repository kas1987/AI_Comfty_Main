import { useEffect, useState, type ReactNode } from "react";
import type { Flag } from "./types";

export type SectionDef = {
  title: string;
  path: string;
  icon: string;
};

const SEVERITY_ORDER = ["p0", "p1", "p2", "p3"] as const;

export function highestSeverity(flags: Flag[]): string {
  for (const sev of SEVERITY_ORDER) {
    if (flags.some((flag) => flag.severity === sev)) return sev;
  }
  return "";
}

export function sortFlags(flags: Flag[]): Flag[] {
  return [...flags].sort(
    (a, b) =>
      SEVERITY_ORDER.indexOf(a.severity as (typeof SEVERITY_ORDER)[number]) -
      SEVERITY_ORDER.indexOf(b.severity as (typeof SEVERITY_ORDER)[number]),
  );
}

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

function humanize(key: string): string {
  const spaced = key.replace(/_/g, " ").replace(/\./g, " · ");
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

function exactFlags(flags: Flag[], path: string): Flag[] {
  return flags.filter((flag) => flag.path === path);
}

function subFlags(flags: Flag[], prefix: string): Flag[] {
  return flags.filter((flag) => flag.path === prefix || flag.path.startsWith(`${prefix}.`));
}

function TagRow({ items, muted }: { items: string[]; muted?: boolean }) {
  if (!items.length) return <span className="m-empty">—</span>;
  return (
    <div className={muted ? "m-tags muted" : "m-tags"}>
      {items.map((item, i) => (
        <span className="m-tag" key={`${item}-${i}`}>
          {item}
        </span>
      ))}
    </div>
  );
}

function Meter({ label, value, max = 100 }: { label: string; value: number | null; max?: number }) {
  const pct = value === null || !Number.isFinite(value) ? 0 : Math.max(0, Math.min(100, (value / max) * 100));
  return (
    <div className="m-meter">
      <span className="m-meter-label">{label}</span>
      <span className="m-meter-track">
        <span className="m-meter-fill" style={{ width: `${pct}%` }} />
      </span>
      <span className="m-meter-val">{value === null ? "—" : value}</span>
    </div>
  );
}

function KvRow({
  label,
  value,
  flagSev,
}: {
  label: string;
  value: ReactNode;
  flagSev?: string;
}) {
  return (
    <div className={flagSev ? `m-kv flagged ${flagSev}` : "m-kv"}>
      <span className="m-k">
        {flagSev ? <span className={`m-dot ${flagSev}`} aria-hidden="true" /> : null}
        {label}
      </span>
      <div className="m-v">{value}</div>
    </div>
  );
}

function FlagDigest({
  flags,
  onExpand,
  maxVisible = 2,
}: {
  flags: Flag[];
  onExpand: () => void;
  maxVisible?: number;
}) {
  if (!flags.length) return null;
  const sorted = sortFlags(flags);
  const shown = sorted.slice(0, maxVisible);
  const remaining = sorted.length - shown.length;
  return (
    <div className="m-flag-digest">
      {shown.map((flag) => (
        <button
          type="button"
          className={`m-flag-line ${flag.severity}`}
          key={`${flag.path}-${flag.reason}`}
          onClick={onExpand}
          title="Click to open full detail review"
        >
          <span className={`m-sev ${flag.severity}`}>{flag.severity.toUpperCase()}</span>
          <span className="m-flag-text">{flag.reason}</span>
        </button>
      ))}
      {remaining > 0 ? (
        <button type="button" className="m-more-btn" onClick={onExpand}>
          +{remaining} more flag{remaining === 1 ? "" : "s"} · Flip to review
        </button>
      ) : null}
    </div>
  );
}

function isDenseSection(path: string, value: unknown): boolean {
  if (path === "lived") return true;
  if (path === "background" && asList(value).join(" ").length > 360) return true;
  if (path === "desire" || path === "lifestyle") return true;
  return false;
}

export function CardSummary({
  section,
  value,
  flags,
  onExpand,
}: {
  section: SectionDef;
  value: unknown;
  flags: Flag[];
  onExpand: () => void;
}) {
  const path = section.path;
  const body = (() => {
    switch (path) {
      case "background": {
        const paras = asList(value);
        if (!paras.length) return <span className="m-empty">No background notes.</span>;
        const isLong = paras.join(" ").length > 360 || paras.length > 2;
        return (
          <div className="m-stack">
            <div className={isLong ? "m-prose clamped-tall" : "m-prose"}>
              {paras.map((p, i) => (
                <p key={i}>{p}</p>
              ))}
            </div>
            {isLong ? (
              <button className="m-flip-cta subtle" onClick={onExpand}>
                <span>Read full background</span>
                <span aria-hidden="true">↗</span>
              </button>
            ) : null}
          </div>
        );
      }

      case "personality": {
        const text = asText(value);
        return <p className="m-quote">{text || "—"}</p>;
      }

      case "personality_layers": {
        const d = asObj(value);
        return (
          <div className="m-stack">
            <div className="m-subblock">
              <span className="m-k">Character</span>
              <p className="m-line strong">{asText(d.primary) || "—"}</p>
              {asText(d.tertiary) ? <p className="m-line muted">{asText(d.tertiary)}</p> : null}
            </div>
            <div className="m-subblock">
              <span className="m-k">Veil sister</span>
              <p className="m-line strong">{asText(d.sister_primary) || "—"}</p>
              {asText(d.sister_tertiary) ? <p className="m-line muted">{asText(d.sister_tertiary)}</p> : null}
            </div>
          </div>
        );
      }

      case "vitals": {
        const d = asObj(value);
        const ageNum = typeof d.age_years === "number" ? d.age_years : null;
        const age = ageNum !== null ? String(ageNum) : asText(d.age_years);
        const bracket = asText(d.age_bracket);
        const sign = asText(d.sign);
        const bday = asText(d.birthday);
        const birthplace = asText(d.birthplace);
        const residence = asText(d.current_residence);
        const family = asList(d.family_members);
        const famDist = asText(d.lives_with_family);
        const sexuality = asText(d.sexuality);
        const sexNote = asText(d.sexuality_note);

        const bracketMismatch =
          exactFlags(flags, "vitals.age_bracket").length > 0 ||
          (ageNum !== null && ageNum < 20 && bracket.toLowerCase().includes("20"));

        const placeLine =
          birthplace && residence && birthplace !== residence
            ? `${residence} (from ${birthplace})`
            : residence || birthplace || "—";

        const familyLine = family.length
          ? `${family.join(", ")}${famDist ? ` · ${famDist}` : ""}`
          : famDist || "—";

        return (
          <div className="m-stack">
            <div className="m-headline-row wrap">
              {age ? <span className="m-big-stat">{age}</span> : null}
              <div className="m-meta-pills">
                {bracket ? (
                  <span className={bracketMismatch ? "m-tag warn" : "m-tag subtle"}>
                    {bracket}
                  </span>
                ) : null}
                {sign ? <span className="m-tag accent">{humanize(sign)}</span> : null}
                {sexuality ? <span className="m-tag">{humanize(sexuality)}</span> : null}
                {bday ? <span className="m-tag subtle">{bday}</span> : null}
              </div>
            </div>
            <div className="m-kvs">
              <KvRow
                label="Location"
                value={placeLine}
                flagSev={highestSeverity([...exactFlags(flags, "vitals.current_residence"), ...exactFlags(flags, "vitals.birthplace")])}
              />
              <KvRow
                label="Family"
                value={familyLine}
                flagSev={highestSeverity(exactFlags(flags, "vitals.family_members"))}
              />
              {sexNote ? (
                <KvRow label="Note" value={<span className="m-line muted">{sexNote}</span>} />
              ) : null}
            </div>
          </div>
        );
      }

      case "veil_bond": {
        const d = asObj(value);
        const sister = asText(d.sister);
        const role = asText(d.role);
        const status = asText(d.status);
        const direction = asText(d.direction);
        const traits = asList(d.traits);
        return (
          <div className="m-stack">
            <div className="m-headline-row wrap">
              <span className="m-lead">{role || "Unassigned"}</span>
              {sister ? <span className="m-tag accent">{humanize(sister)}</span> : null}
              {status && status !== "assigned" ? <span className="m-tag subtle">{status}</span> : null}
            </div>
            {direction ? <p className="m-line muted">{direction}</p> : null}
            <TagRow items={traits} />
          </div>
        );
      }

      case "social": {
        const d = asObj(value);
        const style = asText(d.style);
        const circle = asText(d.circle_size);
        const extra = typeof d.extraversion === "number" ? d.extraversion : null;
        const friends = asList(d.friends);
        const acq = asList(d.acquaintances);
        const exes = asList(d.exes);
        return (
          <div className="m-stack">
            <div className="m-headline-row wrap">
              {style ? <span className="m-tag accent">{humanize(style)}</span> : null}
              {circle ? <span className="m-tag subtle">Circle of {circle}</span> : null}
            </div>
            <Meter label="Extraversion" value={extra} />
            <div className="m-kvs">
              <KvRow label="Friends" value={<TagRow items={friends} />} flagSev={highestSeverity(exactFlags(flags, "social.friends"))} />
              {acq.length ? (
                <KvRow label="Orbit" value={<TagRow items={acq} muted />} />
              ) : null}
              {exes.length ? (
                <KvRow label="Exes" value={<TagRow items={exes} muted />} />
              ) : null}
            </div>
          </div>
        );
      }

      case "desire": {
        const d = asObj(value);
        const status = asText(d.status);
        const exp = asText(d.experience);
        const m = asObj(d.measures);
        const attracted = asList(d.attracted_to);
        const ons = asList(d.turn_ons);
        const offs = asList(d.turn_offs);
        const kinks = asList(d.kinks);

        if (status === "withheld") {
          return (
            <div className="m-stack">
              <div className="m-headline-row">
                <span className="m-tag subtle">Withheld</span>
                <span className="m-line muted">Age-gated or intentionally blank.</span>
              </div>
            </div>
          );
        }

        return (
          <div className="m-stack">
            <div className="m-headline-row wrap">
              {status ? <span className="m-tag accent">{humanize(status)}</span> : null}
              {exp ? <span className="m-tag subtle">{humanize(exp)}</span> : null}
            </div>
            <div className="m-kvs">
              {attracted.length ? <KvRow label="Attracted to" value={<TagRow items={attracted} />} /> : null}
              {ons.length ? <KvRow label="Turn-ons" value={<TagRow items={ons} />} /> : null}
              {offs.length ? <KvRow label="Turn-offs" value={<TagRow items={offs} muted />} /> : null}
              {kinks.length ? <KvRow label="Kinks" value={<TagRow items={kinks} />} /> : null}
            </div>
            {Object.keys(m).length ? (
              <div className="m-meters">
                {(["dominance", "novelty", "romance", "exhibition", "intensity"] as const).map((key) => (
                  <Meter
                    key={key}
                    label={humanize(key)}
                    value={typeof m[key] === "number" ? (m[key] as number) : null}
                  />
                ))}
              </div>
            ) : null}
          </div>
        );
      }

      case "lifestyle": {
        const d = asObj(value);
        const prof = asText(d.profession);
        const cls = asText(d.class);
        const edu = [asText(d.education_status), asText(d.college), asText(d.field)].filter(Boolean).join(" · ");
        const upbringing = asText(d.upbringing);
        const religion = asText(d.religion_upbringing);
        const car = asText(d.car);
        const daily = asText(d.daily_life);
        const past = asList(d.past_jobs);
        const clothes = asList(d.clothes);
        return (
          <div className="m-stack">
            <div className="m-headline-row wrap">
              <span className="m-lead">{prof || "—"}</span>
              {cls ? <span className="m-tag subtle">{humanize(cls)} class</span> : null}
            </div>
            <div className="m-kvs">
              {upbringing ? <KvRow label="Upbringing" value={upbringing} flagSev={highestSeverity(exactFlags(flags, "lifestyle.upbringing"))} /> : null}
              {religion ? <KvRow label="Religion" value={religion} /> : null}
              {edu ? <KvRow label="Education" value={edu} /> : null}
              {daily ? <KvRow label="Daily" value={daily} /> : null}
              {car ? <KvRow label="Car" value={car} flagSev={highestSeverity(exactFlags(flags, "lifestyle.car"))} /> : null}
              {clothes.length ? <KvRow label="Style" value={<TagRow items={clothes} muted />} /> : null}
              {past.length ? <KvRow label="Past jobs" value={<TagRow items={past} muted />} /> : null}
            </div>
          </div>
        );
      }

      case "lived": {
        const d = asObj(value);
        const home = asObj(d.home);
        const arc = asObj(d.arc);
        const money = asObj(d.money);
        const rel = asObj(d.relationship);
        const voice = asObj(d.voice);
        const rhythm = asObj(d.rhythm);
        const habits = asObj(d.habits);
        const presence = asObj(d.presence);
        const groupCount = Object.keys(d).length;

        const homeLine = [asText(home.dwelling), asText(home.lives_with), asText(home.neighborhood)]
          .filter(Boolean)
          .join(" · ");
        const moneyLine = [asText(money.income_band), asText(money.debt)].filter(Boolean).join(" · ");
        const voiceLine = [asText(voice.accent), ...asList(voice.languages)].filter(Boolean).join(" · ");
        const presenceLine = [asText(presence.height), asText(presence.hair_weekday)].filter(Boolean).join(" · ");
        const habitLine = [asText(habits.drink), asText(habits.smoke), asText(habits.gym)].filter(Boolean).join(" · ");

        return (
          <div className="m-stack">
            <div className="m-bento">
              <div className="m-tile">
                <span className="m-k">Home</span>
                <span className="m-tile-v">{homeLine || "—"}</span>
              </div>
              <div className="m-tile">
                <span className="m-k">Relationship</span>
                <span className="m-tile-v">{asText(rel.status) || "—"}</span>
              </div>
              <div className="m-tile">
                <span className="m-k">Money</span>
                <span className="m-tile-v">{moneyLine || "—"}</span>
              </div>
              <div className="m-tile">
                <span className="m-k">Voice</span>
                <span className="m-tile-v">{voiceLine || "—"}</span>
              </div>
            </div>
            <div className="m-kvs">
              {asText(arc.problem) ? <KvRow label="Tension" value={asText(arc.problem)} /> : null}
              {asText(arc.want) ? <KvRow label="Want" value={asText(arc.want)} /> : null}
              {asText(rhythm.commute) ? (
                <KvRow label="Commute" value={asText(rhythm.commute)} flagSev={highestSeverity(exactFlags(flags, "lived.rhythm.commute"))} />
              ) : null}
              {asText(rhythm.weekday) ? <KvRow label="Weekday" value={asText(rhythm.weekday)} /> : null}
              {habitLine ? (
                <KvRow
                  label="Habits"
                  value={habitLine}
                  flagSev={highestSeverity(subFlags(flags, "lived.habits"))}
                />
              ) : null}
              {presenceLine ? <KvRow label="Presence" value={presenceLine} /> : null}
            </div>
            <button className="m-flip-cta" onClick={onExpand}>
              <span>Open full dossier · {groupCount} groups</span>
              <span aria-hidden="true">↗</span>
            </button>
          </div>
        );
      }

      case "mbti": {
        const d = asObj(value);
        const type = asText(d.type);
        const insp = asText(d.inspiration);
        const borrowed = asText(d.borrowed);
        const why = asText(d.why);
        return (
          <div className="m-stack">
            <div className="m-headline-row wrap">
              {type ? <span className="m-type-badge">{type}</span> : null}
              {insp ? <span className="m-lead">{insp}</span> : null}
            </div>
            {borrowed ? <p className="m-line muted">{borrowed}</p> : null}
            {why ? <p className="m-line">{why}</p> : null}
          </div>
        );
      }

      case "health": {
        const d = asObj(value);
        const status = asText(d.status);
        const conditions = asList(d.conditions);
        const notes = asText(d.notes);
        return (
          <div className="m-stack">
            <div className="m-headline-row wrap">
              <span className={status === "none" ? "m-tag subtle" : "m-tag accent"}>{status || "none"}</span>
            </div>
            {conditions.length ? <TagRow items={conditions} /> : null}
            {notes ? <p className="m-line muted">{notes}</p> : null}
          </div>
        );
      }

      case "service": {
        const d = asObj(value);
        const status = asText(d.status);
        const country = asText(d.country);
        const years = asText(d.years);
        const kind = asText(d.kind);
        const role = asText(d.role);
        const note = asText(d.note);
        if (status === "none" && !country && !kind) {
          return (
            <div className="m-stack">
              <span className="m-tag subtle">None</span>
            </div>
          );
        }
        return (
          <div className="m-stack">
            <div className="m-headline-row wrap">
              {country ? <span className="m-tag accent">{country}</span> : null}
              {years ? <span className="m-tag subtle">{years}</span> : null}
            </div>
            <p className="m-line strong">{[kind, role].filter(Boolean).join(" · ") || "—"}</p>
            {note ? <p className="m-line muted">{note}</p> : null}
          </div>
        );
      }

      case "prompt_clauses": {
        const d = asObj(value);
        return (
          <div className="m-stack">
            {asText(d.appearance) ? (
              <div className="m-subblock">
                <span className="m-k">Appearance</span>
                <p className="m-mono-block">{asText(d.appearance)}</p>
              </div>
            ) : null}
            {asText(d.body) ? (
              <div className="m-subblock">
                <span className="m-k">Body</span>
                <p className="m-mono-block">{asText(d.body)}</p>
              </div>
            ) : null}
          </div>
        );
      }

      default:
        return <p className="m-line">{asText(value) || "—"}</p>;
    }
  })();

  const dense = isDenseSection(path, value) && path !== "lived" && path !== "background";

  return (
    <div className="m-summary">
      {body}
      <FlagDigest flags={flags} onExpand={onExpand} maxVisible={flags.length > 2 ? 2 : 2} />
      {dense && !flags.length ? (
        <button className="m-flip-cta subtle" onClick={onExpand}>
          <span>Flip for full detail</span>
          <span aria-hidden="true">↗</span>
        </button>
      ) : null}
    </div>
  );
}

/* ==========================================================================
   Pop-out detailed review modal ("card flip" expanded view)
   ========================================================================== */

function Callouts({ flags }: { flags: Flag[] }) {
  if (!flags.length) return null;
  return (
    <div className="callouts">
      {flags.map((flag) => (
        <span className={`chip ${flag.severity}`} key={`${flag.path}-${flag.reason}`}>
          <strong>{flag.severity.toUpperCase()}</strong> {flag.reason}
        </span>
      ))}
    </div>
  );
}

function renderDetailedValue(value: unknown, path: string, flags: Flag[]): ReactNode {
  const own = exactFlags(flags, path);
  const sev = highestSeverity(own);
  const mark = sev ? `hit ${sev}` : "";

  if (Array.isArray(value)) {
    if (!value.length) {
      return (
        <div className={`detail-val ${mark}`}>
          <span className="m-empty">—</span>
          <Callouts flags={own} />
        </div>
      );
    }
    const allShort = value.every((item) => typeof item !== "object" && String(item).length < 48);
    return (
      <div className={`detail-val ${mark}`}>
        {allShort ? (
          <TagRow items={value.map((item) => String(item))} />
        ) : (
          <div className="m-prose">
            {value.map((item, i) => (
              <p key={`${path}-${i}`}>{String(item)}</p>
            ))}
          </div>
        )}
        <Callouts flags={own} />
      </div>
    );
  }

  if (value && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    if (!entries.length) {
      return (
        <div className={`detail-val ${mark}`}>
          <span className="m-empty">—</span>
          <Callouts flags={own} />
        </div>
      );
    }
    return (
      <div className={`detail-nested ${mark}`}>
        <Callouts flags={own} />
        {entries.map(([k, v]) => {
          const childPath = path ? `${path}.${k}` : k;
          return (
            <div className="detail-row" key={childPath}>
              <span className="detail-key">{humanize(k)}</span>
              {renderDetailedValue(v, childPath, flags)}
            </div>
          );
        })}
      </div>
    );
  }

  const text = value === null || value === undefined || value === "" ? "" : String(value);
  return (
    <div className={`detail-val ${mark}`}>
      {text ? <span>{text}</span> : <span className="m-empty">—</span>}
      <Callouts flags={own} />
    </div>
  );
}

const LIVED_GROUPS: Array<{ id: string; label: string; keys: string[] }> = [
  { id: "all", label: "All", keys: [] },
  { id: "arc", label: "Arc & Voice", keys: ["arc", "voice", "presence", "relationship"] },
  { id: "life", label: "Home & Money", keys: ["home", "money", "family_life", "pets"] },
  { id: "rhythm", label: "Rhythm & Habits", keys: ["rhythm", "habits", "phone"] },
  { id: "taste", label: "Taste & Places", keys: ["food", "media", "places"] },
];

export function DetailModal({
  section,
  profileName,
  value,
  flags,
  onClose,
  onPrev,
  onNext,
  canNav,
}: {
  section: SectionDef;
  profileName: string;
  value: unknown;
  flags: Flag[];
  onClose: () => void;
  onPrev: () => void;
  onNext: () => void;
  canNav: boolean;
}) {
  const [mode, setMode] = useState<"formatted" | "raw">("formatted");
  const [group, setGroup] = useState<string>("all");

  useEffect(() => {
    setGroup("all");
  }, [section.path]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      } else if (event.key === "ArrowLeft" && canNav) {
        event.preventDefault();
        onPrev();
      } else if (event.key === "ArrowRight" && canNav) {
        event.preventDefault();
        onNext();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose, onPrev, onNext, canNav]);

  const sectionFlags = sortFlags(subFlags(flags, section.path));
  const topSev = highestSeverity(sectionFlags);
  const obj = asObj(value);
  const isLived = section.path === "lived";

  const filteredEntries = (() => {
    if (!isLived || group === "all" || group === "flags") {
      return Object.entries(obj);
    }
    const g = LIVED_GROUPS.find((item) => item.id === group);
    if (!g) return Object.entries(obj);
    return Object.entries(obj).filter(([k]) => g.keys.includes(k));
  })();

  return (
    <div className="modal-backdrop" onClick={onClose} role="dialog" aria-modal="true" aria-label={`${section.title} detail review`}>
      <div className="modal-card" onClick={(event) => event.stopPropagation()}>
        <header className="modal-header">
          <div className="modal-title-group">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
              <path d={section.icon} />
            </svg>
            <div className="modal-heading">
              <h2>{section.title}</h2>
              <span className="modal-sub">{profileName}</span>
            </div>
            {sectionFlags.length ? (
              <span className={`pill ${topSev}`}>{sectionFlags.length}</span>
            ) : (
              <span className="pill ok">clean</span>
            )}
          </div>
          <div className="modal-controls">
            <div className="segmented" role="tablist" aria-label="View format">
              <button
                className={mode === "formatted" ? "seg-btn active" : "seg-btn"}
                onClick={() => setMode("formatted")}
                role="tab"
                aria-selected={mode === "formatted"}
              >
                Review
              </button>
              <button
                className={mode === "raw" ? "seg-btn active" : "seg-btn"}
                onClick={() => setMode("raw")}
                role="tab"
                aria-selected={mode === "raw"}
              >
                JSON
              </button>
            </div>
            {canNav ? (
              <div className="modal-nav">
                <button className="icon-btn" onClick={onPrev} title="Previous card (←)" aria-label="Previous card">
                  ←
                </button>
                <button className="icon-btn" onClick={onNext} title="Next card (→)" aria-label="Next card">
                  →
                </button>
              </div>
            ) : null}
            <button className="icon-btn" onClick={onClose} title="Close (Esc)" aria-label="Close detail window">
              ×
            </button>
          </div>
        </header>

        {isLived && mode === "formatted" ? (
          <nav className="modal-subtabs" aria-label="Lived week groups">
            {LIVED_GROUPS.map((item) => (
              <button
                key={item.id}
                className={group === item.id ? "subtab active" : "subtab"}
                onClick={() => setGroup(item.id)}
              >
                {item.label}
              </button>
            ))}
            {sectionFlags.length ? (
              <button
                className={group === "flags" ? "subtab active flag" : "subtab flag"}
                onClick={() => setGroup("flags")}
              >
                Flags ({sectionFlags.length})
              </button>
            ) : null}
          </nav>
        ) : null}

        <div className="modal-body">
          {mode === "raw" ? (
            <pre className="modal-json">{JSON.stringify(value, null, 2)}</pre>
          ) : isLived && group === "flags" ? (
            <div className="modal-flags-list">
              {sectionFlags.map((flag) => (
                <div className={`detail-flag-row hit ${flag.severity}`} key={`${flag.path}-${flag.reason}`}>
                  <span className={`m-sev ${flag.severity}`}>{flag.severity.toUpperCase()}</span>
                  <div className="detail-flag-copy">
                    <span className="detail-flag-path">{flag.path}</span>
                    <span>{flag.reason}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : value && typeof value === "object" && !Array.isArray(value) ? (
            <div className="detail-grid">
              {filteredEntries.map(([k, v]) => {
                const childPath = `${section.path}.${k}`;
                const childFlags = subFlags(flags, childPath);
                const childSev = highestSeverity(childFlags);
                return (
                  <section className={childSev ? `detail-panel flagged ${childSev}` : "detail-panel"} key={childPath}>
                    <header className="detail-panel-head">
                      <h3>{humanize(k)}</h3>
                      {childFlags.length ? <span className={`pill ${childSev}`}>{childFlags.length}</span> : null}
                    </header>
                    {renderDetailedValue(v, childPath, flags)}
                  </section>
                );
              })}
            </div>
          ) : (
            <div className="detail-single">
              {renderDetailedValue(value, section.path, flags)}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
