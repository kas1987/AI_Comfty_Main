import { api, esc, refreshComfy, showPane, stackOptionsHtml, state, toast } from './shared.js';

export async function renderRuns() {
      const el = document.getElementById('pane-runs');
      const stacks = state.loraState.stacks.length ? state.loraState.stacks : (state.catalog.lora_stacks || []);
      let sessions = [];
      let selectedSession = '';
      let selectedRunId = '';
      let imagesShown = false;
      let cardSize = 180;
      el.innerHTML = '<h2>Runs</h2>'
        + '<p class="lede">Review Generation Runs as cards, inspect one run at a time, or compose a seed matrix.</p>'
        + '<details class="card run-composer"><summary>Compose a seed matrix</summary><div id="matrixForm"></div></details>'
        + '<div class="run-review" aria-label="Generation run review">'
        + '<aside class="run-session-rail"><button type="button" class="run-rail-toggle" id="runSessionsToggle" aria-expanded="false">Sessions</button><h3>Sessions</h3><button type="button" class="run-session run-session-all active" data-session="">All runs</button><div id="runSessions"></div></aside>'
        + '<section class="run-gallery"><div class="run-gallery-head"><h3>Cards</h3><span class="muted" id="runCount"></span></div>'
        + '<div class="toolbar">'
        + '<input type="search" id="runQ" placeholder="Search prompt / exercise…"/>'
        + '<select id="runStatus"><option value="">all status</option>'
        + ['pending', 'running', 'completed', 'failed'].map(s => '<option value="' + s + '">' + s + '</option>').join('')
        + '</select>'
        + '<label class="muted" style="display:flex;align-items:center;gap:.3rem;flex:0"><input type="checkbox" id="runHasOut"/> has output</label>'
        + '<button class="act secondary" id="runFilter">Filter</button>'
        + '</div>'
        + '<div class="run-card-tools"><button type="button" class="act secondary" id="runImagesToggle">Show images</button><label class="muted">Card size <input id="runCardSize" type="range" min="120" max="320" step="10" value="180"/><span id="runCardSizeValue">180px</span></label></div>'
        + '<div class="grid run-card-grid" id="runGrid"></div></section>'
        + '<aside class="run-detail-rail" id="runDetail"><button type="button" class="run-rail-toggle" id="runDetailToggle" aria-expanded="false">Details</button><div id="runDetailContent"><h3>Run details</h3><p class="muted">Select a card to inspect its prompt, seed, status, and output.</p></div></aside>'
        + '</div>';

      document.getElementById('matrixForm').innerHTML = '<h3>Seed matrix composer</h3>'
        + '<div class="row"><input id="mxCkpt" placeholder="checkpoint widget path"/><select id="mxStack">' + stackOptionsHtml(state.loraState.selectedStack || 'ms_screening_pony') + '</select></div>'
        + '<div class="row"><input id="mxSession" placeholder="session name" value="matrix-hub"/><input id="mxHyp" placeholder="hypothesis (if as exercise)"/></div>'
        + '<div class="row"><input id="mxSubject" placeholder="subject (uses Atlas subject when blank)"/><input id="mxAtlasSlug" placeholder="Atlas slug (optional; pins Atlas + Aurora context)"/><input id="mxAct" placeholder="act (locked if no axis)"/></div>'
        + '<div class="row"><input id="mxQuality" placeholder="quality"/><input id="mxCamera" placeholder="camera"/></div>'
        + '<div class="row">'
        + '<select id="mxSeedMode"><option value="screening">screening (1 seed)</option><option value="grid">grid (base+count*stride)</option></select>'
        + '<input id="mxSeed" type="number" value="42042" placeholder="seed / base"/>'
        + '<input id="mxGridCount" type="number" value="3" min="1" title="grid count"/>'
        + '<input id="mxGridStride" type="number" value="100" title="grid stride"/>'
        + '</div>'
        + '<div class="row"><input id="mxAxis" placeholder="optional axis name e.g. act"/><input id="mxAxisVals" placeholder="axis values space-separated"/></div>'
        + '<label class="muted" style="display:flex;align-items:center;gap:.4rem;margin:.4rem 0"><input type="checkbox" id="mxAsEx"/> create as Prompt Exercise (requires axis)</label>'
        + '<div class="row">'
        + '<button class="act secondary" id="mxDry">Dry-run workflows</button>'
        + '<button class="act" id="mxQueue">Ensure Comfy + queue</button>'
        + '</div>'
        + '<pre id="mxOut" class="muted" style="margin-top:.75rem;background:transparent;color:var(--muted)"></pre>';
      document.getElementById('runCardSize').oninput = (event) => {
        cardSize = Number(event.target.value) || 180;
        document.getElementById('runCardSizeValue').textContent = cardSize + 'px';
        document.documentElement.style.setProperty('--run-card-size', cardSize + 'px');
      };
      document.getElementById('runImagesToggle').onclick = (event) => {
        imagesShown = !imagesShown;
        event.currentTarget.textContent = imagesShown ? 'Hide images' : 'Show images';
        paintGallery().catch(e => toast(e.message, 'err'));
      };
      const review = document.querySelector('.run-review');
      const sessionsRail = document.querySelector('.run-session-rail');
      const detailRail = document.getElementById('runDetail');
      document.getElementById('runSessionsToggle').onclick = (event) => {
        const open = sessionsRail.classList.toggle('open');
        review.classList.toggle('sessions-open', open);
        event.currentTarget.setAttribute('aria-expanded', String(open));
      };
      document.getElementById('runDetailToggle').onclick = (event) => {
        const open = detailRail.classList.toggle('open');
        review.classList.toggle('details-open', open);
        event.currentTarget.setAttribute('aria-expanded', String(open));
      };
      const clearSelection = () => {
        selectedRunId = '';
        document.getElementById('runDetailContent').innerHTML = '<h3>Run details</h3><p class="muted">Select a card to inspect its prompt, seed, status, and output.</p>';
        detailRail.classList.remove('open');
        review.classList.remove('details-open');
        document.getElementById('runDetailToggle').setAttribute('aria-expanded', 'false');
      };
      document.querySelector('.run-session-all').onclick = () => {
        selectedSession = '';
        clearSelection();
        paintGallery().catch(e => toast(e.message, 'err'));
      };

      const paintGallery = async () => {
        const params = new URLSearchParams();
        const q = document.getElementById('runQ').value.trim();
        const status = document.getElementById('runStatus').value;
        if (q) params.set('q', q);
        if (selectedSession) params.set('session', selectedSession);
        if (status) params.set('status', status);
        if (document.getElementById('runHasOut').checked) params.set('has_output', '1');
        if (state.runsState.lastExerciseId) params.set('exercise_id', state.runsState.lastExerciseId);
        const data = await api('/api/runs?' + params.toString());
        sessions = data.sessions || sessions;
        const sessionsEl = document.getElementById('runSessions');
        sessionsEl.innerHTML = sessions.map(s => '<button type="button" class="run-session' + (s.session_name === selectedSession ? ' active' : '') + '" data-session="' + esc(s.session_name) + '"><span>' + esc(s.session_name) + '</span><small>' + esc(s.count) + '</small></button>').join('');
        document.querySelector('.run-session[data-session=""]').classList.toggle('active', !selectedSession);
        sessionsEl.querySelectorAll('[data-session]').forEach(button => {
          button.onclick = () => {
            selectedSession = button.dataset.session;
            clearSelection();
            paintGallery().catch(e => toast(e.message, 'err'));
          };
        });

        const grid = document.getElementById('runGrid');
        grid.innerHTML = (data.runs || []).map(r => {
          const rel = (r.output_path || '').replace(/\\/g, '/');
          const img = r.output_path ? '/media/' + rel : '';
          const image = img && imagesShown
            ? '<img loading="lazy" src="' + esc(img) + '" alt="Generation Run ' + esc(r.id) + '"/>'
            : '<div class="run-card-placeholder">' + (img ? 'Image hidden' : 'No image path recorded') + '</div>';
          return '<button class="run-card' + (String(r.id) === selectedRunId ? ' selected' : '') + '" data-id="' + esc(r.id) + '">'
            + image + '<span class="run-card-copy"><b>' + esc(r.run_name || r.axis_value || 'Generation Run') + '</b>'
            + '<span>' + esc(r.status) + ' · seed ' + esc(r.seed) + '</span>'
            + (r.atlas_slug ? '<small>Atlas · ' + esc(r.atlas_slug) + '</small>' : '')
            + '<small>#' + esc(r.id) + ' · ' + esc(r.session_name || 'no session') + '</small></span></button>';
        }).join('') || '<p class="muted">No runs match.</p>';
        document.getElementById('runCount').textContent = (data.runs || []).length + ' shown';

        const openRun = async (r, card) => {
          selectedRunId = String(r.id);
          grid.querySelectorAll('.run-card').forEach(item => item.classList.toggle('selected', item === card));
          detailRail.classList.add('open');
          review.classList.add('details-open');
          document.getElementById('runDetailToggle').setAttribute('aria-expanded', 'true');
          const rel = (r.output_path || '').replace(/\\/g, '/');
          const detail = document.getElementById('runDetailContent');
          const atlas = r.atlas_context;
          const aurora = atlas && atlas.aurora || {};
          const hasHangTarget = Boolean(aurora.hang && aurora.hang !== 'unknown');
          const atlasDetail = atlas ? '<details class="run-prompt"><summary>Atlas · Aurora · Checkpoint context</summary>'
            + '<dl class="run-meta"><dt>Atlas profile</dt><dd>' + esc(r.atlas_slug || '—') + '</dd>'
            + '<dt>Aurora grade</dt><dd>' + esc([aurora.quadrant, aurora.tier, aurora.soft_size].filter(Boolean).join(' · ') || '—') + '</dd>'
            + '<dt>BWH / WHR</dt><dd>' + esc([aurora.bwh ? JSON.stringify(aurora.bwh) : '', aurora.whr != null ? 'WHR ' + aurora.whr : ''].filter(Boolean).join(' · ') || 'not available') + '</dd>'
            + '<dt>Aurora source</dt><dd>' + esc(atlas.aurora_source || '—') + '</dd>'
            + '<dt>Target confidence</dt><dd>' + esc(atlas.target_confidence || 'not recorded') + '</dd>'
            + '<dt>Checkpoint adapter</dt><dd>' + esc(atlas.checkpoint_adapter_id || 'no matching adapter') + '</dd>'
            + '<dt>Model file</dt><dd>' + esc(atlas.checkpoint_model_exists === true ? 'present in shared Models' : atlas.checkpoint_model_exists === false ? 'not in shared Models root' : 'unknown') + '</dd>'
            + '<dt>Snapshot</dt><dd><code>' + esc(atlas.snapshot_sha256 || '—') + '</code></dd>'
            + '<dt>Captured</dt><dd>' + esc(atlas.captured_at_utc || '—') + '</dd></dl>'
            + (atlas.warnings && atlas.warnings.length ? '<p class="muted">' + esc(atlas.warnings.join('; ')) + '</p>' : '') + '</details>' : '';
          const targetFitForm = atlas && r.status === 'completed' && rel
            ? '<section class="run-target-fit"><h4>Review image against pinned target</h4>'
              + '<p class="muted">Score the rendered image, not the Atlas profile. This rubric does not measure face identity.</p>'
              + '<form id="targetFitForm"><div class="row">'
              + '<label>Aurora quadrant fit <input required type="number" min="0" max="10" step="0.5" id="fitQuadrant"/></label>'
              + '<label>Soft Size fit <input required type="number" min="0" max="10" step="0.5" id="fitSize"/></label></div>'
              + '<div class="row"><label>Checkpoint prompt fit <input required type="number" min="0" max="10" step="0.5" id="fitPrompt"/></label>'
              + '<label>Technical image quality <input required type="number" min="0" max="10" step="0.5" id="fitQuality"/></label></div>'
              + (hasHangTarget ? '<div class="row"><label>Hang target fit <input required type="number" min="0" max="10" step="0.5" id="fitHang"/></label></div>' : '')
              + '<label>Observation notes <textarea id="fitNotes" rows="3" maxlength="4000" placeholder="Describe what the image shows relative to its pinned target."></textarea></label>'
              + '<button class="act" type="submit">Save Score Evidence</button></form><div id="targetFitHistory" class="muted">Loading run evidence…</div></section>'
            : '';
          detail.innerHTML = '<h3>Run details</h3>'
            + (rel && imagesShown ? '<img class="run-detail-image" src="/media/' + esc(rel) + '" alt="Generation Run ' + esc(r.id) + '"/>' : '')
            + '<h4>' + esc(r.run_name || r.axis_value || 'Generation Run') + '</h4>'
            + '<div class="chips"><span class="chip">' + esc(r.status) + '</span><span class="chip">seed ' + esc(r.seed) + (r.seed_role ? ' · ' + esc(r.seed_role) : '') + '</span><span class="chip">#' + esc(r.id) + '</span>'
            + (r.exercise_id ? '<span class="chip">exercise ' + esc(r.exercise_id) + '</span>' : '')
            + (r.stack_id ? '<span class="chip">' + esc(r.stack_id) + '</span>' : '') + '</div>'
            + '<dl class="run-meta"><dt>Session</dt><dd>' + esc(r.session_name || '—') + '</dd><dt>Checkpoint</dt><dd>' + esc(r.checkpoint || '—') + '</dd><dt>Started</dt><dd>' + esc(r.started_at || '—') + '</dd></dl>'
            + atlasDetail
            + targetFitForm
            + '<details class="run-prompt"><summary>Positive prompt</summary><pre>' + esc(r.positive_prompt || '') + '</pre></details>'
            + (r.negative_prompt ? '<details class="run-prompt"><summary>Negative prompt</summary><pre>' + esc(r.negative_prompt) + '</pre></details>' : '')
            + (rel ? '<p><a href="/media/' + esc(rel) + '" target="_blank" style="color:var(--accent)">Open image</a></p>' : '')
            + '<p class="muted" id="runPathsLine">Resolving paths…</p>'
            + (r.exercise_id ? '<button class="act secondary" id="runOpenEx">Open exercise board</button> ' : '')
            + '<button class="act secondary" id="runRevealFolder">Reveal output</button> <button class="act secondary" id="runRevealWf">Open workflow file</button> <button class="act secondary" id="runCopyWf">Copy workflow path</button> <button class="act secondary" id="runNote">Note this run</button>';
          const evidenceHost = document.getElementById('targetFitHistory');
          const loadEvidence = async () => {
            if (!evidenceHost) return;
            try {
              const evidence = await api('/api/runs/' + r.id + '/scores');
              evidenceHost.innerHTML = '<h4>Score Evidence history</h4>' + (evidence.length
                ? evidence.map(ev => {
                    const artifact = ev.artifacts || {};
                    const dims = Object.entries(ev.dimensions || {}).map(([k, v]) => esc(k.replaceAll('_', ' ')) + ' ' + esc(v)).join(' · ');
                    return '<article class="run-score-evidence"><b>' + esc(ev.source) + ' · ' + esc(ev.letter_grade) + ' · ' + esc(Number(ev.numeric_score).toFixed(1)) + '/10</b>'
                      + '<small>' + esc(ev.scored_at || '') + (artifact.rubric_version ? ' · ' + esc(artifact.rubric_version) : '') + '</small>'
                      + (dims ? '<p>' + dims + '</p>' : '') + (ev.notes ? '<p>' + esc(ev.notes) + '</p>' : '')
                      + (artifact.context_snapshot ? '<small>Target snapshot ' + esc(String(artifact.context_snapshot).slice(0, 16)) + '…</small>' : '') + '</article>';
                  }).join('')
                : '<p>No Score Evidence recorded for this run.</p>');
            } catch (e) { evidenceHost.textContent = 'Score Evidence unavailable: ' + e.message; }
          };
          const fitForm = document.getElementById('targetFitForm');
          if (fitForm) fitForm.onsubmit = async (event) => {
            event.preventDefault();
            const scores = {
              aurora_quadrant_fit: Number(document.getElementById('fitQuadrant').value),
              soft_size_fit: Number(document.getElementById('fitSize').value),
              checkpoint_prompt_fit: Number(document.getElementById('fitPrompt').value),
              technical_quality: Number(document.getElementById('fitQuality').value),
            };
            const hangInput = document.getElementById('fitHang');
            if (hangInput) scores.hang_fit = Number(hangInput.value);
            try {
              await api('/api/runs/' + r.id + '/target-fit', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ scores, notes: document.getElementById('fitNotes').value }),
              });
              toast('Assessment saved to Miga Score Evidence');
              await loadEvidence();
            } catch (e) { toast(e.message, 'err', 'Score Evidence'); }
          };
          loadEvidence();
          let pathsCache = null;
          const loadPaths = async () => {
            try {
              pathsCache = await api('/api/runs/' + r.id + '/paths');
              const line = document.getElementById('runPathsLine');
              if (line) line.innerHTML = (pathsCache.output_abs ? 'Output: <code>' + esc(pathsCache.output_abs) + '</code>' : 'No output file found')
                + (pathsCache.exercise_dir ? '<br/>Exercise OUT: <code>' + esc(pathsCache.exercise_dir) + '</code>' : '')
                + (pathsCache.workflow_abs ? '<br/>WF: <code>' + esc(pathsCache.workflow_abs) + '</code>' : '<br/><span class="muted">No workflow json found</span>');
            } catch {
              const line = document.getElementById('runPathsLine');
              if (line) line.textContent = 'Paths unavailable';
            }
          };
          loadPaths();
          const reveal = async (which) => {
            if (!pathsCache) await loadPaths();
            const p = which === 'wf' ? pathsCache && pathsCache.workflow_abs : pathsCache && (pathsCache.output_abs || pathsCache.exercise_dir);
            if (!p) { toast('No path to open', 'err'); return; }
            await api('/api/reveal', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: p }) });
            toast('Opened in Explorer');
          };
          document.getElementById('runRevealFolder').onclick = () => reveal('folder');
          document.getElementById('runRevealWf').onclick = () => reveal('wf');
          document.getElementById('runCopyWf').onclick = async () => {
            if (!pathsCache) await loadPaths();
            const p = pathsCache && pathsCache.workflow_abs;
            if (!p) { toast('No workflow path', 'err'); return; }
            await navigator.clipboard.writeText(p);
            toast('Workflow path copied');
          };
          const openEx = document.getElementById('runOpenEx');
          if (openEx) openEx.onclick = () => {
            showPane('exercises');
            document.getElementById('boardFrame').src = '/board?id=' + encodeURIComponent(r.exercise_id);
          };
          document.getElementById('runNote').onclick = () => {
            showPane('notes');
            const scope = document.getElementById('noteScope');
            if (scope) scope.value = 'run:' + r.id;
          };
        };
        grid.querySelectorAll('[data-id]').forEach(card => {
          card.onclick = () => {
            const run = (data.runs || []).find(item => String(item.id) === card.dataset.id);
            if (run) openRun(run, card);
          };
        });
      };
      const matrixBody = () => {
        const axisVals = document.getElementById('mxAxisVals').value.trim().split(/\s+/).filter(Boolean);
        return {
          checkpoint: document.getElementById('mxCkpt').value,
          stack_id: document.getElementById('mxStack').value,
          session_name: document.getElementById('mxSession').value,
          hypothesis: document.getElementById('mxHyp').value,
          subject: document.getElementById('mxSubject').value,
          atlas_slug: document.getElementById('mxAtlasSlug').value.trim(),
          act: document.getElementById('mxAct').value,
          quality: document.getElementById('mxQuality').value,
          camera: document.getElementById('mxCamera').value,
          seed_mode: document.getElementById('mxSeedMode').value,
          seed: Number(document.getElementById('mxSeed').value || 42042),
          grid_count: Number(document.getElementById('mxGridCount').value || 1),
          grid_stride: Number(document.getElementById('mxGridStride').value || 100),
          axis_name: document.getElementById('mxAxis').value.trim(),
          axis_values: axisVals,
          as_exercise: document.getElementById('mxAsEx').checked,
        };
      };

      document.getElementById('mxDry').onclick = async () => {
        try {
          const d = await api('/api/matrix', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ...matrixBody(), queue: false }),
          });
          document.getElementById('mxOut').textContent = JSON.stringify(d, null, 2);
          state.runsState.lastExerciseId = d.exercise_id || '';
          state.runsState.lastSession = d.session_name || '';
          toast(d.run_count + ' workflows', 'ok', 'Dry-run');
          await paintGallery();
        } catch (e) { toast(e.message, 'err', 'Dry-run'); }
      };
      document.getElementById('mxQueue').onclick = async () => {
        try {
          const d = await api('/api/matrix', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ...matrixBody(), queue: true, wait: false }),
          });
          document.getElementById('mxOut').textContent = JSON.stringify(d, null, 2);
          state.runsState.lastExerciseId = d.exercise_id || '';
          state.runsState.lastSession = d.session_name || '';
          toast((d.queued || []).length + ' queued', 'ok', 'Matrix');
          await refreshComfy();
          await paintGallery();
          if (d.exercise_id) {
            showPane('exercises');
            document.getElementById('boardFrame').src = '/board?id=' + encodeURIComponent(d.exercise_id);
          }
        } catch (e) { toast(e.message, 'err', 'Queue'); }
      };
      document.getElementById('runFilter').onclick = () => {
        clearSelection();
        paintGallery().catch(e => toast(e.message, 'err'));
      };
      await paintGallery();
    }
