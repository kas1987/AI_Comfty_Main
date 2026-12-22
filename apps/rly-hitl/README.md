# RLY HITL profile viewer

Local Vite + React UI with a Rust API. It reads the live hub profiles in
`docs/rly/profiles/` and highlights fields that still need a human lived-in
pass. Roster thumbnails and profile photos come from the author plates in
`Models\loras\Krea2\characters\RLY_Thot\{Name}\author\`. LoRA preview
images are not used. Some author files named `.jpg` are PNG stills or MP4
clips; the viewer serves the real type. Thumbnails use the first still.

When a sidecar exists at `docs/rly/analysis/characters/{slug}.json`, the
dossier shows a compact read-only Analysis History block: pass ids,
still-pass final direction, population bust action and cup, and family
match. A missing sidecar is omitted. The viewer never writes analysis
files.

## Start

From `D:\.000_CUI\apps\rly-hitl`:

```text
npm install
npm run server
```

In a second terminal:

```text
npm run dev
```

Open http://127.0.0.1:5174

The API listens on http://127.0.0.1:8788. After `npm run build`, `npm run server`
also serves the built UI from that same port.

Or run `.00_Starter_BATs\Start_RLY_HITL_Viewer.ps1`.

## What the highlights mean

| Mark | Meaning |
|---|---|
| P0 | Contradiction, under-21 gate, or named review risk |
| P1 | Thin lived card: vague home, generic places, roster thin list |
| P2 | Template seam: default texting, height, radio, weekend, sleep |
| P3 | Polish: pasted appearance clause, unnamed family |

Flags are computed from the current profile JSON. They are a review aid.
They do not change `review_status`. Profile fields and `review_status`
stay read-only in this app.

## Blur and notes

Images start blurred, matching the Atlas review apps. Toggle with the
**BLURRED** button or `B`.

Open the bottom notes panel with **NOTES** or `Ctrl+\``. Notes save to
`docs/rly/hitl_notes/{slug}.txt`. That notes file is the only write the
viewer performs.

The roster and plates drawers both resize from their sashes. Minimize
or expand them with **ROSTER** / `[` and **PLATES** / `]`. A minimized
drawer stays as a thin rail until you expand it.

## Chrome

The viewer uses VS Code workbench chrome: title bar, roster sidebar,
editor tab, plates auxiliary bar, notes panel, and status bar. Default
theme is Tomorrow Night Blue. The title-bar theme button cycles blue,
purple, and Dark Modern.

Roster cards show a large author thumb, a short P0–P3 mark, and name
plus age at the bottom. The hero image takes the left of the editor.
Section tabs sit in the editor tab strip beside the profile name.
Name, trigger, and headline flags sit at the top of the right drawer.
