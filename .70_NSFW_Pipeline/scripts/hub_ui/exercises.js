import { api, esc, stackOptionsHtml, state, toast } from './shared.js';

export function renderOpsForm() {
      const el = document.getElementById('opsForm');
      const sel = state.loraState.selectedStack || 'ms_screening_pony';
      el.innerHTML = '<h3>Quick ops</h3>'
        + '<div class="row"><input id="opHyp" placeholder="hypothesis"/><input id="opCkpt" placeholder="checkpoint widget path"/></div>'
        + '<div class="row"><input id="opAxis" placeholder="axis" value="act"/><input id="opValues" placeholder="values space-separated" value="a b"/></div>'
        + '<div class="row"><input id="opSubject" placeholder="subject part"/><input id="opAct" placeholder="act part"/></div>'
        + '<div class="row"><input id="opAtlasSlug" placeholder="Atlas slug (optional; pins context on every expansion)"/></div>'
        + '<div class="row"><select id="opStack">' + stackOptionsHtml(sel) + '</select></div>'
        + '<p class="muted">Stack recipe fills locked_loras. Prefer screening base; vary act text OR one act stack — not both axes.</p>'
        + '<button class="act" id="opCreate">Create exercise</button>'
        + '<hr style="border:none;border-top:1px solid var(--line);margin:1rem 0"/>'
        + '<div class="row"><input id="opExId" placeholder="exercise id"/><label class="muted" style="flex:0;display:flex;align-items:center;gap:.3rem"><input type="checkbox" id="opQueue"/> queue</label></div>'
        + '<button class="act secondary" id="opExpand">Expand</button>'
        + '<hr style="border:none;border-top:1px solid var(--line);margin:1rem 0"/>'
        + '<div class="row"><input id="opFrom" placeholder="from e.g. axis:act"/><input id="opTo" placeholder="to e.g. trait:x"/></div>'
        + '<div class="row"><select id="opDir"><option>improves</option><option>hurts</option><option>flat</option><option>mixed</option></select><input id="opN" type="number" value="2" min="0"/></div>'
        + '<button class="act secondary" id="opPropose">Propose edge</button>';

      document.getElementById('opCreate').onclick = async () => {
        try {
          const values = document.getElementById('opValues').value.trim().split(/\s+/).filter(Boolean);
          const stack_id = document.getElementById('opStack').value;
          const d = await api('/api/exercises', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              hypothesis: document.getElementById('opHyp').value,
              checkpoint: document.getElementById('opCkpt').value,
              axis: document.getElementById('opAxis').value || 'act',
              values,
              subject: document.getElementById('opSubject').value,
              act: document.getElementById('opAct').value,
              atlas_slug: document.getElementById('opAtlasSlug').value.trim(),
              stack_id: stack_id || undefined,
            }),
          });
          document.getElementById('opExId').value = d.id;
          toast(d.id + (d.stack_id ? ' · ' + d.stack_id : ''), 'ok', 'Created');
          await reloadCatalog();
          document.getElementById('boardFrame').src = '/board?id=' + encodeURIComponent(d.id);
        } catch (e) {
          toast(e.message, 'err', 'Create failed');
        }
      };
      document.getElementById('opExpand').onclick = async () => {
        try {
          const id = document.getElementById('opExId').value;
          const d = await api('/api/exercises/' + encodeURIComponent(id) + '/expand', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ queue: document.getElementById('opQueue').checked }),
          });
          toast((d.workflows || []).length + ' workflows' + (d.queued && d.queued.length ? ', queued' : ''), 'ok', 'Expand');
          document.getElementById('boardFrame').src = '/board?id=' + encodeURIComponent(id);
        } catch (e) {
          toast(e.message, 'err', 'Expand failed');
        }
      };
      document.getElementById('opPropose').onclick = async () => {
        try {
          const id = document.getElementById('opExId').value;
          const d = await api('/api/edges', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              exercise_id: id,
              from_node: document.getElementById('opFrom').value,
              to_node: document.getElementById('opTo').value,
              direction: document.getElementById('opDir').value,
              n: Number(document.getElementById('opN').value || 0),
            }),
          });
          toast(d.id + ' · ' + d.status, 'ok', 'Edge');
          document.getElementById('boardFrame').src = '/board?id=' + encodeURIComponent(id);
        } catch (e) {
          toast(e.message, 'err', 'Propose failed');
        }
      };
    }
