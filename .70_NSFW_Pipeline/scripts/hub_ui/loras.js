import { api, esc, showPane, stackOptionsHtml, state, toast } from './shared.js';
import { renderOpsForm } from './exercises.js';

export async function renderLoras() {
      const el = document.getElementById('pane-loras');
      const meta = state.catalog.loras_meta || {};
      el.innerHTML = '<h2>LoRAs</h2>'
        + '<p class="lede">Catalog SoT: ComfyUI-Art/library/loras.json. Recipes: lora_stacks.json. '
        + 'Act LoRAs are scene-conditional — lock a base stack for screening; add one act recipe when the act is fixed.</p>'
        + '<div class="stat-grid">'
        + '<div class="stat"><div class="v">' + esc(meta.guided || 0) + '/' + esc(meta.total || 0) + '</div><div class="l">Guided</div></div>'
        + '<div class="stat"><div class="v">' + esc(meta.stacks || 0) + '</div><div class="l">Stacks</div></div>'
        + '</div>'
        + '<h3>Stack recipes (Matrix Seeding)</h3><div id="stackList"></div>'
        + '<h3>Catalog</h3>'
        + '<div class="toolbar">'
        + '<input type="search" id="loraQ" placeholder="Search filename / guidance…"/>'
        + '<select id="loraCat"><option value="">all categories</option></select>'
        + '<select id="loraRole"><option value="">all roles</option>'
        + ['base', 'act', 'fluid', 'style', 'utility', 'avoid'].map(r => '<option value="' + r + '">' + r + '</option>').join('')
        + '</select>'
        + '<button class="act secondary" id="loraReload">Filter</button>'
        + '</div>'
        + '<div id="loraTable"></div>';

      const stacks = state.catalog.lora_stacks || [];
      state.loraState.stacks = stacks;
      document.getElementById('stackList').innerHTML = stacks.map(s =>
        '<div class="card">'
        + '<h3 style="margin:0 0 .35rem">' + esc(s.id) + ' <span class="badge ok">' + esc(s.lane || '') + '</span></h3>'
        + '<div class="muted">' + esc(s.when || '') + '</div>'
        + '<div style="margin:.4rem 0">' + esc(s.notes || '') + '</div>'
        + '<div class="chips">' + (s.loras || []).map(l =>
          '<span class="chip">' + esc(l.filename) + ' @' + esc(l.weight_model) + ' <span class="muted">' + esc(l.role) + '</span></span>'
        ).join('') + '</div>'
        + '<div class="row" style="margin-top:.5rem">'
        + '<button class="act secondary" data-apply="' + esc(s.id) + '">Use in exercise create</button>'
        + '<button class="act secondary" data-copy="' + esc(s.id) + '">Copy locked_loras JSON</button>'
        + '</div></div>'
      ).join('') || '<p class="muted">No stacks — run: python ComfyUI-Art/scripts/lora_library.py seed-guidance</p>';

      document.getElementById('stackList').querySelectorAll('[data-apply]').forEach(b => b.onclick = () => {
        state.loraState.selectedStack = b.dataset.apply;
        showPane('exercises');
        renderOpsForm();
        toast(b.dataset.apply, 'ok', 'Stack selected');
      });
      document.getElementById('stackList').querySelectorAll('[data-copy]').forEach(b => b.onclick = async () => {
        try {
          const d = await api('/api/lora-stacks/' + encodeURIComponent(b.dataset.copy));
          await navigator.clipboard.writeText(JSON.stringify(d.locked_loras, null, 2));
          toast('Copied locked_loras', 'ok');
        } catch (e) { toast(e.message, 'err'); }
      });

      const paint = async () => {
        const params = new URLSearchParams();
        const q = document.getElementById('loraQ').value.trim();
        const cat = document.getElementById('loraCat').value;
        const role = document.getElementById('loraRole').value;
        if (q) params.set('q', q);
        if (cat) params.set('category', cat);
        if (role) params.set('stack_role', role);
        const data = await api('/api/loras?' + params.toString());
        const sel = document.getElementById('loraCat');
        if (sel.options.length <= 1) {
          Object.keys(data.by_category || {}).sort().forEach(c => {
            const o = document.createElement('option'); o.value = c; o.textContent = c + ' (' + data.by_category[c] + ')';
            sel.appendChild(o);
          });
        }
        document.getElementById('loraTable').innerHTML =
          '<table><thead><tr><th>File</th><th>Role</th><th>Cat</th><th>Best use</th><th>Pairs</th><th>W</th></tr></thead><tbody>'
          + (data.loras || []).slice(0, 200).map(e =>
            '<tr>'
            + '<td><b>' + esc(e.filename) + '</b><div class="muted">' + esc(e.family) + ' · ' + esc(e.source) + (e.tested ? ' · tested' : '') + '</div></td>'
            + '<td><span class="badge ' + (e.stack_role === 'act' ? 'warn' : (e.stack_role === 'base' ? 'ok' : '')) + '">' + esc(e.stack_role || '') + '</span></td>'
            + '<td>' + esc(e.category) + '</td>'
            + '<td>' + esc(e.best_use || e.notes || '—')
            + (e.weak_at ? '<div class="muted">Avoid: ' + esc(e.weak_at) + '</div>' : '')
            + '</td>'
            + '<td class="muted">' + esc((e.pairs_with || []).join(', ') || '—') + '</td>'
            + '<td class="muted">' + (e.default_weight ? esc(e.default_weight.model) + '/' + esc(e.default_weight.clip) : '—') + '</td>'
            + '</tr>'
          ).join('')
          + '</tbody></table>'
          + '<p class="muted">Showing ' + Math.min(200, (data.loras || []).length) + ' of ' + data.filtered + ' filtered (' + data.total + ' total, ' + data.guided + ' with best_use).</p>';
      };
      document.getElementById('loraReload').onclick = () => paint().catch(e => toast(e.message, 'err'));
      document.getElementById('loraQ').onkeydown = (ev) => { if (ev.key === 'Enter') paint(); };
      await paint();
    }
