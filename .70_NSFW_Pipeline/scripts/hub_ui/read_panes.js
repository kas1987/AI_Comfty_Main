import { api, esc, showPane, statCards, state } from './shared.js';

export function renderWalkthrough() {
      const el = document.getElementById('pane-walkthrough');
      const p = state.catalog.progress || {};
      el.innerHTML = '<h2>Walkthrough</h2><p class="lede">Ordered Matrix Seeding loop. Live chips come from miga / exercises DBs.</p>'
        + statCards(p)
        + (state.catalog.walkthrough || []).map((s, i) => {
          const chips = (s.progress_keys || []).map(k => {
            const v = p[k];
            const label = typeof v === 'object' ? JSON.stringify(v) : (v ?? '—');
            return '<span class="chip">' + esc(k) + ': ' + esc(label) + '</span>';
          }).join('');
          const gloss = (s.glossary || []).map(g =>
            '<a href="#pane-glossary" data-term="' + esc(g) + '" style="color:var(--accent)">' + esc(g) + '</a>'
          ).join(' · ');
          return '<div class="stage card">'
            + '<h3>' + (i + 1) + '. ' + esc(s.title) + '</h3>'
            + '<p>' + esc(s.intent) + '</p>'
            + '<div class="muted">Glossary: ' + gloss + '</div>'
            + '<div class="chips">' + chips + '</div>'
            + '<pre>' + esc((s.cli || []).join('\n')) + '</pre>'
            + '<button class="act secondary" data-scope="walkthrough:' + esc(s.id) + '">Note this step</button>'
            + '</div>';
        }).join('');
      el.querySelectorAll('button[data-scope]').forEach(b => b.onclick = () => {
        showPane('notes');
        const scope = document.getElementById('noteScope');
        if (scope) scope.value = b.dataset.scope;
      });
      el.querySelectorAll('a[data-term]').forEach(a => a.onclick = (ev) => {
        ev.preventDefault();
        showPane('glossary');
        const q = document.getElementById('glossFilter');
        if (q) { q.value = a.dataset.term; q.dispatchEvent(new Event('input')); }
      });
    }

export function renderProgress() {
      const el = document.getElementById('pane-progress');
      const p = state.catalog.progress || {};
      const mods = (p.modules || []).map(m => {
        const done = (m.state || '').toLowerCase().startsWith('done');
        return '<tr><td>' + esc(m.n) + '</td><td>' + esc(m.name) + '</td><td class="muted">' + esc(m.code)
          + '</td><td><span class="badge ' + (done ? 'ok' : 'warn') + '">' + esc(m.state) + '</span></td></tr>';
      }).join('');
      const recent = (p.recent_runs || []).map(r =>
        '<tr><td>' + esc(r.id) + '</td><td>' + esc(r.run_name) + '</td><td>' + esc(r.status) + '</td><td class="muted">' + esc(r.session_name) + '</td></tr>'
      ).join('');
      el.innerHTML = '<h2>Progress</h2>' + statCards(p)
        + '<h3>Modules</h3><table><thead><tr><th>#</th><th>Name</th><th>Code</th><th>State</th></tr></thead><tbody>' + mods + '</tbody></table>'
        + '<div class="split" style="margin-top:1rem">'
        + '<div class="card"><h3>Exercises by status</h3><pre>' + esc(JSON.stringify(p.exercises_by_status || {}, null, 2)) + '</pre></div>'
        + '<div class="card"><h3>Edges by status</h3><pre>' + esc(JSON.stringify(p.edges_by_status || {}, null, 2)) + '</pre></div>'
        + '</div>'
        + '<h3>Recent runs</h3><table><thead><tr><th>Id</th><th>Name</th><th>Status</th><th>Session</th></tr></thead><tbody>'
        + (recent || '<tr><td colspan="4" class="muted">None</td></tr>') + '</tbody></table>';
    }

export function renderGlossary() {
      const el = document.getElementById('pane-glossary');
      const terms = state.catalog.glossary || [];
      el.innerHTML = '<h2>Glossary</h2><p class="lede">From CONTEXT.md — single source of truth.</p>'
        + '<div class="toolbar"><input type="search" id="glossFilter" placeholder="Filter terms…"/></div>'
        + '<div id="glossList"></div>';
      const list = document.getElementById('glossList');
      const paint = () => {
        const q = (document.getElementById('glossFilter').value || '').toLowerCase();
        const filtered = terms.filter(t =>
          !q || t.name.toLowerCase().includes(q) || (t.definition || '').toLowerCase().includes(q)
        );
        list.innerHTML = filtered.map(t =>
          '<div class="card term" id="term-' + esc(t.name) + '">'
          + '<h3>' + esc(t.name) + '</h3><div>' + esc(t.definition) + '</div>'
          + (t.avoid ? '<div class="avoid">Avoid: ' + esc(t.avoid) + '</div>' : '')
          + '</div>'
        ).join('') || '<p class="muted">No matching terms.</p>';
      };
      document.getElementById('glossFilter').oninput = paint;
      paint();
    }

export async function renderContracts() {
      const el = document.getElementById('pane-contracts');
      const items = state.catalog.contracts || [];
      el.innerHTML = '<h2>Contracts</h2><p class="lede">.01_Taxonomy/contracts/ — browse, do not edit SoT here.</p>'
        + '<div class="split"><div id="cList"></div><div class="card"><h3>Preview</h3><pre id="cPrev" class="muted">Select a file</pre></div></div>';
      const list = document.getElementById('cList');
      list.innerHTML = items.map(c =>
        '<button class="act secondary" style="display:block;width:100%;margin:0 0 .35rem;text-align:left" data-name="' + esc(c.name) + '">'
        + esc(c.name) + ' <span class="muted">(' + c.bytes + ' B)</span></button>'
      ).join('');
      list.querySelectorAll('button').forEach(b => b.onclick = async () => {
        try {
          const d = await api('/api/contracts/' + encodeURIComponent(b.dataset.name));
          document.getElementById('cPrev').textContent = d.json != null
            ? JSON.stringify(d.json, null, 2)
            : (d.text || '');
          document.getElementById('cPrev').classList.remove('muted');
        } catch (e) {
          toast(e.message, 'err', 'Contract');
        }
      });
    }

export function renderFindings() {
      const el = document.getElementById('pane-findings');
      const f = state.catalog.findings || {};
      const start = (f.start_here || []).map(r => {
        const st = (r.status || '').split(' ')[0];
        const cls = st === 'active' ? 'ok' : (st === 'stale' || st === 'noise' || st === 'legacy' ? 'bad' : 'warn');
        return '<tr><td>' + esc(r.need) + '</td><td>' + esc(r.open) + '</td><td><span class="badge ' + cls + '">' + esc(r.status) + '</span></td></tr>';
      }).join('');
      const surfaces = (f.surfaces || []).map(s => {
        const cls = s.status === 'active' ? 'ok' : (s.status === 'provisional' ? 'warn' : 'bad');
        return '<tr><td>' + esc(s.id) + '</td><td>' + esc(s.lane) + '</td><td><span class="badge ' + cls + '">' + esc(s.status) + '</span></td><td class="muted">' + esc(s.claims) + '</td></tr>';
      }).join('');
      el.innerHTML = '<h2>Findings</h2><p class="lede">Index + registry — promote keepers by hand; hub notes are scratch.</p>'
        + '<h3>Start here</h3><table><thead><tr><th>Need</th><th>Open</th><th>Status</th></tr></thead><tbody>' + start + '</tbody></table>'
        + '<h3>Surfaces</h3><table><thead><tr><th>Id</th><th>Lane</th><th>Status</th><th>Claims</th></tr></thead><tbody>' + surfaces + '</tbody></table>';
    }
