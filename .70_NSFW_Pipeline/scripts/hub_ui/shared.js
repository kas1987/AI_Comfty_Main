export const PANES = ['walkthrough', 'progress', 'notes', 'glossary', 'contracts', 'findings', 'loras', 'exercises', 'runs'];
export const state = { catalog: null, notes: [], loraState: { stacks: [], selectedStack: 'ms_screening_pony' }, runsState: { lastExerciseId: '', lastSession: '' } };

export function esc(s) {
      return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    }

export function toast(message, type, title) {
      const root = document.getElementById('toast-root');
      const el = document.createElement('div');
      el.className = 'toast ' + (type === 'err' ? 'err' : type === 'ok' ? 'ok' : '');
      el.innerHTML = (title ? '<div class="t">' + esc(title) + '</div>' : '') + '<div class="m">' + esc(message) + '</div>';
      root.appendChild(el);
      requestAnimationFrame(() => el.classList.add('show'));
      setTimeout(() => {
        el.classList.remove('show');
        setTimeout(() => el.remove(), 200);
      }, 3200);
    }

export async function api(path, opts) {
      const r = await fetch(path, opts);
      const t = await r.text();
      let data;
      try { data = JSON.parse(t); } catch { data = { raw: t }; }
      if (!r.ok) throw new Error(data.error || r.statusText);
      return data;
    }

export function showPane(name) {
      if (!PANES.includes(name)) return;
      document.querySelectorAll('.pane').forEach(p => p.classList.toggle('active', p.id === 'pane-' + name));
      document.querySelectorAll('nav.side button').forEach(b => b.classList.toggle('active', b.dataset.pane === name));
      const url = new URL(location.href);
      url.searchParams.set('pane', name);
      history.replaceState(null, '', url);
      if (name === 'exercises') {
        const f = document.getElementById('boardFrame');
        f.src = f.src;
      }
      document.dispatchEvent(new CustomEvent('hub:panechange', { detail: { name } }));
    }

export function applyTheme(theme) {
      document.documentElement.setAttribute('data-theme', theme);
      localStorage.setItem('msh-theme', theme);
      document.getElementById('themeBtn').textContent = theme === 'dark' ? 'Light' : 'Dark';
    }

export function toggleTheme() {
      const cur = document.documentElement.getAttribute('data-theme') || 'light';
      applyTheme(cur === 'dark' ? 'light' : 'dark');
    }

export function statCards(p) {
      const items = [
        [(p.modules_done || 0) + '/' + (p.modules_total || 0), 'Modules'],
        [p.runs || 0, 'Runs'],
        [p.scores || 0, 'Scores'],
        [p.exercises || 0, 'Exercises'],
        [p.edges || 0, 'Edges'],
        [p.edges_accepted || 0, 'Accepted'],
      ];
      return '<div class="stat-grid">' + items.map(([v, l]) =>
        '<div class="stat"><div class="v">' + esc(v) + '</div><div class="l">' + esc(l) + '</div></div>'
      ).join('') + '</div>';
    }

export function stackOptionsHtml(selected) {
      const stacks = state.loraState.stacks.length ? state.loraState.stacks : (state.catalog.lora_stacks || []);
      return '<option value="">(no stack)</option>' + stacks.map(s =>
        '<option value="' + esc(s.id) + '"' + (s.id === selected ? ' selected' : '') + '>' + esc(s.id) + ' — ' + esc(s.when || '') + '</option>'
      ).join('');
    }

export async function refreshComfy() {
      try {
        const s = await api('/api/comfy/status');
        const el = document.getElementById('comfyChip');
        el.textContent = s.ready ? 'Comfy ready' : 'Comfy down';
        el.style.color = s.ready ? 'var(--ok)' : 'var(--bad)';
        return s;
      } catch (e) {
        document.getElementById('comfyChip').textContent = 'Comfy ?';
        return { ready: false };
      }
    }

export async function ensureComfy() {
      toast('Starting ComfyUI-Art if needed…', 'ok', 'Comfy');
      try {
        const s = await api('/api/comfy/ensure', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ timeout_seconds: 120 }),
        });
        await refreshComfy();
        toast(s.detail || (s.ready ? 'ready' : 'failed'), s.ready ? 'ok' : 'err', 'Comfy');
        return s;
      } catch (e) {
        toast(e.message, 'err', 'Comfy');
        return { ready: false };
      }
    }

document.getElementById('nav').onclick = (e) => {
      const b = e.target.closest('button[data-pane]');
      if (b) showPane(b.dataset.pane);
    };
