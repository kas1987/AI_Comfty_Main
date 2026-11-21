import { PANES, api, applyTheme, ensureComfy, refreshComfy, showPane, state, toast, toggleTheme } from './shared.js';
import { renderFindings, renderContracts, renderGlossary, renderProgress, renderWalkthrough } from './read_panes.js';
import { loadNotes, renderNotes, renderNotesList } from './notes.js';
import { renderLoras } from './loras.js';
import { renderOpsForm } from './exercises.js';
import { renderRuns } from './runs.js';

const loadedPanes = new Set();
const paneLoads = new Map();
let paneEventsEnabled = false;

async function renderPane(name) {
      if (name === 'walkthrough') renderWalkthrough();
      else if (name === 'progress') renderProgress();
      else if (name === 'glossary') renderGlossary();
      else if (name === 'findings') renderFindings();
      else if (name === 'contracts') await renderContracts();
      else if (name === 'loras') await renderLoras();
      else if (name === 'exercises') renderOpsForm();
      else if (name === 'runs') await renderRuns();
      else if (name === 'notes') {
        renderNotes();
        await loadNotes();
        renderNotesList();
      }
    }

function loadPane(name, force = false) {
      if (!force && loadedPanes.has(name)) return Promise.resolve();
      if (paneLoads.has(name)) return paneLoads.get(name);
      const loading = renderPane(name).then(() => loadedPanes.add(name)).finally(() => paneLoads.delete(name));
      paneLoads.set(name, loading);
      return loading;
    }

export async function reloadCatalog() {
      state.catalog = await api('/api/catalog');
      const p = state.catalog.progress || {};
      document.getElementById('hdrProg').textContent =
        (p.modules_done || 0) + '/' + (p.modules_total || 0) + ' modules · ' +
        (p.exercises || 0) + ' exercises · ' + (p.edges_accepted || 0) + ' accepted edges';
      state.loraState.stacks = state.catalog.lora_stacks || [];
      for (const pane of loadedPanes) await renderPane(pane);
      await refreshComfy();
    }

export function bindChrome() {
      document.getElementById('themeBtn').onclick = toggleTheme;
      document.getElementById('comfyBtn').onclick = () => ensureComfy();
      document.getElementById('refreshBtn').onclick = async () => {
        try {
          await reloadCatalog();
          toast('Catalog refreshed', 'ok');
        } catch (e) {
          toast(e.message, 'err');
        }
      };
      const help = document.getElementById('help');
      document.getElementById('helpClose').onclick = () => help.classList.remove('open');
      help.onclick = (e) => { if (e.target === help) help.classList.remove('open'); };
      document.addEventListener('keydown', (e) => {
        const tag = (e.target && e.target.tagName) || '';
        const typing = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || e.target.isContentEditable;
        if (e.key === 'Escape') { help.classList.remove('open'); return; }
        if (typing) return;
        if (e.key === '?') { help.classList.add('open'); e.preventDefault(); return; }
        if (e.key === 't') { toggleTheme(); return; }
        if (e.key === 'r') { document.getElementById('refreshBtn').click(); return; }
        if (e.key === '/') {
          e.preventDefault();
          const pane = document.querySelector('.pane.active');
          if (pane && pane.id === 'pane-glossary') {
            const f = document.getElementById('glossFilter'); if (f) f.focus();
          } else if (pane && pane.id === 'pane-notes') {
            const s = document.getElementById('noteScope'); if (s) s.focus();
          } else {
            showPane('glossary');
            setTimeout(() => { const f = document.getElementById('glossFilter'); if (f) f.focus(); }, 0);
          }
          return;
        }
        if (e.key >= '1' && e.key <= '9') {
          showPane(PANES[Number(e.key) - 1]);
        }
      });
    }

document.addEventListener('hub:panechange', (event) => {
      if (!paneEventsEnabled) return;
      loadPane(event.detail.name).catch(e => toast(e.message, 'err', 'Pane load failed'));
    });

export async function boot() {
      const saved = localStorage.getItem('msh-theme') || 'light';
      applyTheme(saved);
      bindChrome();
      await reloadCatalog();
      const params = new URLSearchParams(location.search);
      const requestedPane = params.get('pane');
      const initialPane = params.get('id') ? 'exercises' : (PANES.includes(requestedPane) ? requestedPane : 'exercises');
      if (PANES.includes(requestedPane)) showPane(requestedPane);
      if (params.get('id')) {
        showPane('exercises');
        document.getElementById('boardFrame').src = '/board?id=' + encodeURIComponent(params.get('id'));
      }
      await loadPane(initialPane);
      paneEventsEnabled = true;
    }

boot().catch(e => {
      document.getElementById('hdrProg').textContent = 'Error: ' + e.message;
      toast(e.message, 'err', 'Boot failed');
    });
