"""Write a self-contained HTML file that replays a recorded trace.

The page only displays frames that Machine.state() produced (via trace.Recorder). It does not
implement any Littleman rule, so what you step through is exactly what the CLI ran.
"""

from __future__ import annotations

import json

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Littleman trace · __TITLE__</title>
<style>
  :root { --bg:#fbfaf7; --ink:#1d1d1b; --muted:#6b6a65; --line:#dcd9d0; --man:#ffd34d; --blocked:#ff9b54;
          --halted:#b8b5ad; --pipe:#cfe3ff; --sel:#7fb0ff; --wall:#8a877e; }
  * { box-sizing: border-box; }
  body { margin:0; font:14px/1.4 -apple-system, "Segoe UI", sans-serif; color:var(--ink); background:var(--bg); }
  header { padding:10px 16px; border-bottom:1px solid var(--line); display:flex; gap:12px; align-items:center; flex-wrap:wrap; }
  header h1 { font-size:15px; margin:0 12px 0 0; }
  button { font:inherit; padding:4px 10px; border:1px solid var(--line); background:#fff; border-radius:4px; cursor:pointer; }
  button:hover { border-color:var(--ink); }
  input[type=number] { width:90px; font:inherit; padding:3px 6px; }
  #tick { font:600 16px ui-monospace, Menlo, monospace; min-width:150px; }
  main { display:grid; grid-template-columns:minmax(0,1fr) 420px; gap:0; height:calc(100vh - 52px); }
  #boardwrap { overflow:auto; padding:16px; border-right:1px solid var(--line); }
  #board { font:15px/1.25 ui-monospace, Menlo, Consolas, monospace; white-space:pre; display:inline-block; }
  #board span { display:inline-block; width:1ch; text-align:center; position:relative; }
  #board .wall { color:var(--wall); }
  #board .pipefull { background:var(--pipe); font-weight:700; }
  #board .pipesel { outline:1px solid var(--sel); outline-offset:-1px; }
  #board .man { background:var(--man); border-radius:2px; font-weight:700; }
  #board .man.blocked { background:var(--blocked); }
  #board .man.halted { background:var(--halted); }
  aside { overflow:auto; padding:12px 16px; }
  h2 { font-size:12px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); margin:16px 0 6px; }
  table { border-collapse:collapse; width:100%; font:12px ui-monospace, Menlo, monospace; }
  th, td { border-bottom:1px solid var(--line); padding:3px 5px; text-align:left; vertical-align:top; }
  tr.pipe { cursor:pointer; } tr.pipe.sel { background:#eaf2ff; }
  .stream { font:12px ui-monospace, Menlo, monospace; word-break:break-word; }
  .stream .done { color:var(--muted); } .stream .bar { color:#c0392b; font-weight:700; padding:0 3px; }
  .stream .bad { background:#ffd6d6; }
  .note { color:var(--muted); font-size:12px; }
  #stop { font-weight:600; }
</style>
</head>
<body>
<header>
  <h1>__TITLE__</h1>
  <button id="first" title="first tick (Home)">⏮</button>
  <button id="prev" title="previous tick (←)">◀ prev</button>
  <span id="tick"></span>
  <button id="next" title="next tick (→)">next ▶</button>
  <button id="last" title="last tick (End)">⏭</button>
  <button id="play">play</button>
  <label>jump to tick <input id="jump" type="number" min="0"></label>
  <span id="stop"></span>
</header>
<main>
  <div id="boardwrap"><div id="board"></div></div>
  <aside>
    <div class="note" id="result"></div>
    <h2>Little men</h2>
    <table id="men"><thead><tr><th>#</th><th>row,col</th><th>dir</th><th>A</th><th>B</th><th>BP</th><th>state</th></tr></thead><tbody></tbody></table>
    <h2>Pipes <span class="note">(click a pipe to outline its cells; cell 0 is the source end)</span></h2>
    <table id="pipes"><thead><tr><th>#</th><th>role</th><th>len</th><th>values by cell</th></tr></thead><tbody></tbody></table>
    <h2>Input still waiting</h2>
    <div class="stream" id="input"></div>
    <h2>Output so far <span class="note">(red bars mark round boundaries)</span></h2>
    <div class="stream" id="output"></div>
    <h2>Rounds</h2>
    <div class="stream" id="rounds"></div>
    <p class="note" id="trunc"></p>
  </aside>
</main>
<script id="trace" type="application/json">__TRACE__</script>
<script>
const T = JSON.parse(document.getElementById('trace').textContent);
const grid = T.grid, H = grid.length, W = H ? grid[0].length : 0;
const board = document.getElementById('board');
const cells = [];
const pipeOf = {};
T.pipes.forEach(p => p.cells.forEach(([r, c], i) => { pipeOf[r + ',' + c] = [p.id, i]; }));
for (let r = 0; r < H; r++) {
  const row = [];
  for (let c = 0; c < W; c++) {
    const s = document.createElement('span');
    const ch = grid[r][c];
    s.textContent = ch;
    s.dataset.ch = ch;
    if (T.walls[r][c] === 'w') s.classList.add('wall');
    board.appendChild(s);
    row.push(s);
  }
  board.appendChild(document.createTextNode('\n'));
  cells.push(row);
}
let idx = 0, selPipe = null, timer = null;
const fmt = v => (v === null || v === undefined) ? '·' : String(v);
function roundEnds() {
  const ends = []; let n = 0;
  T.rounds.forEach(r => { n += r.out.length; ends.push(n); });
  return ends;
}
const ENDS = roundEnds();
const INPUT_ENDS = (() => { const e = []; let n = 0; T.rounds.forEach(r => { n += r.in.length; e.push(n); }); return e; })();
const EXPECTED = T.rounds.flatMap(r => r.out.map(String));
function render() {
  const f = T.frames[idx];
  document.getElementById('tick').textContent = 'tick ' + f.t + '  (' + (idx + 1) + '/' + T.frames.length + ')';
  document.getElementById('stop').textContent = f.stop ? 'run ended: ' + f.stop : '';
  // reset board
  for (let r = 0; r < H; r++) for (let c = 0; c < W; c++) {
    const s = cells[r][c];
    s.className = s.classList.contains('wall') ? 'wall' : '';
    s.textContent = s.dataset.ch; s.title = '';
  }
  // pipes
  const ptb = document.querySelector('#pipes tbody'); ptb.innerHTML = '';
  T.pipes.forEach(p => {
    const vals = new Array(p.cells.length).fill(null);
    (f.pipes[String(p.id)] || []).forEach(([i, v]) => { vals[i] = v; });
    p.cells.forEach(([r, c], i) => {
      const s = cells[r][c];
      if (vals[i] !== null) { s.classList.add('pipefull'); s.title = 'pipe #' + p.id + ' cell ' + i + ' = ' + vals[i]; }
      if (selPipe === p.id) s.classList.add('pipesel');
    });
    const tr = document.createElement('tr'); tr.className = 'pipe' + (selPipe === p.id ? ' sel' : '');
    tr.innerHTML = '<td>' + p.id + '</td><td>' + p.role + '</td><td>' + p.cells.length + '</td><td>[' + vals.map(fmt).join(', ') + ']</td>';
    tr.onclick = () => { selPipe = (selPipe === p.id) ? null : p.id; render(); };
    ptb.appendChild(tr);
  });
  // men
  const mtb = document.querySelector('#men tbody'); mtb.innerHTML = '';
  f.men.forEach(([id, r, c, d, A, B, BP, st]) => {
    const s = cells[r][c];
    s.classList.add('man'); if (st !== 'running') s.classList.add(st);
    s.title = 'man #' + id + ' facing ' + d + ' A=' + A + ' B=' + B + ' BP=' + BP + ' (' + st + ')';
    const tr = document.createElement('tr');
    tr.innerHTML = '<td>' + id + '</td><td>' + (r + 1) + ',' + (c + 1) + '</td><td>' + d + '</td><td>' + A + '</td><td>' + B + '</td><td>' + BP + '</td><td>' + st + '</td>';
    mtb.appendChild(tr);
  });
  // input waiting
  const waiting = T.inputs.slice(f.consumed, f.fed).map(String);
  let inputHtml = waiting.length ? waiting.join(' ') : '<span class="note">(empty)</span>';
  const pendingRounds = T.rounds.filter(r => r.released === null || r.released > f.t).length;
  if (pendingRounds) inputHtml += ' <span class="note">· ' + pendingRounds + ' round(s) withheld by the harness</span>';
  document.getElementById('input').innerHTML = inputHtml;
  // output with round bars
  const out = T.outputs.slice(0, f.emitted).map(String);
  let html = '';
  out.forEach((v, i) => {
    const bad = EXPECTED.length && i < EXPECTED.length && EXPECTED[i] !== v;
    html += '<span class="' + (bad ? 'bad' : '') + '">' + v + '</span> ';
    if (ENDS.includes(i + 1)) html += '<span class="bar">|</span>';
  });
  document.getElementById('output').innerHTML = html || '<span class="note">(nothing yet)</span>';
  // rounds
  document.getElementById('rounds').innerHTML = T.rounds.length ? T.rounds.map((r, i) =>
    'round ' + (i + 1) + ': in [' + r.in.join(' ') + '] expect [' + r.out.join(' ') + '] · released at tick ' +
    (r.released === null ? '—' : r.released)).join('<br>') : '<span class="note">free run (no expected output)</span>';
}
function go(i) { idx = Math.max(0, Math.min(T.frames.length - 1, i)); render(); }
document.getElementById('first').onclick = () => go(0);
document.getElementById('prev').onclick = () => go(idx - 1);
document.getElementById('next').onclick = () => go(idx + 1);
document.getElementById('last').onclick = () => go(T.frames.length - 1);
document.getElementById('jump').onchange = e => {
  const t = Number(e.target.value); let k = T.frames.findIndex(f => f.t >= t); go(k < 0 ? T.frames.length - 1 : k);
};
document.getElementById('play').onclick = e => {
  if (timer) { clearInterval(timer); timer = null; e.target.textContent = 'play'; return; }
  e.target.textContent = 'pause';
  timer = setInterval(() => { if (idx >= T.frames.length - 1) { document.getElementById('play').click(); } else go(idx + 1); }, 200);
};
document.addEventListener('keydown', e => {
  if (e.target.tagName === 'INPUT') return;
  if (e.key === 'ArrowRight') go(idx + 1);
  else if (e.key === 'ArrowLeft') go(idx - 1);
  else if (e.key === 'Home') go(0);
  else if (e.key === 'End') go(T.frames.length - 1);
});
const R = T.result || {};
document.getElementById('result').textContent = R.summary || '';
document.getElementById('trunc').textContent = T.truncated ? 'Trace truncated: only the first ' + T.frames.length + ' frames were recorded (raise --max-frames).' : '';
go(0);
</script>
</body>
</html>
"""


def render_html(trace: dict, title: str) -> str:
    data = json.dumps(trace, separators=(",", ":"))
    # keep the JSON inert inside <script>: no "</" sequences
    data = data.replace("</", "<\\/")
    safe_title = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return TEMPLATE.replace("__TITLE__", safe_title).replace("__TRACE__", data)
