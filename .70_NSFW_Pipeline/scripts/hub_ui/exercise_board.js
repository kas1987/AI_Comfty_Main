const params = new URLSearchParams(location.search);
let current = params.get('id');
const syncTheme = () => {
  document.documentElement.dataset.theme = localStorage.getItem('msh-theme') || 'light';
};
syncTheme();
window.addEventListener('storage', event => {
  if (event.key === 'msh-theme') syncTheme();
});
async function loadList() {
  const xs = await (await fetch('/api/exercises')).json();
  if (!current && xs.length) current = (xs.find(x => x.status === 'running') || xs[0]).id;
  const el = document.getElementById('list');
  el.innerHTML = xs.map(x =>
    '<button class="ex '+(x.id===current?'active':'')+'" data-id="'+x.id+'"><div>'+x.hypothesis
    +'</div><div class="muted">'+x.status+' · '+x.axis_name+'</div></button>').join('')
    || '<div class="muted">No exercises yet</div>';
  el.querySelectorAll('.ex').forEach(b => b.onclick = () => {
    current=b.dataset.id; loadBoard(); loadList(); history.replaceState(null,'','?id='+current);
  });
}
async function edgeAction(id, action) {
  await fetch('/api/edges/'+encodeURIComponent(id)+'/status', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({action: action})
  });
  loadBoard();
}
async function loadBoard() {
  if (!current) return;
  const p = await (await fetch('/api/board?id='+encodeURIComponent(current))).json();
  if (p.error) { document.getElementById('hyp').textContent = p.error; return; }
  document.getElementById('hyp').textContent = p.exercise.hypothesis;
  document.getElementById('meta').textContent =
    'axis='+p.exercise.axis_name+' · seed='+p.exercise.seed+' · '+p.runs.length+' runs · '+p.exercise.status;
  document.getElementById('grid').innerHTML = p.runs.map(r => {
    const rel = (r.output_path||'').replace(/\\/g,'/');
    const img = r.output_path ? '/media/' + rel : '';
    return '<div class="cell">'
      + (img ? '<img src="'+img+'" alt=""/>' : '<div class="cap muted">no output yet</div>')
      + '<div class="cap"><b>'+(r.axis_value||'')+'</b><br/><span class="muted">'
      + r.status+' · run '+r.id+'</span></div></div>';
  }).join('') || '<div class="muted">No runs yet. Expand from the hub ops form or CLI.</div>';
  document.getElementById('edgeList').innerHTML = p.edges.map(e =>
    '<div class="edge '+e.status+'"><div><b>'+e.direction+'</b> '+e.from_node+' -> '+e.to_node+'</div>'
    + '<div class="muted">n='+e.n+' · '+e.status+(e.delta!=null?' · d='+e.delta:'')+'</div>'
    + (e.status==='proposed'
      ? '<button class="tiny" data-a="accept" data-id="'+e.id+'">accept</button>'
        + '<button class="tiny" data-a="reject" data-id="'+e.id+'">reject</button>'
        + '<button class="tiny" data-a="needs_more_n" data-id="'+e.id+'">needs more n</button>'
      : '')
    + '</div>'
  ).join('') || '<div class="muted">No edges yet.</div>';
  document.getElementById('edgeList').querySelectorAll('button[data-a]').forEach(b => {
    b.onclick = () => edgeAction(b.dataset.id, b.dataset.a);
  });
}
loadList().then(loadBoard);
