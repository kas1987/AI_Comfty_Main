import { api, esc, state, toast } from './shared.js';

export function renderNotes() {
      const el = document.getElementById('pane-notes');
      el.innerHTML = '<h2>Notes</h2><p class="lede">Scratch only. Promote keepers into FINDINGS / library by hand.</p>'
        + '<div class="card">'
        + '<div class="row"><input id="noteScope" placeholder="scope e.g. walkthrough:orient / term:Seed / free"/><input id="noteTitle" placeholder="title"/></div>'
        + '<textarea id="noteBody" placeholder="markdown body"></textarea>'
        + '<div class="row" style="margin-top:.5rem"><button class="act" id="noteSave">Save note</button></div></div>'
        + '<div id="noteList"></div>';
      document.getElementById('noteSave').onclick = async () => {
        try {
          await api('/api/notes', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              scope: document.getElementById('noteScope').value,
              title: document.getElementById('noteTitle').value,
              body_md: document.getElementById('noteBody').value,
            }),
          });
          document.getElementById('noteBody').value = '';
          await loadNotes();
          renderNotesList();
          toast('Note saved', 'ok');
        } catch (e) {
          toast(e.message, 'err', 'Notes');
        }
      };
      renderNotesList();
    }

export function renderNotesList() {
      const list = document.getElementById('noteList');
      if (!list) return;
      list.innerHTML = state.notes.map(n =>
        '<div class="card"><div><b>' + esc(n.title || '(untitled)') + '</b> <span class="muted">' + esc(n.scope) + ' · ' + esc(n.updated_at) + '</span></div>'
        + '<pre style="background:transparent;color:inherit;padding:.4rem 0;border:0">' + esc(n.body_md) + '</pre>'
        + '<button class="act danger" data-del="' + esc(n.id) + '">Delete</button></div>'
      ).join('') || '<p class="muted">No notes yet.</p>';
      list.querySelectorAll('[data-del]').forEach(b => b.onclick = async () => {
        try {
          await api('/api/notes/' + encodeURIComponent(b.dataset.del), { method: 'DELETE' });
          await loadNotes();
          renderNotesList();
          toast('Deleted', 'ok');
        } catch (e) {
          toast(e.message, 'err');
        }
      });
    }

export async function loadNotes() {
      state.notes = await api('/api/notes');
    }
