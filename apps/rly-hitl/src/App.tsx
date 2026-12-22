import { useEffect, useMemo, useRef, useState } from "react";
import DossierSheet from "./DossierSheet";
import type { ProfilePayload, RosterItem } from "./types";

const BLUR_KEY = "rly-hitl-blurred";
const DESK_MODE_KEY = "rly-archival-desk-mode";
const DESK_MODES = ["dark", "slate", "warm"] as const;
type DeskMode = (typeof DESK_MODES)[number];

const MODE_LABELS: Record<DeskMode, string> = {
  dark: "Dark Shell",
  slate: "Slate Desk",
  warm: "Warm Mahogany",
};

function readDeskMode(): DeskMode {
  try {
    const stored = localStorage.getItem(DESK_MODE_KEY);
    if (stored === "dark" || stored === "slate" || stored === "warm") return stored;
  } catch {
    /* ignore */
  }
  return "dark";
}

function severityLabel(sev: string): string {
  if (sev === "p0") return "P0 · Audit";
  if (sev === "p1") return "P1 · Detail";
  if (sev === "p2") return "P2 · Seam";
  if (sev === "p3") return "P3 · Polish";
  return "OBS · Note";
}

export default function App() {
  const [roster, setRoster] = useState<RosterItem[]>([]);
  const [selected, setSelected] = useState<string>("phoenix");
  const [payload, setPayload] = useState<ProfilePayload | null>(null);
  const [query, setQuery] = useState("");
  const [priority, setPriority] = useState("all");
  const [error, setError] = useState("");
  const [deskMode, setDeskMode] = useState<DeskMode>(readDeskMode);
  const [blurred, setBlurred] = useState(() => {
    try {
      return localStorage.getItem(BLUR_KEY) !== "0";
    } catch {
      return true;
    }
  });
  const [rosterOpen, setRosterOpen] = useState(true);
  const [notesOpen, setNotesOpen] = useState(true);
  const [noteFilter, setNoteFilter] = useState<"all" | "p0" | "p1" | "saved">("all");
  const [notesText, setNotesText] = useState("");
  const [notesStatus, setNotesStatus] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [draft, setDraft] = useState("");
  const [draftTag, setDraftTag] = useState<"P0 · Audit" | "P1 · Detail" | "OBS · Note">("P0 · Audit");
  const [activePhoto, setActivePhoto] = useState<string | null>(null);
  const [lightboxOpen, setLightboxOpen] = useState(false);

  const profileCacheRef = useRef<Map<string, ProfilePayload>>(new Map());
  const canvasRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    fetch("/api/roster")
      .then((res) => {
        if (!res.ok) throw new Error("Roster API is not running");
        return res.json();
      })
      .then((items: RosterItem[]) => {
        setRoster(items);
        if (items.length && !items.some((item) => item.slug === selected)) {
          setSelected(items[0].slug);
        }
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!selected) return;
    const cached = profileCacheRef.current.get(selected);
    if (cached) setPayload(cached);
    let cancelled = false;
    fetch(`/api/profiles/${selected}`)
      .then((res) => {
        if (!res.ok) throw new Error(`Could not load ${selected}`);
        return res.json();
      })
      .then((data: ProfilePayload) => {
        profileCacheRef.current.set(selected, data);
        if (!cancelled) {
          setPayload(data);
          canvasRef.current?.scrollTo({ top: 0 });
        }
      })
      .catch((err: Error) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [selected]);

  useEffect(() => {
    if (!selected) return;
    setNotesStatus("idle");
    fetch(`/api/notes/${selected}`)
      .then((res) => (res.ok ? res.text() : ""))
      .then((text) => setNotesText(text))
      .catch(() => setNotesStatus("error"));
  }, [selected]);

  useEffect(() => {
    const photos = payload?.photos;
    const firstImg = photos?.author.find((p) => p.kind === "image");
    setActivePhoto(firstImg?.url ?? photos?.author[0]?.url ?? null);
  }, [payload?.photos]);

  useEffect(() => {
    document.body.classList.toggle("blurred", blurred);
    try {
      localStorage.setItem(BLUR_KEY, blurred ? "1" : "0");
    } catch {
      /* ignore */
    }
  }, [blurred]);

  useEffect(() => {
    try {
      localStorage.setItem(DESK_MODE_KEY, deskMode);
    } catch {
      /* ignore */
    }
  }, [deskMode]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      const typing =
        target &&
        (target.tagName === "TEXTAREA" || target.tagName === "INPUT" || target.tagName === "SELECT");
      if (event.key === "Escape" && lightboxOpen) {
        event.preventDefault();
        setLightboxOpen(false);
        return;
      }
      if (!typing && (event.key === "b" || event.key === "B")) {
        event.preventDefault();
        setBlurred((v) => !v);
      }
      if (event.ctrlKey && event.key === "`") {
        event.preventDefault();
        setNotesOpen((v) => !v);
      }
      if (!typing && event.key === "[") {
        event.preventDefault();
        setRosterOpen((v) => !v);
      }
      if (!typing && event.key === "]") {
        event.preventDefault();
        setNotesOpen((v) => !v);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [lightboxOpen]);

  const visibleRoster = useMemo(() => {
    const q = query.trim().toLowerCase();
    return roster.filter((item) => {
      const hay = `${item.name} ${item.slug} ${item.residence}`.toLowerCase();
      return hay.includes(q) && (priority === "all" || item.priority === priority);
    });
  }, [roster, query, priority]);

  const selectedIndex = useMemo(() => {
    const idx = roster.findIndex((item) => item.slug === selected);
    return idx >= 0 ? idx + 1 : 1;
  }, [roster, selected]);

  const flags = payload?.flags ?? [];
  const savedLines = useMemo(
    () =>
      notesText
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean),
    [notesText],
  );

  const visibleFlags = useMemo(() => {
    const order: Record<string, number> = { p0: 0, p1: 1, p2: 2, p3: 3 };
    const sorted = [...flags].sort((a, b) => (order[a.severity] ?? 9) - (order[b.severity] ?? 9));
    if (noteFilter === "saved") return [];
    if (noteFilter === "all") return sorted;
    return sorted.filter((f) => f.severity === noteFilter);
  }, [flags, noteFilter]);

  function pinNote() {
    const line = draft.trim();
    if (!line || !selected) return;
    const entry = `[${draftTag}] ${line}`;
    const next = notesText.trim() ? `${notesText.trimEnd()}\n${entry}\n` : `${entry}\n`;
    setNotesText(next);
    setDraft("");
    setNotesStatus("saving");
    fetch(`/api/notes/${selected}`, {
      method: "PUT",
      headers: { "Content-Type": "text/plain; charset=utf-8" },
      body: next,
    })
      .then((res) => {
        if (!res.ok) throw new Error("save failed");
        setNotesStatus("saved");
      })
      .catch(() => setNotesStatus("error"));
  }

  function cycleDeskMode() {
    const i = DESK_MODES.indexOf(deskMode);
    setDeskMode(DESK_MODES[(i + 1) % DESK_MODES.length]);
  }

  const bodyClass = [
    "desk-body",
    rosterOpen ? "" : "roster-collapsed",
    notesOpen ? "" : "notes-collapsed",
  ]
    .filter(Boolean)
    .join(" ");

  const activeKind = payload?.photos?.author.find((p) => p.url === activePhoto)?.kind ?? "image";

  return (
    <div className="desk-app" data-desk={deskMode}>
      <header className="desk-topbar">
        <div className="topbar-brand">
          <span className="brand-dot" aria-hidden="true" />
          <span className="brand-title">Archival Desk</span>
          <span className="brand-tag">HITL / RLY Roster</span>
        </div>
        <div className="topbar-actions">
          <button type="button" className="desk-pill-btn" onClick={cycleDeskMode} title="Switch desk shell">
            <span className="desk-mode-dot" aria-hidden="true" />
            <span>Desk: {MODE_LABELS[deskMode]}</span>
          </button>
          <button
            type="button"
            className={blurred ? "desk-pill-btn is-blurred" : "desk-pill-btn"}
            onClick={() => setBlurred((v) => !v)}
            title="Toggle image blur (B)"
          >
            {blurred ? "Blurred (B)" : "Visible (B)"}
          </button>
          <button
            type="button"
            className={rosterOpen ? "desk-pill-btn active" : "desk-pill-btn"}
            onClick={() => setRosterOpen((v) => !v)}
            title="Toggle roster ([)"
          >
            Roster
          </button>
          <button
            type="button"
            className={notesOpen ? "desk-pill-btn active" : "desk-pill-btn"}
            onClick={() => setNotesOpen((v) => !v)}
            title="Toggle field notes (])"
          >
            Notes ({flags.length + savedLines.length})
          </button>
        </div>
      </header>

      <div className={bodyClass}>
        {rosterOpen ? (
          <aside className="roster-pane">
            <div className="pane-head">
              <span className="pane-label">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
                  <circle cx="12" cy="12" r="9" />
                  <path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" />
                </svg>
                Subject Roster
              </span>
              <span className="pane-count">{String(visibleRoster.length).padStart(2, "0")}</span>
            </div>
            <div className="roster-controls">
              <input
                className="desk-input"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search name, slug, city…"
              />
              <select
                className="desk-select"
                value={priority}
                onChange={(event) => setPriority(event.target.value)}
              >
                <option value="all">All priorities</option>
                <option value="p0">P0 · Audit contradictions</option>
                <option value="p1">P1 · Thin cards</option>
                <option value="p2">P2 · Template seams</option>
                <option value="p3">P3 · Polish</option>
              </select>
            </div>
            <nav className="roster-list" aria-label="Character roster">
              {visibleRoster.map((item, i) => {
                const city = item.residence || (item.thumbnail ? "—" : "NO PLATE");
                return (
                  <button
                    type="button"
                    key={item.slug}
                    className={item.slug === selected ? "subject-row active" : "subject-row"}
                    onClick={() => setSelected(item.slug)}
                  >
                    <div className={item.thumbnail ? "subject-thumb" : "subject-thumb missing"}>
                      {item.thumbnail ? (
                        <img src={item.thumbnail} alt="" loading="lazy" decoding="async" />
                      ) : (
                        <span>N/A</span>
                      )}
                    </div>
                    <div className="subject-copy">
                      <span className="subject-name">{item.name}</span>
                      <span className="subject-meta">
                        No. {String(i + 1).padStart(3, "0")} · {city}
                      </span>
                    </div>
                    {item.flag_count > 0 ? (
                      <span className={`subject-flag ${item.priority}`}>
                        {item.flag_count}
                      </span>
                    ) : null}
                  </button>
                );
              })}
            </nav>
          </aside>
        ) : null}

        <main className="desk-canvas" ref={canvasRef}>
          {error ? <p className="dossier-error">{error} — start the Rust API on :8788.</p> : null}
          {payload?.profile ? (
            <DossierSheet
              dossierNumber={selectedIndex}
              profile={payload.profile}
              flags={flags}
              priority={payload.priority}
              photos={payload.photos}
              analysis={payload.analysis}
              activePhoto={activePhoto}
              onSelectPhoto={setActivePhoto}
              onOpenLightbox={() => setLightboxOpen(true)}
            />
          ) : (
            <p className="notes-empty">Select a subject from the roster to open their dossier.</p>
          )}
        </main>

        {notesOpen ? (
          <aside className="notes-pane">
            <div className="pane-head">
              <span className="pane-label">Pinned Field Notes</span>
              <span className="pane-count">{String(flags.length + savedLines.length).padStart(2, "0")}</span>
            </div>
            <div className="notes-filters">
              {(["all", "p0", "p1", "saved"] as const).map((key) => (
                <button
                  type="button"
                  key={key}
                  className={noteFilter === key ? "n-filter active" : "n-filter"}
                  onClick={() => setNoteFilter(key)}
                >
                  {key === "saved" ? `Notes (${savedLines.length})` : key.toUpperCase()}
                </button>
              ))}
            </div>
            <div className="notes-scroll">
              {noteFilter === "all" || noteFilter === "saved"
                ? savedLines.map((line, i) => (
                    <article
                      className={i % 2 === 0 ? "index-card tilt-l" : "index-card tilt-r"}
                      key={`note-${i}-${line}`}
                    >
                      <div className="ic-head">
                        <span className="ic-badge note">Saved Note</span>
                        <span className="ic-path">hitl_notes</span>
                      </div>
                      <p className="ic-body">{line}</p>
                    </article>
                  ))
                : null}

              {visibleFlags.map((flag, i) => (
                <article
                  className={(i + savedLines.length) % 2 === 0 ? "index-card tilt-r" : "index-card tilt-l"}
                  key={`${flag.path}-${flag.reason}-${i}`}
                >
                  <div className="ic-head">
                    <span className={`ic-badge ${flag.severity}`}>{severityLabel(flag.severity)}</span>
                    <span className="ic-path" title={flag.path}>
                      {flag.path.replace(/^lived\./, "")}
                    </span>
                  </div>
                  <p className="ic-body">{flag.reason}</p>
                </article>
              ))}

              {!visibleFlags.length && (noteFilter !== "all" && noteFilter !== "saved" ? true : !savedLines.length) ? (
                <p className="notes-empty">No pinned field notes match this filter.</p>
              ) : null}
            </div>

            <div className="pin-composer">
              <div className="pin-head">
                <span>Pin a New Note</span>
                <span className="pin-status">
                  {notesStatus === "saving"
                    ? "saving…"
                    : notesStatus === "saved"
                      ? "saved to disk"
                      : notesStatus === "error"
                        ? "save failed"
                        : `${selected}.txt`}
                </span>
              </div>
              <textarea
                className="pin-textarea"
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={(event) => {
                  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
                    event.preventDefault();
                    pinNote();
                  }
                }}
                placeholder="Write a quick contradiction or world-building note…"
              />
              <div className="pin-actions">
                <select
                  className="desk-select pin-select"
                  value={draftTag}
                  onChange={(event) =>
                    setDraftTag(event.target.value as "P0 · Audit" | "P1 · Detail" | "OBS · Note")
                  }
                >
                  <option value="P0 · Audit">P0 · Audit</option>
                  <option value="P1 · Detail">P1 · Detail</option>
                  <option value="OBS · Note">OBS · Note</option>
                </select>
                <button type="button" className="pin-btn" onClick={pinNote}>
                  + Pin Note
                </button>
              </div>
            </div>
          </aside>
        ) : null}
      </div>

      {lightboxOpen && payload?.photos ? (
        <div
          className="lightbox-backdrop"
          onClick={() => setLightboxOpen(false)}
          role="dialog"
          aria-modal="true"
          aria-label="Full contact sheet"
        >
          <div className="lightbox-head" onClick={(e) => e.stopPropagation()}>
            <span className="lightbox-title">
              Contact Sheet — {String(payload.profile.name ?? selected)} ({payload.photos.author.length} plates)
            </span>
            <button type="button" className="desk-pill-btn" onClick={() => setLightboxOpen(false)}>
              Close (Esc)
            </button>
          </div>
          <div className="lightbox-body" onClick={(e) => e.stopPropagation()}>
            <div className="lightbox-hero">
              {activePhoto && activeKind === "video" ? (
                <video src={activePhoto} controls muted playsInline />
              ) : activePhoto ? (
                <img src={activePhoto} alt="" />
              ) : null}
            </div>
            <div className="lightbox-grid">
              {payload.photos.author.map((photo) => (
                <button
                  type="button"
                  key={photo.name}
                  className={photo.url === activePhoto ? "lightbox-tile active" : "lightbox-tile"}
                  onClick={() => setActivePhoto(photo.url)}
                >
                  {photo.kind === "video" ? (
                    <video src={photo.url} muted playsInline preload="metadata" />
                  ) : (
                    <img src={`${photo.url}?thumb=1`} alt="" loading="lazy" decoding="async" />
                  )}
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
