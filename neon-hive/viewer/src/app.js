/* Neon Hive replay viewer: browser UI (controls, file loading, record mode, video export). */
(function () {
'use strict';
const NH = window.NH;
const $ = id => document.getElementById(id);
const qs = new URLSearchParams(location.search);
const cv = $('cv'), ctx = cv.getContext('2d');
const stage = $('stage');
const STYLE = qs.get('style') === 'neon' ? 'neon' : 'paper';
document.body.classList.add(STYLE);
const PALETTE = STYLE === 'paper' ? NH.PAPER_COLORS : NH.DEFAULT_COLORS;

const st = {
  items: [],          // {name, bytes?, model?, method}
  cur: -1,
  model: null, r: null, S: 1,
  tau: 0, target: null, playing: false, tps: 3, endTime: -1, fade: 0.5,
  cam: qs.get('cam') === 'storm' || qs.get('cam') === 'fixed' ? qs.get('cam') : (STYLE === 'paper' ? 'storm' : 'fixed'), zoom: 1, panX: 0, panY: 0,
  numbers: qs.has('numbers') ? qs.get('numbers') === '1' : null, orders: qs.has('orders') ? qs.get('orders') !== '0' : STYLE === 'neon', bloom: qs.get('bloom') !== '0',
  rec: null,          // {t, tl, done, exporting}
  hover: -1, chartHover: null, chartDrag: false, dirty: true, lastUI: 0,
  colors: qs.get('colors') ? qs.get('colors').split(',').map(c => '#' + c.replace('#', '')) : null,
  tpsFixed: qs.has('tps') ? +qs.get('tps') : null,
  board: qs.get('board') === '3d' ? '3d' : '2d',
};

/* ---------------- sound (synthesised in sfx.js, played with Web Audio) ---------------- */
const snd = { on: qs.get('sound') !== '0', vol: 0.7, ac: null, master: null, dest: null, bufs: new Map(), ev: [], j: 0, prevTau: -1, lastTick: 0 };
try { const v = localStorage.getItem('nh.vol'); if (v != null) snd.vol = +v; const o = localStorage.getItem('nh.snd'); if (o != null && !qs.has('sound')) snd.on = o === '1'; } catch (e) {}
function audioInit() {
  if (snd.ac || !NH.Sfx) return snd.ac;
  const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return null;
  try { snd.ac = new AC(); } catch (e) { return null; }
  snd.master = snd.ac.createGain(); snd.master.gain.value = snd.on ? snd.vol : 0; snd.master.connect(snd.ac.destination);
  return snd.ac;
}
function audioResume() { const ac = audioInit(); if (ac && ac.state === 'suspended') ac.resume().catch(() => {}); }
function sfxBuffer(type, amt) {
  const key = type + ':' + (type === 'clash' ? Math.round(amt * 8) : 0);
  if (!snd.bufs.has(key)) { const a = NH.Sfx.make(type, amt), b = snd.ac.createBuffer(1, a.length, NH.Sfx.SR); b.getChannelData(0).set(a); snd.bufs.set(key, b); }
  return snd.bufs.get(key);
}
function sfxPlay(e) {
  if (!snd.on || !snd.ac || snd.ac.state !== 'running') return;
  const now = snd.ac.currentTime;
  if (e.type === 'tick') { if (now - snd.lastTick < 0.12) return; snd.lastTick = now; }
  const src = snd.ac.createBufferSource(); src.buffer = sfxBuffer(e.type, e.amt); src.connect(snd.master); src.start();
}
function sfxReset(tau) { snd.ev = st.model && NH.Sfx ? NH.Sfx.events(st.model) : []; sfxJump(tau || 0); }
function sfxJump(tau) { snd.prevTau = tau; snd.j = 0; while (snd.j < snd.ev.length && snd.ev[snd.j].tau <= tau) snd.j++; }
/** play every sound whose moment lies in (prevTau, tau]; anything else (a seek, a scrub) just moves the cursor */
function sfxAdvance(tau, playing) {
  if (!snd.ev.length) return;
  if (!playing || tau < snd.prevTau || tau - snd.prevTau > 3) { sfxJump(tau); return; }
  while (snd.j < snd.ev.length && snd.ev[snd.j].tau <= tau) { if (snd.ev[snd.j].tau > snd.prevTau) sfxPlay(snd.ev[snd.j]); snd.j++; }
  snd.prevTau = tau;
}
function setSound(on) {
  snd.on = on; if (on) audioResume();
  if (snd.master) snd.master.gain.setTargetAtTime(on ? snd.vol : 0, snd.ac.currentTime, 0.03);
  try { localStorage.setItem('nh.snd', on ? '1' : '0'); } catch (e) {}
  $('tSnd').classList.toggle('on', on);
}
window.addEventListener('pointerdown', audioResume, true);
window.addEventListener('keydown', audioResume, true);

/* ---------------- canvas sizing ---------------- */
function wantedScale() {
  if (qs.has('scale')) return Math.max(0.5, Math.min(3, +qs.get('scale') || 1));
  if (st.rec && st.rec.exporting) return 1;
  const r = cv.getBoundingClientRect();
  const dev = (r.width || 1920) * (window.devicePixelRatio || 1);
  return dev > 2300 ? 2 : 1;
}
function makeCanvas(w, h) { const c = document.createElement('canvas'); c.width = Math.max(1, w | 0); c.height = Math.max(1, h | 0); return c; }
function rebuildRenderer() {
  if (!st.model) return;
  st.S = wantedScale();
  cv.width = NH.W * st.S; cv.height = NH.H * st.S;
  const Cls = STYLE === 'paper' ? NH.PaperRenderer : NH.Renderer;
  st.r = new Cls(st.model, { makeCanvas, scale: st.S, colors: st.colors, board: st.board });
  st.dirty = true;
}
function fitCanvas() {
  const bar = document.body.classList.contains('rec') ? 0 : $('bar').offsetHeight;
  const W = window.innerWidth, H = window.innerHeight - bar;
  const s = Math.min(W / NH.W, H / NH.H);
  cv.style.width = Math.floor(NH.W * s) + 'px'; cv.style.height = Math.floor(NH.H * s) + 'px';
  stage.style.height = H + 'px';
  st.dirty = true;
}
let resizeT = 0;
window.addEventListener('resize', () => { fitCanvas(); clearTimeout(resizeT); resizeT = setTimeout(() => { if (st.model && wantedScale() !== st.S) rebuildRenderer(); }, 250); });

/* ---------------- messages ---------------- */
let msgT = 0;
function toast(text, ms) {
  const m = $('msg'); m.textContent = text; m.classList.add('on');
  clearTimeout(msgT); msgT = setTimeout(() => m.classList.remove('on'), ms || 3500);
}
function showError(e) { console.error(e); toast('打不开：' + (e && e.message ? e.message : e), 8000); }

/* ---------------- loading ---------------- */
async function addBytes(name, u8, select) {
  const item = { name, bytes: u8, model: null, method: '' };
  st.items.push(item);
  refreshList();
  if (select) await selectItem(st.items.length - 1);
}
async function ensureModel(item) {
  if (item.model) return item.model;
  const { text, method } = await NH.bytesToText(item.bytes);
  const raw = NH.parseReplay(text);
  item.model = NH.buildModel(raw); item.method = method;
  item.bytes = null;
  return item.model;
}
async function selectItem(i) {
  const item = st.items[i]; if (!item) return;
  try {
    $('loading').classList.add('on');
    await new Promise(r => setTimeout(r, 16));
    const m = await ensureModel(item);
    st.cur = i; st.model = m;
    st.tau = 0; st.target = null; st.playing = false; st.endTime = -1; st.zoom = 1; st.panX = st.panY = 0;
    st.tps = st.tpsFixed || (m.P <= 2 ? 3 : 5);
    $('speed').value = String(st.tps);
    if (![...$('speed').options].some(o => o.value === String(st.tps))) { const o = document.createElement('option'); o.value = o.textContent = String(st.tps); $('speed').appendChild(o); $('speed').value = String(st.tps); }
    rebuildRenderer();
    sfxReset(0);
    $('scrub').max = String(m.T);
    $('list').value = String(i);
    $('hint').classList.toggle('on', !st.rec);
    $('empty').classList.remove('on');
    const notes = [];
    if (item.method === 'js-inflate') notes.push('这个浏览器没有 DecompressionStream，已用内置解压器读取 .gz');
    for (const w of m.warnings) notes.push(w);
    if (notes.length) toast(notes.join('；'), 7000);
    updateUI(true);
  } catch (e) { showError(e); }
  finally { $('loading').classList.remove('on'); }
}
function refreshList() {
  const l = $('list'); l.innerHTML = '';
  st.items.forEach((it, i) => { const o = document.createElement('option'); o.value = String(i); o.textContent = it.name; l.appendChild(o); });
  l.style.display = st.items.length ? '' : 'none';
  if (st.cur >= 0) l.value = String(st.cur);
}
async function loadFiles(files) {
  const arr = [...files];
  arr.sort((a, b) => a.name.localeCompare(b.name));
  let first = true;
  for (const f of arr) {
    try { const buf = new Uint8Array(await f.arrayBuffer()); await addBytes(f.name, buf, first); first = false; }
    catch (e) { showError(e); }
  }
}
$('file').addEventListener('change', e => { loadFiles(e.target.files); e.target.value = ''; });
$('open').addEventListener('click', () => $('file').click());
$('list').addEventListener('change', e => selectItem(+e.target.value));
// drag & drop
let dragN = 0;
window.addEventListener('dragenter', e => { e.preventDefault(); dragN++; $('drop').classList.add('on'); });
window.addEventListener('dragleave', e => { e.preventDefault(); if (--dragN <= 0) { dragN = 0; $('drop').classList.remove('on'); } });
window.addEventListener('dragover', e => e.preventDefault());
window.addEventListener('drop', e => { e.preventDefault(); dragN = 0; $('drop').classList.remove('on'); if (e.dataTransfer && e.dataTransfer.files.length) loadFiles(e.dataTransfer.files); });

function b64ToBytes(b64) {
  const s = atob(b64.replace(/\s+/g, '')); const u = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
  return u;
}

/* ---------------- playback controls ---------------- */
function play() { if (!st.model) return; if (st.tau >= st.model.T - 1e-6) { st.tau = 0; st.endTime = -1; } st.target = null; st.playing = true; $('hint').classList.remove('on'); updateUI(true); }
function pause() { st.playing = false; updateUI(true); }
function toggle() { st.playing ? pause() : play(); }
function seek(t, tween) {
  if (!st.model) return;
  t = Math.max(0, Math.min(st.model.T, t));
  st.playing = false;
  if (tween) st.target = t; else { st.tau = t; st.target = null; }
  st.endTime = t >= st.model.T ? 3.5 : -1;
  st.dirty = true; updateUI(true);
}
function step(n) { if (!st.model) return; const base = st.target != null ? st.target : st.tau; seek(n > 0 ? Math.floor(base + 1e-6) + n : Math.ceil(base - 1e-6) + n, true); }
$('play').addEventListener('click', toggle);
$('first').addEventListener('click', () => seek(0));
$('last').addEventListener('click', () => seek(st.model ? st.model.T : 0));
$('prev').addEventListener('click', () => step(-1));
$('next').addEventListener('click', () => step(1));
$('scrub').addEventListener('input', e => seek(+e.target.value));
$('speed').addEventListener('change', e => { st.tps = +e.target.value; });
$('cam').value = st.cam;
$('cam').addEventListener('change', e => { st.cam = e.target.value; st.zoom = 1; st.panX = st.panY = 0; st.dirty = true; });
function syncToggles() {
  $('tNum').classList.toggle('on', numbersOn());
  $('tOrd').classList.toggle('on', st.orders);
  $('tBloom').classList.toggle('on', st.bloom);
  $('tSnd').classList.toggle('on', snd.on);
}
function numbersOn() { return st.numbers == null ? (STYLE === 'paper' || !!(st.model && st.model.P <= 2)) : st.numbers; }
$('tNum').addEventListener('click', () => { st.numbers = !numbersOn(); syncToggles(); st.dirty = true; });
$('tOrd').addEventListener('click', () => { st.orders = !st.orders; syncToggles(); st.dirty = true; });
$('tBloom').addEventListener('click', () => { st.bloom = !st.bloom; syncToggles(); st.dirty = true; });
$('tSnd').addEventListener('click', () => setSound(!snd.on));
$('vol').value = String(snd.vol);
$('vol').addEventListener('input', e => { snd.vol = +e.target.value; try { localStorage.setItem('nh.vol', String(snd.vol)); } catch (er) {} if (!snd.on && snd.vol > 0) setSound(true); else if (snd.master) snd.master.gain.setTargetAtTime(snd.vol, snd.ac.currentTime, 0.03); });
$('recBtn').addEventListener('click', () => startRecord(false));
$('expBtn').addEventListener('click', () => exportVideo());

function updateUI(force) {
  const now = performance.now();
  if (!force && now - st.lastUI < 80) return;
  st.lastUI = now;
  const m = st.model;
  $('play').textContent = st.playing ? '❚❚' : '▶';
  $('play').title = st.playing ? '暂停（空格）' : '播放（空格）';
  if (m) {
    $('scrub').value = String(st.tau);
    const k = Math.min(m.T, Math.floor(st.tau + 1e-6));
    $('turn').textContent = '回合 ' + (m.turnNo[k] || 0) + ' / ' + (m.turnNo[m.T] || m.T);
  } else $('turn').textContent = '—';
  syncToggles();
}

/* ---------------- record mode & export ---------------- */
function startRecord(exporting) {
  if (!st.model) { toast('先打开一个回放文件'); return null; }
  st.rec = { t: 0, tl: NH.recordTimeline(st.model, { tps: st.tpsFixed || undefined }), done: false, exporting: !!exporting, wait: exporting ? 0 : 0.8 };
  st.playing = false; st.hover = -1; $('tip').classList.remove('on');
  document.body.classList.add('rec');
  $('hint').classList.remove('on');
  if (!exporting && document.documentElement.requestFullscreen && !qs.has('record')) document.documentElement.requestFullscreen().catch(() => {});
  if (exporting || wantedScale() !== st.S) rebuildRenderer();
  fitCanvas();
  window.__NEONHIVE_DONE = false;
  audioResume(); sfxJump(-1);
  return st.rec;
}
function stopRecord() {
  if (!st.rec) return;
  const wasExport = st.rec.exporting;
  st.rec = null;
  document.body.classList.remove('rec');
  if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen().catch(() => {});
  fitCanvas();
  if (wasExport || wantedScale() !== st.S) rebuildRenderer();
  seek(st.model ? st.model.T : 0);
}
let recorder = null;
function pickMime() {
  if (typeof MediaRecorder === 'undefined') return null;
  for (const t of ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm;codecs=vp9', 'video/webm', 'video/mp4;codecs=avc1,mp4a.40.2', 'video/mp4'])
    if (MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(t)) return t;
  return '';
}
function exportVideo() {
  if (!st.model) { toast('先打开一个回放文件'); return; }
  const mime = pickMime();
  if (mime == null || !cv.captureStream) { toast('这个浏览器不支持直接导出视频，可以用录屏模式加录屏软件', 6000); return; }
  const rec = startRecord(true);
  if (!rec) return;
  const stream = cv.captureStream(60);
  const ac = audioInit();
  if (ac && snd.on) {
    if (!snd.dest) { snd.dest = ac.createMediaStreamDestination(); snd.master.connect(snd.dest); }
    for (const t of snd.dest.stream.getAudioTracks()) stream.addTrack(t);
  }
  const chunks = [];
  try { recorder = new MediaRecorder(stream, mime ? { mimeType: mime, videoBitsPerSecond: 16e6, audioBitsPerSecond: 192e3 } : { videoBitsPerSecond: 16e6 }); }
  catch (e) { stopRecord(); showError(e); return; }
  recorder.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data); };
  recorder.onstop = () => {
    $('expov').classList.remove('on');
    if (!chunks.length) { toast('没有录到画面'); return; }
    const type = recorder.mimeType || mime || 'video/webm';
    const blob = new Blob(chunks, { type });
    const m = st.model, ext = /mp4/.test(type) ? 'mp4' : 'webm';
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'neonhive_' + m.mode + '_seed' + m.seed + '_' + m.names.join('-vs-').replace(/[^\w\-一-龥]+/g, '_').slice(0, 60) + '.' + ext;
    document.body.appendChild(a); a.click(); a.remove();
    toast('视频已导出：' + a.download, 6000);
    recorder = null;
  };
  rec.onDone = () => { setTimeout(() => { if (recorder && recorder.state !== 'inactive') recorder.stop(); stopRecord(); }, 200); };
  rec.onAbort = () => { chunks.length = 0; if (recorder && recorder.state !== 'inactive') recorder.stop(); };
  $('expov').classList.add('on');
  recorder.start(500);
}
document.addEventListener('fullscreenchange', () => fitCanvas());

/* ---------------- map interaction ---------------- */
function toLogical(e) {
  const r = cv.getBoundingClientRect();
  return { x: (e.clientX - r.left) / r.width * NH.W, y: (e.clientY - r.top) / r.height * NH.H };
}
function inMap(p) { const L = st.r && st.r.layout.map; return L && p.x >= L.x && p.x <= L.x + L.w && p.y >= L.y && p.y <= L.y + L.h; }
let drag = null;
cv.addEventListener('mousemove', e => {
  if (!st.r || st.rec) return;
  const p = toLogical(e);
  if (drag) { st.panX = drag.px + (p.x - drag.x); st.panY = drag.py + (p.y - drag.y); st.dirty = true; return; }
  const ck = st.r.chartHit ? st.r.chartHit(p.x, p.y) : null;
  if (ck !== st.chartHover) { st.chartHover = ck; st.dirty = true; }
  cv.classList.toggle('chart', ck != null);
  if (st.chartDrag && ck != null) { seek(ck, false); }
  const i = inMap(p) ? st.r.pick(p.x, p.y, st.tau, view()) : -1;
  if (i !== st.hover) { st.hover = i; st.dirty = true; }
  const tip = $('tip');
  if (i >= 0) {
    const c = st.r.cellInfo(i, st.tau), m = st.model;
    let html = '<b>(' + c.q + ', ' + c.r + ')</b> 第 ' + c.ring + ' 圈';
    if (c.void) html += '<br>虚空（已塌陷）';
    else if (c.mountain) html += '<br>山';
    else {
      if (c.energy) html += ' · 能源格';
      const who = c.owner >= 0 ? '<span style="color:' + (st.colors && st.colors[c.owner] || PALETTE[c.owner]) + '">' + escapeHtml(m.names[c.owner]) + '</span>' : '中立';
      html += '<br>' + who + ' · 兵力 ' + c.troops;
    }
    tip.innerHTML = html;
    const sr = stage.getBoundingClientRect();
    tip.style.left = (e.clientX - sr.left + 14) + 'px'; tip.style.top = (e.clientY - sr.top + 14) + 'px';
    tip.classList.add('on');
  } else tip.classList.remove('on');
});
cv.addEventListener('mouseleave', () => { st.hover = -1; st.chartHover = null; st.chartDrag = false; $('tip').classList.remove('on'); st.dirty = true; drag = null; });
cv.addEventListener('mousedown', e => {
  if (!st.r || st.rec) return; const p = toLogical(e);
  const ck = st.r.chartHit ? st.r.chartHit(p.x, p.y) : null;
  if (ck != null) { st.chartDrag = true; seek(ck, true); return; }
  if (!inMap(p)) return; drag = { x: p.x, y: p.y, px: st.panX, py: st.panY }; cv.classList.add('drag'); });
window.addEventListener('mouseup', () => { drag = null; st.chartDrag = false; cv.classList.remove('drag'); });
cv.addEventListener('dblclick', () => { st.zoom = 1; st.panX = st.panY = 0; st.dirty = true; });
cv.addEventListener('wheel', e => {
  if (!st.r || st.rec) return;
  const p = toLogical(e); if (!inMap(p)) return;
  e.preventDefault();
  const L = st.r.layout.map, cx = L.x + L.w / 2, cy = L.y + L.h / 2;
  const z0 = st.zoom, z1 = Math.max(1, Math.min(8, z0 * Math.exp(-e.deltaY * 0.0015)));
  const ox = cx + st.panX, oy = cy + st.panY;
  st.panX = p.x - (p.x - ox) * (z1 / z0) - cx; st.panY = p.y - (p.y - oy) * (z1 / z0) - cy;
  if (z1 === 1) { st.panX = st.panY = 0; }
  st.zoom = z1; st.dirty = true;
}, { passive: false });
function escapeHtml(s) { return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }

/* ---------------- keyboard ---------------- */
const SPEEDS = [1, 2, 3, 4, 5, 6, 8, 12, 20];
window.addEventListener('keydown', e => {
  if (e.target && (e.target.tagName === 'INPUT' && e.target.type !== 'range' || e.target.tagName === 'SELECT')) return;
  if (st.rec) { if (e.key === 'Escape') { if (st.rec.onAbort) st.rec.onAbort(); stopRecord(); } return; }
  const k = e.key;
  if (k === ' ') { e.preventDefault(); toggle(); }
  else if (k === 'ArrowRight') { e.preventDefault(); step(e.shiftKey ? 10 : 1); }
  else if (k === 'ArrowLeft') { e.preventDefault(); step(e.shiftKey ? -10 : -1); }
  else if (k === 'Home') seek(0);
  else if (k === 'End') seek(st.model ? st.model.T : 0);
  else if (k === 'ArrowUp' || k === 'ArrowDown') {
    e.preventDefault();
    let i = SPEEDS.indexOf(st.tps); if (i < 0) i = 2;
    i = Math.max(0, Math.min(SPEEDS.length - 1, i + (k === 'ArrowUp' ? 1 : -1)));
    st.tps = SPEEDS[i]; $('speed').value = String(st.tps); toast('速度 ' + st.tps + ' 回合/秒', 1200);
  }
  else if (k === 'r' || k === 'R') startRecord(false);
  else if (k === 'n' || k === 'N') $('tNum').click();
  else if (k === 'm' || k === 'M') { setSound(!snd.on); toast(snd.on ? '音效开' : '音效关', 1000); }
  else if (k === 'o' || k === 'O') $('tOrd').click();
  else if ((k === 'b' || k === 'B') && STYLE === 'neon') $('tBloom').click();
  else if (k === 'c' || k === 'C') { st.cam = st.cam === 'fixed' ? 'storm' : 'fixed'; $('cam').value = st.cam; st.zoom = 1; st.panX = st.panY = 0; st.dirty = true; toast(st.cam === 'fixed' ? '固定镜头' : '跟随塌陷镜头', 1200); }
  else if (k === 'f' || k === 'F') { if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen().catch(() => {}); }
  else if (k === '0') { st.zoom = 1; st.panX = st.panY = 0; st.dirty = true; }
  else if (k === '?' || k === 'h' || k === 'H') $('help').classList.toggle('on');
});
$('helpBtn').addEventListener('click', () => $('help').classList.toggle('on'));
$('help').addEventListener('click', () => $('help').classList.remove('on'));

/* ---------------- main loop ---------------- */
function view() {
  return { tau: st.tau, cam: st.cam, zoom: st.zoom, panX: st.panX, panY: st.panY, fade: st.fade, numbers: st.numbers, orders: st.orders, bloom: st.bloom,
    endTime: st.endTime, intro: 0, reveal: false, hover: st.hover, chartHover: st.chartHover };
}
let last = performance.now();
function frame(now) {
  const dt = Math.min(0.1, Math.max(0, (now - last) / 1000)); last = now;
  if (st.r && st.model) {
    const m = st.model;
    if (st.rec) {
      const rc = st.rec;
      if (rc.wait > 0) { rc.wait -= dt; ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = STYLE === 'paper' ? '#F0EBE1' : '#000'; ctx.fillRect(0, 0, cv.width, cv.height); }
      else {
        if (!rc.done) rc.t += dt;
        if (rc.t >= rc.tl.total && !rc.done) { rc.done = true; rc.t = rc.tl.total; window.__NEONHIVE_DONE = true; if (rc.onDone) rc.onDone(); }
        const s = rc.tl.at(rc.t);
        sfxAdvance(s.intro > 0 && s.tau === 0 ? -1 : s.tau, true);
        st.r.render(ctx, { tau: s.tau, endTime: s.endTime, intro: s.intro, introT: s.introT, cam: st.cam, fade: 2, numbers: numbersOn(), orders: st.orders, bloom: st.bloom, reveal: true, recording: true });
        if (rc.exporting) $('expov').textContent = '正在导出视频 ' + rc.t.toFixed(1) + ' / ' + rc.tl.total.toFixed(1) + ' 秒 · 请让这个标签页保持在前台 · Esc 取消';
      }
    } else {
      let changed = st.dirty;
      if (st.playing) {
        st.tau += dt * st.tps;
        if (st.tau >= m.T) { st.tau = m.T; st.endTime = Math.max(0, st.endTime < 0 ? 0 : st.endTime + dt); }
        changed = true;
      } else if (st.target != null) {
        const d = st.target - st.tau, sp = Math.max(6, Math.abs(d) * 8) * dt;
        if (Math.abs(d) <= sp) { st.tau = st.target; st.target = null; } else st.tau += Math.sign(d) * sp;
        changed = true;
      } else if (st.tau >= m.T && st.endTime >= 0 && st.endTime < 8) { st.endTime += dt; changed = true; }
      sfxAdvance(st.tau, st.playing);
      const ft = st.playing ? 2 : 0.5;
      if (Math.abs(st.fade - ft) > 0.01) { st.fade += (ft - st.fade) * Math.min(1, dt * 5); changed = true; }
      // pulses (storm warning) keep animating while paused only if visible: cheap enough to just redraw at low rate
      if (changed || now - (st.lastDraw || 0) > 250) {
        st.r.render(ctx, view());
        st.lastDraw = now; st.dirty = false;
      }
      updateUI(false);
    }
  }
  requestAnimationFrame(frame);
}

/* ---------------- automation hook (deterministic capture by external tools) ---------------- */
window.neonhive = {
  loadBytes: (u8, name) => addBytes(name || 'replay', u8, true),
  model: () => st.model,
  /** Render the scripted video timeline at time t seconds; returns the total length in seconds. */
  renderAt: (t) => { if (!st.r) return 0; const tl = NH.recordTimeline(st.model, { tps: st.tpsFixed || undefined }); const s = tl.at(t); st.r.render(ctx, Object.assign({ cam: st.cam, fade: 2, numbers: numbersOn(), orders: st.orders, bloom: st.bloom, reveal: true, recording: true }, s)); return tl.total; },
  startRecord: () => startRecord(false),
};

/* ---------------- boot ---------------- */
async function boot() {
  fitCanvas();
  requestAnimationFrame(frame);
  // draw an idle title on the canvas until something is loaded
  ctx.fillStyle = STYLE === 'paper' ? '#F0EBE1' : '#03040a'; ctx.fillRect(0, 0, cv.width, cv.height);
  const demos = [];
  for (const id of ['demo-duel', 'demo-ffa']) {
    const el = $(id);
    if (el && el.textContent.trim().length > 100) demos.push({ name: el.getAttribute('data-name') || id, b64: el.textContent });
  }
  const src = qs.get('src');
  try {
    if (src) {
      const res = await fetch(src);
      if (!res.ok) throw new Error('读取 ' + src + ' 失败：HTTP ' + res.status);
      await addBytes(src.split('/').pop() || 'replay', new Uint8Array(await res.arrayBuffer()), true);
    }
    const want = qs.get('demo');
    const order = want === 'ffa' ? demos.slice().reverse() : demos;
    for (let i = 0; i < order.length; i++) await addBytes(order[i].name, b64ToBytes(order[i].b64), !src && i === 0);
  } catch (e) { showError(e); }
  if (!st.items.length) $('empty').classList.add('on');
  if (qs.get('record') === '1' && st.model) startRecord(false);
  else if (qs.get('autoplay') === '1' && st.model) play();
}
boot();
})();
