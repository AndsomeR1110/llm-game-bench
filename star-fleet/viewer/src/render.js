/* Star Fleet replay viewer · flat "paper" renderer (same look as the Neon Hive paper viewer).
 * Layout A: score board on top, the star map in the middle, player cards on both sides, the win curve at the bottom.
 * Draws on any CanvasRenderingContext2D (browser canvas or @napi-rs/canvas in Node). Pure function of the view:
 *   render(ctx, {tau, endTime, intro, introT, tps, zoom, panX, panY, hover, chartHover, recording, reveal, routes, labels}) */
(function (root) {
'use strict';
const SF = root.SF || (typeof require !== 'undefined' ? require('./core.js') : null);
const W = 1920, H = 1080, TWO_PI = Math.PI * 2;
const clamp = (x, a, b) => x < a ? a : x > b ? b : x;
const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const easeOut = t => 1 - Math.pow(1 - t, 3);
const lerp = (a, b, t) => a + (b - a) * t;
const hex2rgb = h => { h = String(h).replace('#', ''); if (h.length === 3) h = h.split('').map(c => c + c).join(''); const n = parseInt(h, 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const css = (c, a) => a == null || a >= 1 ? 'rgb(' + (c[0] | 0) + ',' + (c[1] | 0) + ',' + (c[2] | 0) + ')' : 'rgba(' + (c[0] | 0) + ',' + (c[1] | 0) + ',' + (c[2] | 0) + ',' + (+Math.max(0, a)).toFixed(3) + ')';
const fmt = n => { n = Math.round(n); if (n >= 100000) return Math.round(n / 1000) + 'k'; return n.toLocaleString('en-US'); };

SF.PAPER_COLORS = ['#3F6A9E', '#B85C45', '#5E8B5A', '#9A6FB0', '#B58A3C', '#3E8A8A', '#9E5C7A', '#6B6B6B'];
const PAPER = hex2rgb('#F0EBE1'), CARD = '#FAF7F1', INK = '#25231F', SOFT = '#857E72', RULE = '#DCD5C8', RED = '#A8473A';
const INKC = hex2rgb('#25231F'), NEUT = hex2rgb('#E3DCCF'), NEUT_EDGE = hex2rgb('#ABA190'), SUN = hex2rgb('#EBD49A');
const FONT = '"Inter","PingFang SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC","WenQuanYi Zen Hei",system-ui,sans-serif';
const F = (w, px) => w + ' ' + px + 'px ' + FONT;

function rrect(x, X, Y, w, h, r) {
  x.beginPath(); x.moveTo(X + r, Y); x.lineTo(X + w - r, Y); x.quadraticCurveTo(X + w, Y, X + w, Y + r); x.lineTo(X + w, Y + h - r);
  x.quadraticCurveTo(X + w, Y + h, X + w - r, Y + h); x.lineTo(X + r, Y + h); x.quadraticCurveTo(X, Y + h, X, Y + h - r); x.lineTo(X, Y + r); x.quadraticCurveTo(X, Y, X + r, Y); x.closePath();
}
function card(x, X, Y, w, h) { x.fillStyle = CARD; rrect(x, X, Y, w, h, 14); x.fill(); x.strokeStyle = RULE; x.lineWidth = 1; x.stroke(); }
function short(s, n) { s = String(s); let w = 0, out = ''; for (const ch of s) { w += ch.charCodeAt(0) > 255 ? 2 : 1; if (w > n) return out + '…'; out += ch; } return out; }
function wrap(x, text, X, Y, w, lh, maxLines) {
  const toks = String(text).match(/[A-Za-z0-9_.,:%\-+]+|\s+|[^\sA-Za-z0-9_.,:%\-+]/g) || [];
  let line = '', y = Y, n = 1;
  for (const tk of toks) {
    if (line && x.measureText(line + tk).width > w && !/^[，。、：；！？）)\s]/.test(tk)) {
      if (maxLines && n >= maxLines) { x.fillText(line.replace(/.$/, '…'), X, y); return y; }
      x.fillText(line, X, y); line = tk.trim() ? tk : ''; y += lh; n++;
    } else line += tk;
  }
  if (line) x.fillText(line, X, y); return y;
}
/** a little rng so effects look the same every time they are drawn */
function hash(a) { a = (a ^ 61) ^ (a >>> 16); a = a + (a << 3); a = a ^ (a >>> 4); a = Math.imul(a, 0x27d4eb2d); a = a ^ (a >>> 15); return (a >>> 0) / 4294967296; }

class Renderer {
  constructor(m, opts) {
    this.m = m; this.o = opts || {}; this.S = this.o.scale || 1; this.makeCanvas = this.o.makeCanvas;
    const cols = (this.o.colors && this.o.colors.length ? this.o.colors : []).concat(SF.PAPER_COLORS);
    this.rgb = []; for (let p = 0; p < Math.max(8, m.P); p++) this.rgb.push(hex2rgb(cols[p % cols.length]));
    this.hex = this.rgb.map(c => css(c));
    this.dark = this.rgb.map(c => css(mix(c, INKC, 0.35)));
    const P = m.P, T = m.T, NP = m.NP;
    this.layout = { map: { x: 400, y: 172, w: 1120, h: 712 }, chart: { x: 50, y: 890, w: 1820, h: 168 } };
    // rotate the map so seat 0's home sits on the left (duel) or upper left (more players), then fit it into the map area
    const h0 = m.planets[m.homes[0] != null ? m.homes[0] : 0];
    const want = P <= 2 ? Math.PI : Math.PI * 0.75;
    const base = want - (h0 ? Math.atan2(h0.y, h0.x) : 0), Lm = this.layout.map, pad = 50;
    const fit = rot => { const c = Math.cos(rot), sn = Math.sin(rot); let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      for (const q of m.planets) { const rx = q.x * c - q.y * sn, ry = q.x * sn + q.y * c; x0 = Math.min(x0, rx); x1 = Math.max(x1, rx); y0 = Math.min(y0, ry); y1 = Math.max(y1, ry); }
      return { rot, s: Math.min((Lm.w - 2 * pad) / Math.max(1, x1 - x0), (Lm.h - 2 * pad) / Math.max(1, y1 - y0)), x0, x1, y0, y1 }; };
    // turn the map a little (up to 50 degrees, home stays on its side) to use the wide map area best
    let best = fit(base);
    for (let d = -50; d <= 50; d += 2.5) { const f = fit(base + d * Math.PI / 180); if (f.s > best.s * 1.0005 + (Math.abs(d) > 1 ? 0.002 * best.s : 0)) best = f; }
    this.rot = best.rot; this.s = best.s;
    this.cx = Lm.x + Lm.w / 2 - this.s * (best.x0 + best.x1) / 2; this.cy = Lm.y + Lm.h / 2 + 4 + this.s * (best.y0 + best.y1) / 2;
    // seat of each player card: by where the home starts on screen
    this.slot = []; const used = new Set();
    for (let p = 0; p < P; p++) {
      const q = m.planets[m.homes[p]]; let sx = p === 0 ? -1 : 1, sy = -1;
      if (q) { const [a, b] = this.toScreen(...SF.planetXY(q, 0), null); sx = a < this.cx ? -1 : 1; sy = b < this.cy ? -1 : 1; }
      let k = P <= 2 ? (sx < 0 ? 0 : 1) : (sx < 0 ? (sy < 0 ? 0 : 1) : (sy < 0 ? 2 : 3));
      if (used.has(k)) for (let j = 0; j < 4; j++) if (!used.has(j)) { k = j; break; }
      used.add(k); this.slot[p] = k;
    }
    this.pr = m.planets.map(q => this.s * (q.radius || 2) * 1.5 + 5);
    this.chokeFort = m.planets.map((q, i) => q.kind === 'fortress' && !!(m.choke && m.choke[i]));
    // derived per-turn series
    this.adv = new Float32Array((T + 1) * P);
    for (let k = 0; k <= T; k++) { const a = this.advOf(Array.from({ length: P }, (_, p) => m.score[k * P + p])); for (let p = 0; p < P; p++) this.adv[k * P + p] = a[p]; }
    this.fleetsByStart = m.fleets.slice().sort((a, b) => a.t0 - b.t0);
    this.maxFleetSpan = Math.max(1, ...m.fleets.map(f => f.t1 - f.t0));
    this.landByTurn = new Map(); for (const L of m.landings) if (L.contested) { if (!this.landByTurn.has(L.k)) this.landByTurn.set(L.k, []); this.landByTurn.get(L.k).push(L); }
    this.flyCount = new Int16Array((T + 1) * P);
    for (const f of m.fleets) for (let k = f.t0 + 1; k < Math.min(T + 1, f.deadTurn); k++) this.flyCount[k * P + f.p]++;
    this.kindCount = new Int16Array((T + 1) * P * 3);
    const KI = { normal: 0, dock: 1, fortress: 2 };
    for (let k = 0; k <= T; k++) for (let i = 0; i < NP; i++) { const o = m.owner[k * NP + i]; if (o >= 0) this.kindCount[(k * P + o) * 3 + (KI[m.planets[i].kind] || 0)]++; }
    this.battleCount = new Int16Array(T + 1); { let c = 0, j = 0; const bs = m.battles; for (let k = 0; k <= T; k++) { while (j < bs.length && bs[j].k <= k) { c++; j++; } this.battleCount[k] = c; } }
    this.bigFleet = new Int16Array(T + 1); for (const f of m.fleets) for (let k = f.t0 + 1; k < Math.min(T + 1, f.deadTurn); k++) this.bigFleet[k] = Math.max(this.bigFleet[k], f.n0);
    this.noteCache = new Map();
    this.marks = this.buildMarks();
    if (this.makeCanvas) this.prepBackground();
  }

  /** players in the order the score board shows them (left to right) */
  order() {
    if (this._ord) return this._ord;
    const P = this.m.P, rank = [0, 1, 2, 3];
    return (this._ord = [...Array(P).keys()].sort((a, b) => (P <= 2 ? this.slot[a] - this.slot[b] : rank[this.slot[a]] - rank[this.slot[b]]) || a - b));
  }
  advOf(s) {
    const tot = s.reduce((a, b) => a + b, 0) || 1;
    if (s.length === 2) { const p = 0.5 + 0.5 * Math.tanh(5 * (s[0] - s[1]) / tot); return [p, 1 - p]; }
    return s.map(v => v / tot);
  }

  prepBackground() {
    const S = this.S, cv = this.makeCanvas(W * S, H * S), x = cv.getContext('2d');
    x.setTransform(S, 0, 0, S, 0, 0);
    x.fillStyle = css(PAPER); x.fillRect(0, 0, W, H);
    x.strokeStyle = 'rgba(120,105,80,0.06)'; x.lineWidth = 1;
    for (let g = 0; g <= W; g += 48) { x.beginPath(); x.moveTo(g + 0.5, 0); x.lineTo(g + 0.5, H); x.stroke(); }
    for (let g = 0; g <= H; g += 48) { x.beginPath(); x.moveTo(0, g + 0.5); x.lineTo(W, g + 0.5); x.stroke(); }
    this.bg = cv;
  }

  /* ---------- geometry ---------- */
  cam(view) { const z = view && view.zoom || 1; return { z, ox: this.cx + (view && view.panX || 0), oy: this.cy + (view && view.panY || 0) }; }
  toScreen(wx, wy, view) {
    const c = Math.cos(this.rot), s = Math.sin(this.rot), C = this.cam(view), k = this.s * C.z;
    return [C.ox + k * (wx * c - wy * s), C.oy - k * (wx * s + wy * c)];
  }
  /** a lane's two ends in screen space, pulled back from the planets so fleets never sit on top of a planet's number */
  laneEnds(a, b, view) {
    const m = this.m, z = this.cam(view).z, [ax, ay] = this.toScreen(...SF.planetXY(m.planets[a]), view), [bx, by] = this.toScreen(...SF.planetXY(m.planets[b]), view);
    const d = Math.hypot(bx - ax, by - ay) || 1, ux = (bx - ax) / d, uy = (by - ay) / d;
    const ra = Math.min(d * 0.3, this.pr[a] * Math.sqrt(z) + 8), rb = Math.min(d * 0.3, this.pr[b] * Math.sqrt(z) + 8);
    return [ax + ux * ra, ay + uy * ra, bx - ux * rb, by - uy * rb];
  }
  fleetScreen(f, tau, view) { const [sx, sy, ex, ey] = this.laneEnds(f.src, f.dst, view), u = clamp((tau - f.t0) / Math.max(1e-9, f.t1 - f.t0), 0, 1); return [sx + (ex - sx) * u, sy + (ey - sy) * u]; }
  battleScreen(b, view) { if (b.la < 0 || b.lb < 0) return this.toScreen(b.x, b.y, view); const [sx, sy, ex, ey] = this.laneEnds(b.la, b.lb, view); return [sx + (ex - sx) * b.at, sy + (ey - sy) * b.at]; }
  stateIndex(tau) { return clamp(Math.floor(tau + 1e-6), 0, this.m.T); }
  frac(tau) { const k = clamp(Math.ceil(tau - 1e-9), 0, this.m.T); const kp = Math.max(0, k - 1); return { k, kp, f: k === 0 ? 1 : sstep(0.05, 0.9, tau - kp), raw: k === 0 ? 1 : clamp(tau - kp, 0, 1) }; }
  statLerp(k, kp, f, p, j) { return lerp(this.m.statAt(kp, p, j), this.m.statAt(k, p, j), f); }
  scoreLerp(k, kp, f, p) { const P = this.m.P; return lerp(this.m.score[kp * P + p], this.m.score[k * P + p], f); }
  alive(p, k) { const e = this.m.eliminatedAt[p]; return e == null || e > k; }
  ranks(k) {
    const m = this.m, P = m.P;
    if (k >= m.T && m.end && m.end.ranks) return m.end.ranks;
    const s = []; for (let p = 0; p < P; p++) s.push([this.alive(p, k) ? m.score[k * P + p] : -1 - (m.eliminatedAt[p] || 0) * 1e-3, p]);
    s.sort((a, b) => b[0] - a[0]); const r = new Array(P); s.forEach(([v, p], i) => { r[p] = i > 0 && v === s[i - 1][0] ? r[s[i - 1][1]] : i + 1; }); return r;
  }
  /** owner colour of planet i at tau, fading through paper when it changes hands at the end of a turn */
  planetFill(i, tau) {
    const m = this.m, NP = m.NP, { k, kp, raw } = this.frac(tau);
    const a = m.owner[kp * NP + i], b = m.owner[k * NP + i];
    const col = o => o >= 0 ? this.rgb[o] : NEUT;
    if (a === b) return { rgb: col(b), owner: b };
    const u = sstep(0.82, 1.0, raw);
    return { rgb: u < 0.5 ? mix(col(a), PAPER, u * 2) : mix(PAPER, col(b), u * 2 - 1), owner: u < 0.5 ? a : b };
  }
  planetShips(i, tau) {
    const m = this.m, NP = m.NP, { k, kp, raw } = this.frac(tau);
    if (k === 0) return m.ships[i];
    const out = m.launchOut[k * NP + i], s0 = m.ships[kp * NP + i] - out * sstep(0, 0.08, raw), s1 = m.ships[k * NP + i];
    return lerp(s0, s1, sstep(0.8, 1.0, raw));
  }
  aliveFleets(tau) {
    const out = [], arr = this.fleetsByStart, lo = tau - this.maxFleetSpan - 1;
    for (let j = arr.length - 1; j >= 0; j--) { const f = arr[j]; if (f.t0 > tau) continue; if (f.t0 < lo) break; if (tau < f.end) out.push(f); }
    return out;
  }
  effDur(view) { const tps = view && view.tps || 4; return clamp(0.55 * tps, 1.2, 3.2); }
  /** keep floating labels from piling on each other: returns a free y (moving up), or null */
  place(X, Y, w, h) {
    const L = this.lab || (this.lab = []);
    for (let t = 0; t < 20; t++) {
      const y = t < 9 ? Y - t * (h / 2 + 3) : Y + (t - 8) * (h / 2 + 3); let hit = false;
      const M = this.layout.map; if (y - h / 2 < M.y - 4 || y + h / 2 > M.y + M.h) continue;
      for (const r of L) if (Math.abs(r[0] - X) < (r[2] + w) / 2 + 2 && Math.abs(r[1] - y) < (r[3] + h) / 2 + 1) { hit = true; break; }
      if (!hit) { L.push([X, y, w, h]); return y; }
    }
    return null;
  }

  /* ---------- main ---------- */
  render(ctx, view) {
    const m = this.m, S = this.S, tau = clamp(view.tau, 0, m.T);
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
    if (this.bg) ctx.drawImage(this.bg, 0, 0); else { ctx.fillStyle = css(PAPER); ctx.fillRect(0, 0, W * S, H * S); }
    ctx.setTransform(S, 0, 0, S, 0, 0);
    ctx.textBaseline = 'alphabetic'; ctx.lineCap = 'butt'; ctx.lineJoin = 'miter';
    this.drawMap(ctx, tau, view);
    this.drawHUD(ctx, tau, view);
    if (view.endTime != null && view.endTime >= 0 && tau >= m.T - 1e-6) this.drawVictory(ctx, view.endTime);
    if (view.intro > 0) this.drawIntro(ctx, view.intro, view.introT || 0);
    ctx.restore();
  }

  drawMap(x, tau, view) {
    const m = this.m, L = this.layout.map, C = this.cam(view), z = C.z;
    x.save();
    x.beginPath(); x.rect(L.x - 20, L.y - 6, L.w + 40, L.h + 4); x.clip();
    this.lab = [];
    const fleets = this.aliveFleets(tau);
    const pos = m.planets.map(q => this.toScreen(...SF.planetXY(q, tau), view));
    this.pos = pos;
    // planets count as taken space, so floating labels go around them
    for (let i = 0; i < m.NP; i++) { const r = this.pr[i] * Math.sqrt(C.z) + 4; this.lab.push([pos[i][0], pos[i][1], 2 * r, 2 * r]); }
    // the lane network under everything, then the lanes fleets are on
    this.drawLanes(x, tau, view, pos);
    if (view.routes !== false) this.drawRoutes(x, fleets, tau, view);
    this.drawThreats(x, fleets, tau, view);
    for (let i = 0; i < m.NP; i++) this.drawPlanet(x, i, pos[i][0], pos[i][1], tau, view);
    this.drawDecay(x, tau, view, pos);
    this.drawLandings(x, tau, view, pos);
    // fleets on top
    this.fleetDraw = [];
    for (const f of fleets) this.drawFleet(x, f, tau, view);
    this.drawBattles(x, tau, view);
    if (view.labels !== false) for (const d of this.fleetDraw) this.drawFleetLabel(x, d);
    if (view.hover && view.hover.kind) this.drawHover(x, view.hover, tau, view);
    x.restore();
    this.drawMapLegend(x, tau, view);
  }

  /** lanes: thin grey when neutral, the owner's colour inside one player's territory, two colours with an ink bar where two players meet (the front) */
  drawLanes(x, tau, view, pos) {
    const m = this.m, z = this.cam(view).z;
    const own = m.planets.map((q, i) => this.planetFill(i, tau));
    const gar = m.planets.map((q, i) => this.planetShips(i, tau));
    x.lineCap = 'round';
    const front = [];
    for (let j = 0; j < m.lanes.length; j++) {
      const l = m.lanes[j], [ax, ay] = pos[l.a], [bx, by] = pos[l.b], d = Math.hypot(bx - ax, by - ay) || 1;
      const ux = (bx - ax) / d, uy = (by - ay) / d, ra = this.pr[l.a] * Math.sqrt(z) + 2, rb = this.pr[l.b] * Math.sqrt(z) + 2;
      const sx = ax + ux * ra, sy = ay + uy * ra, ex = bx - ux * rb, ey = by - uy * rb, mx = (sx + ex) / 2, my = (sy + ey) / 2;
      const oa = own[l.a].owner, ob = own[l.b].owner;
      const half = (X0, Y0, X1, Y1, o, w, a) => { x.strokeStyle = o >= 0 ? css(own[o === oa ? l.a : l.b].rgb, a) : 'rgba(120,105,80,0.42)'; x.lineWidth = w; x.beginPath(); x.moveTo(X0, Y0); x.lineTo(X1, Y1); x.stroke(); };
      if (oa < 0 && ob < 0) { x.strokeStyle = 'rgba(120,105,80,0.40)'; x.lineWidth = 2; x.beginPath(); x.moveTo(sx, sy); x.lineTo(ex, ey); x.stroke(); }
      else if (oa === ob) { x.strokeStyle = css(own[l.a].rgb, 0.5); x.lineWidth = 3.2; x.beginPath(); x.moveTo(sx, sy); x.lineTo(ex, ey); x.stroke(); }
      else {
        const fr = oa >= 0 && ob >= 0;
        half(sx, sy, mx, my, oa, oa >= 0 ? (fr ? 4.2 : 3.2) : 2, oa >= 0 ? (fr ? 0.85 : 0.5) : 0.4);
        half(mx, my, ex, ey, ob, ob >= 0 ? (fr ? 4.2 : 3.2) : 2, ob >= 0 ? (fr ? 0.85 : 0.5) : 0.4);
        if (fr) front.push([mx, my, ux, uy, Math.min(gar[l.a], gar[l.b])]);
      }
    }
    // front ticks: an ink bar across the lane; a double bar where both sides have big stacks facing each other
    for (const [mx, my, ux, uy, g] of front) {
      const nx = -uy, ny = ux, L = 8;
      x.strokeStyle = INK; x.lineWidth = 2.6;
      const bars = g >= 150 ? [-3.2, 3.2] : [0];
      for (const o of bars) { x.beginPath(); x.moveTo(mx + ux * o - nx * L, my + uy * o - ny * L); x.lineTo(mx + ux * o + nx * L, my + uy * o + ny * L); x.stroke(); }
    }
    x.lineCap = 'butt';
  }

  drawPlanet(x, i, X, Y, tau, view) {
    const m = this.m, q = m.planets[i], z = this.cam(view).z, r = this.pr[i] * Math.sqrt(z);
    const { rgb, owner } = this.planetFill(i, tau);
    const edge = owner >= 0 ? mix(rgb, INKC, 0.38) : NEUT_EDGE;
    // home: dashed ring in the original owner's colour
    if (q.home_of >= 0) {
      x.save(); x.setLineDash([4, 4]); x.strokeStyle = css(this.rgb[q.home_of], 0.85); x.lineWidth = 2;
      x.beginPath(); x.arc(X, Y, r + (this.chokeFort[i] ? 16 : q.kind === 'fortress' ? 11 : 7), 0, TWO_PI); x.stroke(); x.restore();
    }
    if (q.kind === 'dock') {
      // gear teeth
      x.fillStyle = css(edge); const nT = 8, rot = 0.2;
      for (let j = 0; j < nT; j++) {
        const a = rot + j * TWO_PI / nT; x.save(); x.translate(X + Math.cos(a) * (r + 1.5), Y + Math.sin(a) * (r + 1.5)); x.rotate(a);
        x.fillRect(-2.5, -3.2, 5.5, 6.4); x.restore();
      }
    }
    if (this.chokeFort[i]) {
      // chokepoint fortress: a heavy ink wall with battlements, so the map's gates stand out whoever holds them
      x.strokeStyle = INK; x.lineWidth = 4.5;
      x.beginPath(); x.arc(X, Y, r + 5, 0, TWO_PI); x.stroke();
      x.fillStyle = INK;
      for (let j = 0; j < 8; j++) { const a = j * TWO_PI / 8 + Math.PI / 8; x.save(); x.translate(X + Math.cos(a) * (r + 8.5), Y + Math.sin(a) * (r + 8.5)); x.rotate(a); x.fillRect(-2, -4, 5.5, 8); x.restore(); }
      x.strokeStyle = css(edge); x.lineWidth = 2; x.beginPath(); x.arc(X, Y, r + 1.5, 0, TWO_PI); x.stroke();
    } else if (q.kind === 'fortress') {
      x.strokeStyle = css(edge); x.lineWidth = 3.2;
      x.beginPath(); x.arc(X, Y, r + 4.2, 0, TWO_PI); x.stroke();
      // battlement notches
      x.fillStyle = css(edge);
      for (let j = 0; j < 6; j++) { const a = j * TWO_PI / 6 - Math.PI / 2; x.save(); x.translate(X + Math.cos(a) * (r + 6.4), Y + Math.sin(a) * (r + 6.4)); x.rotate(a); x.fillRect(-1.5, -3.5, 4, 7); x.restore(); }
    }
    x.fillStyle = css(rgb); x.beginPath(); x.arc(X, Y, r, 0, TWO_PI); x.fill();
    x.strokeStyle = css(edge); x.lineWidth = 1.4; x.stroke();
    // garrison number
    const n = Math.round(this.planetShips(i, tau));
    let fs = Math.round(clamp(r * 0.8, 11, 22)), txt = n >= 10000 ? Math.round(n / 1000) + 'k' : String(n);
    x.font = F(700, fs); while (fs > 9 && x.measureText(txt).width > r * 1.86) { fs--; x.font = F(700, fs); }
    x.textAlign = 'center'; x.textBaseline = 'middle';
    x.fillStyle = owner >= 0 ? CARD : '#6E675B';
    x.fillText(txt, X, Y + 0.5);
    // garrison cap reached: a small bar under the planet
    const dn = tau > 0 && owner >= 0 ? this.decayOn(i, this.decayTurnAt(tau)) : 0;
    if (dn > 0) { /* the leak and its '−n' are drawn by drawDecay */ }
    else if (n >= (q.cap || 1e9) && owner >= 0) { x.fillStyle = css(edge); x.font = F(700, 10); x.fillText('满', X + r + 7, Y - r + 2); }
    x.textBaseline = 'alphabetic';
  }

  /** ships lost to over-cap decay on planet i in turn k (0 if none) */
  decayOn(i, k) { const a = this.m.decayByTurn && this.m.decayByTurn[k]; if (!a) return 0; for (const d of a) if (d.planet === i) return d.n; return 0; }
  /** the turn whose decay is showing at time tau: turn k plays out over (k-1, k] */
  decayTurnAt(tau) { return clamp(Math.ceil(tau - 1e-9), 1, this.m.T); }
  /** over-cap decay: faded little ships drifting off the planet and thinning out, more of them the more it loses. Calm, no flashing. */
  drawDecay(x, tau, view, pos) {
    const m = this.m; if (!m.decayByTurn || tau <= 0) return;
    const k = this.decayTurnAt(tau), arr = m.decayByTurn[k]; if (!arr) return;
    const z = this.cam(view).z, e = tau - (k - 1);
    for (const d of arr) {
      const i = d.planet, o = d.p; if (o < 0) continue;
      const [X, Y] = pos[i], r = this.pr[i] * Math.sqrt(z);
      // fade in when the decay starts and out when it stops, so a run of decaying turns reads as one steady leak
      let a = 1; if (!this.decayOn(i, k - 1)) a *= sstep(0, 0.25, e); if (k >= m.T || !this.decayOn(i, k + 1)) a *= 1 - sstep(0.75, 1, e);
      if (a <= 0.01) continue;
      const dir = this.leakDir(i);
      const c = this.rgb[o], cnt = clamp(Math.round(d.n / 2), 3, 12), reach = (26 + Math.min(26, d.n)) * Math.sqrt(z);
      for (let j = 0; j < cnt; j++) {
        const ph = (tau * 0.22 + j / cnt) % 1;
        const ang = dir + 0.42 * Math.sin(j * 2.39 + i), rr = r + 5 + ph * reach;
        const px = X + Math.cos(ang) * rr, py = Y + Math.sin(ang) * rr;
        x.save(); x.translate(px, py); x.rotate(ang); x.globalAlpha = a * Math.pow(1 - ph, 0.6) * sstep(0, 0.06, ph);
        x.fillStyle = css(mix(c, NEUT_EDGE, sstep(0.2, 0.9, ph))); const sz = 1.25 - 0.45 * ph;
        x.beginPath(); x.moveTo(4.6 * sz, 0); x.lineTo(-3.4 * sz, -2.9 * sz); x.lineTo(-2 * sz, 0); x.lineTo(-3.4 * sz, 2.9 * sz); x.closePath(); x.fill(); x.restore();
      }
      // '−n' at the end of the leak
      const tx = X + Math.cos(dir) * (r + reach + 14), ty = Y + Math.sin(dir) * (r + reach + 14);
      x.font = F(700, 12); const tw = x.measureText('−' + d.n).width + 4; let free = true;
      for (const b of this.lab) if (Math.abs(b[0] - tx) < (b[2] + tw) / 2 && Math.abs(b[1] - ty) < (b[3] + 14) / 2) { free = false; break; }
      if (free) {
        this.lab.push([tx, ty, tw, 14]);
        x.globalAlpha = a; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = css(mix(c, INKC, 0.45));
        x.fillText('−' + d.n, tx, ty); x.textBaseline = 'alphabetic';
      }
      x.globalAlpha = 1;
    }
  }
  /** the direction with the widest gap between a planet's lanes, so leaking ships never look like a fleet on a lane */
  leakDir(i) {
    const c = this.leakCache || (this.leakCache = {}); if (c[i] != null) return c[i];
    const m = this.m, q = m.planets[i], P0 = this.pos[i];
    const angs = m.adj[i].map(([j]) => { const P1 = this.pos[j]; return Math.atan2(P1[1] - P0[1], P1[0] - P0[0]); }).sort((a, b) => a - b);
    let best = -Math.PI / 2;
    if (angs.length) { let gap = -1; for (let t = 0; t < angs.length; t++) { const a0 = angs[t], a1 = t + 1 < angs.length ? angs[t + 1] : angs[0] + TWO_PI; if (a1 - a0 > gap) { gap = a1 - a0; best = (a0 + a1) / 2; } } }
    return (c[i] = best);
  }

  drawRoutes(x, fleets, tau, view) {
    for (const f of fleets) {
      const a = sstep(f.t0, f.t0 + 0.25, tau);
      const [px, py] = this.fleetScreen(f, tau, view), [tx, ty] = this.laneEnds(f.src, f.dst, view).slice(2);
      // the road ahead: dashed
      x.strokeStyle = css(this.rgb[f.p], 0.7 * a); x.lineWidth = 2.4; x.setLineDash([5, 6]);
      x.beginPath(); x.moveTo(px, py); x.lineTo(tx, ty); x.stroke(); x.setLineDash([]);
      // the last stretch behind: a short solid streak (longer streak = faster fleet)
      const [bx, by] = this.fleetScreen(f, Math.max(f.t0, tau - 1.2), view);
      const g = x.createLinearGradient ? x.createLinearGradient(bx, by, px, py) : null;
      if (g) { g.addColorStop(0, css(this.rgb[f.p], 0)); g.addColorStop(1, css(this.rgb[f.p], 0.55 * a)); x.strokeStyle = g; } else x.strokeStyle = css(this.rgb[f.p], 0.4 * a);
      x.lineWidth = 2.4; x.lineCap = 'round'; x.beginPath(); x.moveTo(bx, by); x.lineTo(px, py); x.stroke(); x.lineCap = 'butt';
    }
  }

  /** hostile fleets due within a few turns: corner brackets around the target in the attacker's colour */
  drawThreats(x, fleets, tau, view) {
    const m = this.m, NP = m.NP, z = this.cam(view).z, ks = this.stateIndex(tau);
    const inc = new Map();
    for (const f of fleets) {
      if (f.endKind === 'battle' && f.end < f.t1) { if (f.end - tau > 0) { /* still flying, may be caught later */ } }
      const own = m.owner[ks * NP + f.dst]; if (own === f.p) continue;
      const eta = f.t1 - tau; if (eta > 4) continue;
      const n = SF.fleetShipsAt(f, tau);
      const e = inc.get(f.dst) || { by: new Map(), eta: 9, tot: 0 }; e.by.set(f.p, (e.by.get(f.p) || 0) + n); e.eta = Math.min(e.eta, eta); e.tot += n; inc.set(f.dst, e);
    }
    for (const [i, e] of inc) {
      const q = m.planets[i], [X, Y] = this.toScreen(...SF.planetXY(q, tau), view), r = this.pr[i] * Math.sqrt(z) + (this.chokeFort[i] ? 19 : q.kind === 'fortress' ? 15 : q.home_of >= 0 ? 12 : 9);
      let best = -1, bn = -1; for (const [p, n] of e.by) if (n > bn) { bn = n; best = p; }
      const a = 0.35 + 0.65 * sstep(4, 0.5, e.eta);
      x.strokeStyle = css(this.rgb[best], a); x.lineWidth = 2.2;
      const L = 7;
      for (let j = 0; j < 4; j++) {
        const sx = j % 2 ? 1 : -1, sy = j < 2 ? -1 : 1, cx = X + sx * r, cy = Y + sy * r;
        x.beginPath(); x.moveTo(cx - sx * L, cy); x.lineTo(cx, cy); x.lineTo(cx, cy - sy * L); x.stroke();
      }
      if (e.by.size > 1) { // several attackers: a second, smaller bracket in the next colour
        let p2 = -1, n2 = -1; for (const [p, n] of e.by) if (p !== best && n > n2) { n2 = n; p2 = p; }
        x.strokeStyle = css(this.rgb[p2], a); const r2 = r - 4;
        for (let j = 0; j < 4; j++) { const sx = j % 2 ? 1 : -1, sy = j < 2 ? -1 : 1, cx = X + sx * r2, cy = Y + sy * r2; x.beginPath(); x.moveTo(cx - sx * 4, cy); x.lineTo(cx, cy); x.lineTo(cx, cy - sy * 4); x.stroke(); }
      }
    }
  }

  /** a fleet: a little arrow-shaped flock of triangles, more triangles for more ships */
  drawFleet(x, f, tau, view) {
    const n = SF.fleetShipsAt(f, tau); if (n <= 0) return;
    const [X, Y] = this.fleetScreen(f, tau, view), [sx0, sy0, tx, ty] = this.laneEnds(f.src, f.dst, view);
    let ang = Math.atan2(ty - sy0, tx - sx0); if (!isFinite(ang)) ang = 0;
    const z = this.cam(view).z, k = clamp(Math.ceil(Math.sqrt(n) * 1.2), 1, 14);
    const appear = sstep(f.t0, f.t0 + 0.3, tau);
    const sz = (6.2 + Math.min(2, n / 40)) * Math.min(1.6, Math.sqrt(z)), gap = sz * 1.45;
    x.save(); x.translate(X, Y); x.rotate(ang); x.globalAlpha = appear;
    const fill = this.hex[f.p], edge = this.dark[f.p];
    for (let j = 0; j < k; j++) {
      let bx = 0, by = 0;
      if (j > 0) { const row = Math.ceil(j / 2), side = j % 2 ? -1 : 1; bx = -row * gap; by = side * row * gap * 0.62; }
      x.beginPath(); x.moveTo(bx + sz, by); x.lineTo(bx - sz * 0.75, by - sz * 0.62); x.lineTo(bx - sz * 0.45, by); x.lineTo(bx - sz * 0.75, by + sz * 0.62); x.closePath();
      x.fillStyle = fill; x.fill(); x.strokeStyle = edge; x.lineWidth = 0.9; x.stroke();
    }
    x.restore();
    const rows = Math.ceil((k - 1) / 2);
    this.fleetDraw.push({ f, n, X, Y, ang, a: appear, back: rows * gap, wing: rows * gap * 0.62 + sz });
  }
  drawFleetLabel(x, d) {
    if (d.a < 0.2) return;
    // put the number beside the flock, on the side away from the travel direction's normal pointing up
    let nx = -Math.sin(d.ang), ny = Math.cos(d.ang); if (ny < 0) { nx = -nx; ny = -ny; }
    const cx = d.X - Math.cos(d.ang) * d.back * 0.5, cy = d.Y - Math.sin(d.ang) * d.back * 0.5;
    const off = d.wing + 9, tx = cx + nx * off, ty = cy + ny * off;
    if (this.lab) for (const r of this.lab) if (Math.abs(r[0] - tx) < r[2] / 2 + 8 && Math.abs(r[1] - ty) < r[3] / 2 + 7) return;
    x.globalAlpha = d.a; x.font = F(700, 12); x.textAlign = 'center'; x.textBaseline = 'middle';
    x.lineWidth = 3; x.strokeStyle = 'rgba(240,235,225,0.9)'; x.strokeText(String(d.n), tx, ty);
    x.fillStyle = this.dark[d.f.p]; x.fillText(String(d.n), tx, ty);
    x.globalAlpha = 1; x.textBaseline = 'alphabetic';
  }

  /** space encounters: two flocks collide, a burst ring, debris flying apart, the losses floating up */
  drawBattles(x, tau, view) {
    const m = this.m, D = this.effDur(view), z = this.cam(view).z;
    for (let j = 0; j < m.battles.length; j++) {
      const b = m.battles[j], e = tau - b.tau;
      if (e < -0.35 || e > D * 1.3) continue;
      const [X, Y] = this.battleScreen(b, view), big = clamp(Math.sqrt(b.d) / 4.2, 0.4, 1.2) * Math.sqrt(z);
      if (e < 0) { // the moment before: a thin ring tightening onto the meeting point
        const u = 1 + e / 0.35; x.strokeStyle = css(INKC, 0.35 * u); x.lineWidth = 1.2; x.beginPath(); x.arc(X, Y, 30 * big * (1.6 - u), 0, TWO_PI); x.stroke(); continue;
      }
      const u = clamp(e / D, 0, 1);
      // the lane they met on: a thick ink stroke along it, both ways from the meeting point, fading
      const pa = this.pos && this.pos[b.la], pb = this.pos && this.pos[b.lb];
      let lx = 1, lyy = 0;
      if (pa && pb) { const dd = Math.hypot(pb[0] - pa[0], pb[1] - pa[1]) || 1; lx = (pb[0] - pa[0]) / dd; lyy = (pb[1] - pa[1]) / dd;
        const len = Math.min(dd * 0.45, 70 * big + 20);
        x.strokeStyle = css(INKC, 0.75 * (1 - sstep(0.15, 0.9, u))); x.lineWidth = 7 * big * (1 - u * 0.5); x.lineCap = 'round';
        x.beginPath(); x.moveTo(X - lx * len, Y - lyy * len); x.lineTo(X + lx * len, Y + lyy * len); x.stroke(); x.lineCap = 'butt'; }
      // flat filled disc that fades (no flash): paper-coloured centre, ink ring
      x.fillStyle = css(mix(PAPER, INKC, 0.08), 0.9 * (1 - sstep(0.2, 1, u))); x.beginPath(); x.arc(X, Y, (10 + 26 * easeOut(u)) * big, 0, TWO_PI); x.fill();
      x.strokeStyle = css(INKC, 0.85 * (1 - u)); x.lineWidth = 3.2 * (1 - u) + 0.6; x.beginPath(); x.arc(X, Y, (12 + 40 * easeOut(u)) * big, 0, TWO_PI); x.stroke();
      // star burst: short ink spikes
      x.strokeStyle = css(INKC, 0.9 * (1 - sstep(0, 0.55, u))); x.lineWidth = 2.4; x.lineCap = 'round';
      for (let s = 0; s < 10; s++) { const a = s * TWO_PI / 10 + hash(j * 31 + s) * 0.4, r1 = (6 + 18 * easeOut(u)) * big, r2 = r1 + (10 + 10 * hash(j * 7 + s)) * big * (1 - u * 0.6); x.beginPath(); x.moveTo(X + Math.cos(a) * r1, Y + Math.sin(a) * r1); x.lineTo(X + Math.cos(a) * r2, Y + Math.sin(a) * r2); x.stroke(); }
      x.lineCap = 'butt';
      // debris: little triangles of both colours spinning away
      // each side's wreckage flies back the way it came, along the lane
      const back = f => { if (!f || !this.pos) return null; const s0 = this.pos[f.src], d0 = this.pos[f.dst]; return Math.atan2(s0[1] - d0[1], s0[0] - d0[0]); };
      const sides = [[b.pa, b.na, back(b.fa)], [b.pb, b.nb, back(b.fb)]];
      for (let s = 0; s < 2; s++) {
        const [p, n, ba] = sides[s]; if (p < 0) continue;
        const cnt = clamp(Math.round(Math.min(n, b.d) * 0.9) + 2, 3, 12);
        for (let q = 0; q < cnt; q++) {
          const h1 = hash(j * 97 + s * 13 + q), h2 = hash(j * 53 + s * 29 + q * 3);
          const a = (ba != null ? ba : (s ? Math.PI : 0)) + (h1 - 0.5) * 1.5, d = (8 + 46 * h2) * easeOut(u) * big + 4;
          const px = X + Math.cos(a) * d, py = Y + Math.sin(a) * d, sz = 4.2 * (1 - u * 0.5);
          x.save(); x.translate(px, py); x.rotate(a + u * (h2 > 0.5 ? 5 : -5)); x.globalAlpha = 1 - sstep(0.45, 1, u);
          x.beginPath(); x.moveTo(sz, 0); x.lineTo(-sz * 0.7, -sz * 0.6); x.lineTo(-sz * 0.7, sz * 0.6); x.closePath(); x.fillStyle = this.hex[p]; x.fill(); x.restore();
        }
      }
      x.globalAlpha = 1;
      // the score of the clash, floating up
      const la = (1 - sstep(0.8, 1.25, e / D)) * sstep(0, 0.12, u);
      let ly = Y - 30 * big - 14;
      x.font = F(800, 16);
      const t1 = String(b.na), t2 = String(b.nb), w1 = x.measureText(t1).width, w2 = x.measureText(t2).width, wm = 14, tw = w1 + w2 + wm + 20;
      if (la > 0.02) ly = this.place(X, ly - 8, tw, 44); else ly = null;
      if (ly != null) {
        ly += 8;
        x.globalAlpha = la; x.textBaseline = 'middle';
        if (Math.abs(ly - (Y - 30 * big - 14)) > 24) { // the label had to move away: a thin leader line back to the clash
          x.strokeStyle = css(INKC, 0.55); x.lineWidth = 1.2; x.beginPath(); x.moveTo(X, ly + (ly < Y ? 13 : -13)); x.lineTo(X, Y + (ly < Y ? -12 : 12) * big); x.stroke(); }
        x.fillStyle = CARD; rrect(x, X - tw / 2, ly - 13, tw, 26, 13); x.fill(); x.strokeStyle = INK; x.lineWidth = 1.2; x.stroke();
        x.textAlign = 'left'; x.fillStyle = b.pa >= 0 ? this.hex[b.pa] : INK; x.fillText(t1, X - tw / 2 + 10, ly + 1);
        x.fillStyle = SOFT; x.font = F(600, 12); x.textAlign = 'center'; x.fillText('✕', X - tw / 2 + 10 + w1 + wm / 2, ly + 1);
        x.font = F(800, 16); x.textAlign = 'left'; x.fillStyle = b.pb >= 0 ? this.hex[b.pb] : INK; x.fillText(t2, X - tw / 2 + 10 + w1 + wm, ly + 1);
        x.font = F(700, 11); x.fillStyle = INK; x.textAlign = 'center'; x.fillText('遭遇战', X, ly - 22);
        x.globalAlpha = 1; x.textBaseline = 'alphabetic';
      }
    }
  }

  /** landings on someone else's planet: the attacker's ring hits the planet; a capture gets a bold ripple and a tag */
  drawLandings(x, tau, view, pos) {
    const m = this.m, D = this.effDur(view), z = this.cam(view).z;
    const k0 = Math.floor(tau - D * 1.3) - 1, k1 = Math.ceil(tau) + 1;
    for (let k = Math.max(1, k0); k <= Math.min(m.T, k1); k++) {
      const arr = this.landByTurn.get(k); if (!arr) continue;
      for (const L of arr) {
        const e = tau - (k - 0.1); if (e < 0 || e > D * 1.3) continue;
        const u = clamp(e / D, 0, 1), i = L.planet, q = m.planets[i];
        const [X, Y] = this.toScreen(...SF.planetXY(q, tau), view), r = this.pr[i] * Math.sqrt(z);
        let att = -1, an = 0; for (const [p, n] of L.sides) if (p !== L.prevOwner && p >= 0 && n > an) { an = n; att = p; }
        if (att < 0) continue;
        const enemy = L.prevOwner >= 0;
        if (L.captured) {
          const w = L.winner >= 0 ? this.rgb[L.winner] : NEUT_EDGE;
          x.strokeStyle = css(w, 0.95 * (1 - u)); x.lineWidth = (enemy ? 4.5 : 3) * (1 - u) + 0.8;
          x.beginPath(); x.arc(X, Y, r + 4 + (enemy ? 34 : 22) * easeOut(u), 0, TWO_PI); x.stroke();
          if (enemy) { x.lineWidth = 1.5; x.strokeStyle = css(w, 0.6 * (1 - u)); x.beginPath(); x.arc(X, Y, r + 4 + 18 * easeOut(u), 0, TWO_PI); x.stroke(); }
          // tag
          const la = (1 - sstep(0.7, 1.3, e / D)) * sstep(0, 0.1, u);
          if (la > 0.02 && L.winner >= 0) {
            const home = q.home_of >= 0 && q.home_of === L.prevOwner;
            const txt = home ? '攻陷母星' : enemy ? '夺取' : '占领';
            if (enemy || q.size >= 3 || q.kind !== 'normal') {
              x.globalAlpha = la; x.font = F(home ? 800 : 700, home ? 15 : 12); const tw = x.measureText(txt).width + 14, th = home ? 24 : 20;
              let ty = this.place(X, Y - r - 24 - (q.kind === 'fortress' ? 8 : 0), tw, th + 2); if (ty == null) { x.globalAlpha = 1; continue; }
              x.fillStyle = this.hex[L.winner]; rrect(x, X - tw / 2, ty - th / 2, tw, th, th / 2); x.fill();
              x.fillStyle = CARD; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(txt, X, ty + 0.5); x.textBaseline = 'alphabetic'; x.globalAlpha = 1;
            }
          }
        } else {
          // held: a shield arc in the defender's colour, the attacker's ring breaking on it
          const d = L.prevOwner >= 0 ? this.rgb[L.prevOwner] : NEUT_EDGE;
          x.strokeStyle = css(this.rgb[att], 0.8 * (1 - u)); x.lineWidth = 2;
          x.beginPath(); x.arc(X, Y, r + 4 + 16 * easeOut(u), 0, TWO_PI); x.stroke();
          x.strokeStyle = css(d, 0.9 * (1 - u)); x.lineWidth = 3.5;
          x.beginPath(); x.arc(X, Y, r + 5, -Math.PI * 0.85, -Math.PI * 0.15); x.stroke();
          x.beginPath(); x.arc(X, Y, r + 5, Math.PI * 0.15, Math.PI * 0.85); x.stroke();
        }
      }
    }
  }

  drawHover(x, hv, tau, view) {
    if (hv.kind === 'planet' && this.pos) {
      const [X, Y] = this.pos[hv.i], r = this.pr[hv.i] * Math.sqrt(this.cam(view).z) + 13;
      x.strokeStyle = INK; x.lineWidth = 1.2; x.setLineDash([3, 3]); x.beginPath(); x.arc(X, Y, r, 0, TWO_PI); x.stroke(); x.setLineDash([]);
    }
  }

  /** hit test in screen space: {kind:'planet', i} or {kind:'fleet', f} or null */
  pick(px, py, tau, view) {
    const m = this.m; let best = null, bd = 1e9;
    for (const f of this.aliveFleets(tau)) { if (tau < f.t0 + 0.15) continue; const [X, Y] = this.fleetScreen(f, tau, view), d = Math.hypot(px - X, py - Y); if (d < 11 && d < bd) { bd = d; best = { kind: 'fleet', f }; } }
    if (best) return best;
    for (let i = 0; i < m.NP; i++) { const [X, Y] = this.toScreen(...SF.planetXY(m.planets[i], tau), view), d = Math.hypot(px - X, py - Y), r = this.pr[i] * Math.sqrt(this.cam(view).z) + 6; if (d < r && d < bd) { bd = d; best = { kind: 'planet', i }; } }
    if (best) return best;
    for (const f of this.aliveFleets(tau)) { const [X, Y] = this.fleetScreen(f, tau, view), d = Math.hypot(px - X, py - Y); if (d < 16 && d < bd) { bd = d; best = { kind: 'fleet', f }; } }
    return best;
  }
  info(hv, tau) {
    const m = this.m, ks = this.stateIndex(tau);
    if (hv.kind === 'planet') {
      const q = m.planets[hv.i], o = m.owner[ks * m.NP + hv.i];
      return { title: SF.SIZE_NAME[q.size] + SF.KIND_NAME[q.kind] + ' #' + hv.i + (q.home_of >= 0 ? ' · ' + m.names[q.home_of] + ' 的母星' : ''), owner: o,
        lines: [(o >= 0 ? m.names[o] : '中立') + ' · 驻军 ' + Math.round(this.planetShips(hv.i, tau)) + ' / 上限 ' + q.cap, '产能 ' + q.prod + ' 船/回合 · 防御 ×' + q.defense, '航道 ' + m.adj[hv.i].length + ' 条，通往 ' + m.adj[hv.i].map(([j]) => '#' + j).join(' ')]
          .concat(this.chokeFort[hv.i] ? ['咽喉要塞：很多条最短路都要经过这里'] : m.choke[hv.i] ? ['咽喉：很多条最短路都要经过这里'] : [])
          .concat((() => { const dn = tau > 0 ? this.decayOn(hv.i, this.decayTurnAt(tau)) : 0; return dn > 0 ? ['超过上限：这回合流失 ' + dn + ' 艘（超出部分每回合流失' + (m.decayRate ? Math.round(m.decayRate * 100) + '%' : '') + '）'] : []; })()) };
    }
    const f = hv.f, n = SF.fleetShipsAt(f, tau), ll = Math.hypot(f.x1 - f.x0, f.y1 - f.y0), sp = ll / Math.max(1, f.t1 - f.t0);
    const dq = m.planets[f.dst];
    return { title: m.names[f.p] + ' 的舰队 · ' + n + ' 艘', owner: f.p,
      lines: ['沿航道 #' + f.src + ' → ' + SF.SIZE_NAME[dq.size] + SF.KIND_NAME[dq.kind] + ' #' + f.dst + ' · 第 ' + f.t1 + ' 回合到达', '航道长 ' + ll.toFixed(1) + ' · 速度 ' + sp.toFixed(1) + ' / 回合' + (f.endKind === 'battle' ? ' · 会在航道上撞上敌舰' : '')] };
  }

  drawMapLegend(x, tau, view) {
    const L = this.layout.map;
    // bottom left: planet kinds
    const X0 = L.x + 6, Y0 = L.y + L.h - 116 - (this.m.hasDecay ? 21 : 0);
    x.font = F(600, 12); x.fillStyle = SOFT; x.textAlign = 'left'; x.fillText('行星', X0, Y0);
    const items = [['normal', '普通星'], ['dock', '船坞星 · 产能 ×1.5'], ['fortress', '要塞星 · 防御 ×1.5'], ['choke', '咽喉要塞 · 必经之路上的要塞'], ['home', '母星（虚线圈）']].concat(this.m.hasDecay ? [['decay', '超额流失：屯船超过上限，每回合流失一成']] : []);
    items.forEach(([k, t], j) => {
      const X = X0 + 12, Y = Y0 + 20 + j * 21, r = 5.5;
      if (k === 'decay') {
        x.fillStyle = css(NEUT); x.beginPath(); x.arc(X - 3, Y, r, 0, TWO_PI); x.fill(); x.strokeStyle = css(NEUT_EDGE); x.lineWidth = 1; x.stroke();
        for (let q = 0; q < 3; q++) { const a = -0.7 + q * 0.7; x.save(); x.translate(X - 3 + Math.cos(a) * (r + 4 + q * 1.5), Y + Math.sin(a) * (r + 4 + q * 1.5)); x.rotate(a); x.globalAlpha = 0.7 - q * 0.15; x.fillStyle = SOFT; x.beginPath(); x.moveTo(3, 0); x.lineTo(-2.2, -2); x.lineTo(-1.3, 0); x.lineTo(-2.2, 2); x.closePath(); x.fill(); x.restore(); }
        x.globalAlpha = 1; x.fillStyle = INK; x.font = F(400, 12); x.fillText(t, X + 20, Y + 4); return;
      }
      if (k === 'home') { x.save(); x.setLineDash([2.5, 2.5]); x.strokeStyle = SOFT; x.lineWidth = 1.5; x.beginPath(); x.arc(X, Y, r + 3.5, 0, TWO_PI); x.stroke(); x.restore(); }
      if (k === 'dock') { x.fillStyle = css(NEUT_EDGE); for (let q = 0; q < 8; q++) { const a = q * TWO_PI / 8; x.save(); x.translate(X + Math.cos(a) * (r + 1), Y + Math.sin(a) * (r + 1)); x.rotate(a); x.fillRect(-1.5, -2, 3.5, 4); x.restore(); } }
      if (k === 'fortress') { x.strokeStyle = css(NEUT_EDGE); x.lineWidth = 2; x.beginPath(); x.arc(X, Y, r + 3, 0, TWO_PI); x.stroke(); }
      if (k === 'choke') { x.strokeStyle = INK; x.lineWidth = 2.6; x.beginPath(); x.arc(X, Y, r + 3, 0, TWO_PI); x.stroke(); x.fillStyle = INK; for (let q = 0; q < 8; q++) { const a = q * TWO_PI / 8 + Math.PI / 8; x.save(); x.translate(X + Math.cos(a) * (r + 5), Y + Math.sin(a) * (r + 5)); x.rotate(a); x.fillRect(-1, -2, 3, 4); x.restore(); } }
      x.fillStyle = css(NEUT); x.beginPath(); x.arc(X, Y, r, 0, TWO_PI); x.fill(); x.strokeStyle = css(NEUT_EDGE); x.lineWidth = 1; x.stroke();
      x.fillStyle = INK; x.font = F(400, 12); x.fillText(t, X + 20, Y + 4);
    });
    // bottom right: lanes and fleets
    const X1 = L.x + L.w - 214, Y1 = L.y + L.h - 116;
    x.font = F(600, 12); x.fillStyle = SOFT; x.fillText('航道与舰队', X1, Y1);
    const c0 = this.rgb[this.order()[0]], c1 = this.rgb[this.order()[1] != null ? this.order()[1] : 1];
    const seg = (X, Y, c, w, a) => { x.strokeStyle = c ? css(c, a) : 'rgba(120,105,80,0.42)'; x.lineWidth = w; x.beginPath(); x.moveTo(X, Y); x.lineTo(X + 13, Y); x.stroke(); };
    x.lineCap = 'round';
    seg(X1 + 4, Y1 + 20, c0, 3.2, 0.5); seg(X1 + 17, Y1 + 20, c0, 3.2, 0.5);
    x.fillStyle = INK; x.font = F(400, 12); x.fillText('自家航道（两头同色）', X1 + 40, Y1 + 24);
    seg(X1 + 4, Y1 + 41, c0, 4.2, 0.85); seg(X1 + 17, Y1 + 41, c1, 4.2, 0.85); x.strokeStyle = INK; x.lineWidth = 2.2; x.beginPath(); x.moveTo(X1 + 17, Y1 + 35); x.lineTo(X1 + 17, Y1 + 47); x.stroke();
    x.fillText('前线（双竖线 = 两边都屯重兵）', X1 + 40, Y1 + 45);
    x.lineCap = 'butt';
    const tri = (X, Y, k) => { for (let j = 0; j < k; j++) { const row = Math.ceil(j / 2), side = j % 2 ? -1 : 1, bx = X - row * 7, by = Y + (j ? side * row * 4.4 : 0); x.beginPath(); x.moveTo(bx + 5, by); x.lineTo(bx - 3.6, by - 3); x.lineTo(bx - 2.2, by); x.lineTo(bx - 3.6, by + 3); x.closePath(); x.fillStyle = INK; x.fill(); } };
    tri(X1 + 26, Y1 + 62, 5); x.fillStyle = INK; x.fillText('舰队：三角越多船越多，大队慢', X1 + 40, Y1 + 66);
    x.strokeStyle = INK; x.lineWidth = 2; x.setLineDash([5, 6]); x.beginPath(); x.moveTo(X1 + 4, Y1 + 83); x.lineTo(X1 + 30, Y1 + 83); x.stroke(); x.setLineDash([]);
    x.fillText('舰队正在走的航道', X1 + 40, Y1 + 87);
    x.lineWidth = 1.8; const bx = X1 + 17, by = Y1 + 104;
    for (let j = 0; j < 4; j++) { const sx = j % 2 ? 1 : -1, sy = j < 2 ? -1 : 1, cx = bx + sx * 7, cy = by + sy * 6; x.beginPath(); x.moveTo(cx - sx * 4, cy); x.lineTo(cx, cy); x.lineTo(cx, cy - sy * 4); x.stroke(); }
    x.fillText('即将遭到进攻', X1 + 40, Y1 + 108);
  }

  /* ---------- HUD ---------- */
  drawHUD(x, tau, view) {
    const m = this.m, P = m.P, { k, kp, f } = this.frac(tau), ks = this.stateIndex(tau);
    const sc = []; for (let p = 0; p < P; p++) sc.push(this.scoreLerp(k, kp, f, p));
    this.drawScoreboard(x, sc, ks);
    this.drawAdvBar(x, sc, tau);
    const rk = this.ranks(ks);
    if (P <= 2) {
      for (let p = 0; p < P; p++) this.drawPlayerCard(x, p, this.slot[p] === 0 ? 50 : W - 380, 172, 330, 440, tau, rk[p], true);
      this.drawNote(x, tau, 50, 628, 330, 244);
      this.drawFleetCard(x, tau, W - 380, 628, 330, 244);
    } else {
      const slots = [[50, 172], [50, 530], [W - 380, 172], [W - 380, 530]];
      for (let p = 0; p < Math.min(P, 4); p++) { const s = slots[this.slot[p]]; this.drawPlayerCard(x, p, s[0], s[1], 330, 342, tau, rk[p], false); }
      this.drawNoteInline(x, tau);
    }
    this.drawChart(x, tau, view);
  }

  drawScoreboard(x, sc, ks) {
    const m = this.m, P = m.P, X0 = 400, Y0 = 18, w = 1120, h = 96;
    card(x, X0, Y0, w, h);
    x.textAlign = 'center'; x.fillStyle = SOFT; x.font = F(600, 13); x.fillText('回合', X0 + w / 2, Y0 + 30);
    x.fillStyle = INK; x.font = F(800, 34); x.fillText(String(ks), X0 + w / 2, Y0 + 68);
    x.font = F(400, 13); x.fillStyle = SOFT; x.fillText('/ ' + m.maxTurns, X0 + w / 2, Y0 + 86);
    if (P <= 2) {
      for (let p = 0; p < P; p++) {
        const Lf = this.slot[p] === 0, bw = 180, bx = Lf ? X0 + w / 2 - 70 - bw : X0 + w / 2 + 70;
        x.fillStyle = this.hex[p]; rrect(x, bx, Y0 + 12, bw, h - 24, 10); x.fill();
        x.fillStyle = CARD; x.font = F(800, 42); x.textAlign = 'center'; x.fillText(fmt(sc[p]), bx + bw / 2, Y0 + 64);
        x.textAlign = Lf ? 'right' : 'left'; x.fillStyle = INK; x.font = F(700, 26);
        const nx = Lf ? bx - 24 : bx + bw + 24; x.fillText(short(m.names[p], 18), nx, Y0 + 52);
        x.font = F(400, 14); x.fillStyle = SOFT; x.fillText('得分 = 船数 + ' + m.prodScore + ' × 产能', nx, Y0 + 74);
      }
    } else {
      const slot = (w / 2 - 70) / 2, ord = [0, 1, 3, 2]; // card slot order: TL, BL | TR, BR -> scoreboard left to right
      for (let p = 0; p < Math.min(P, 4); p++) {
        const sIdx = this.slot[p], pos = sIdx === 0 ? 0 : sIdx === 1 ? 1 : sIdx === 2 ? 2 : 3;
        const Lf = pos < 2, j = pos % 2, bx = Lf ? X0 + 16 + j * slot : X0 + w / 2 + 70 + j * slot;
        const out = !this.alive(p, ks);
        x.globalAlpha = out ? 0.45 : 1;
        x.fillStyle = this.hex[p]; rrect(x, bx, Y0 + 14, 8, h - 28, 4); x.fill();
        x.textAlign = 'left'; x.fillStyle = INK; x.font = F(700, 18); x.fillText(short(m.names[p], 14), bx + 20, Y0 + 40);
        x.font = F(800, 30); x.fillText(out ? '出局' : fmt(sc[p]), bx + 20, Y0 + 76);
        x.globalAlpha = 1;
      }
      void ord;
    }
  }

  drawAdvBar(x, sc, tau) {
    const m = this.m, P = m.P, X0 = 560, Y0 = 140, w = 800;
    const order = this.order();
    const a = this.advOf(sc);
    x.textAlign = 'left'; x.font = F(600, 13); x.fillStyle = SOFT;
    x.fillText(P === 2 ? '优势（按得分估算，不是引擎算的胜率）' : '得分占比', X0, Y0 - 8);
    let cx = X0;
    for (const p of order) { const ww = w * a[p]; if (ww > 2) { x.fillStyle = this.hex[p]; x.fillRect(cx, Y0, ww - 2, 10); } cx += ww; }
    x.fillStyle = INK; x.fillRect(X0 + w / 2 - 1, Y0 - 4, 2, 18);
    x.font = F(700, 15); x.fillStyle = INK;
    if (P === 2) { x.textAlign = 'right'; x.fillText(Math.round(a[order[0]] * 100) + '%', X0 - 12, Y0 + 10); x.textAlign = 'left'; x.fillText(Math.round(a[order[1]] * 100) + '%', X0 + w + 12, Y0 + 10); }
    else { x.textAlign = 'right'; x.font = F(600, 13); x.fillStyle = SOFT; x.fillText('本局遭遇战 ' + this.battleCount[this.stateIndex(tau)] + ' 次', X0 + w, Y0 - 8); }
  }

  drawPlayerCard(x, p, X0, Y0, w, h, tau, rank, tall) {
    const m = this.m, P = m.P, { k, kp, f } = this.frac(tau), ks = this.stateIndex(tau);
    const out = !this.alive(p, ks);
    card(x, X0, Y0, w, h);
    x.fillStyle = this.hex[p]; x.beginPath(); x.arc(X0 + 40, Y0 + 44, 18, 0, TWO_PI); x.fill();
    x.textAlign = 'left'; x.fillStyle = INK; x.font = F(700, 24); x.fillText(short(m.names[p], 16), X0 + 72, Y0 + 44);
    x.font = F(400, 14); x.fillStyle = SOFT; x.fillText('座位 ' + (p + 1) + (out ? '' : ' · 第 ' + rank + ' 名'), X0 + 72, Y0 + 66);
    const kc = j => this.kindCount[(ks * P + p) * 3 + j];
    const rows = [['行星', fmt(this.statLerp(k, kp, f, p, 0)) + ' 颗'], ['总船数', fmt(this.statLerp(k, kp, f, p, 1))], ['产能', this.statLerp(k, kp, f, p, 2).toFixed(1) + ' / 回合']];
    rows.push(['在途舰队', this.flyCount[ks * P + p] + ' 支 · ' + fmt(m.flying[ks * P + p]) + ' 艘']);
    if (tall) {
      rows.push(['船坞 / 要塞', kc(1) + ' / ' + kc(2)]);
    }
    if (m.hasDecay) rows.push(['超额流失（累计）', fmt(m.decayCum[ks * P + p]) + ' 艘']);
    const bank = m.bank[ks * P + p];
    if (bank != null && bank >= 0) rows.push(['备用时间', (bank / 1000).toFixed(1) + ' 秒']);
    const rh = tall ? 42 : 36;
    rows.forEach(([a, b], r) => {
      const y = Y0 + 104 + r * rh;
      x.fillStyle = RULE; x.fillRect(X0 + 24, y - rh + 14, w - 48, 1);
      x.font = F(400, 16); x.fillStyle = SOFT; x.textAlign = 'left'; x.fillText(a, X0 + 24, y);
      x.font = F(600, 19); x.fillStyle = INK; x.textAlign = 'right'; x.fillText(b, X0 + w - 24, y);
    });
    const sy = Y0 + 104 + rows.length * rh - 8, sh = Y0 + h - 22 - sy;
    if (sh > 40) {
      x.textAlign = 'left'; x.font = F(400, 13); x.fillStyle = SOFT; x.fillText('得分走势', X0 + 24, sy + 4);
      let mx = 1; for (let kk = 0; kk <= m.T; kk++) for (let q = 0; q < P; q++) mx = Math.max(mx, m.score[kk * P + q]);
      const gx = X0 + 24, gw = w - 48, gy = sy + 14, gh = sh - 14, T = Math.max(1, m.T);
      const pts = []; for (let kk = 0; kk <= Math.floor(tau); kk++) pts.push([gx + gw * kk / T, gy + gh * (1 - m.score[kk * P + p] / mx)]);
      if (tau > Math.floor(tau)) pts.push([gx + gw * tau / T, gy + gh * (1 - this.scoreLerp(k, kp, f, p) / mx)]);
      x.fillStyle = RULE; x.fillRect(gx, gy + gh, gw, 1);
      if (pts.length > 1) {
        x.beginPath(); x.moveTo(pts[0][0], gy + gh); for (const q of pts) x.lineTo(q[0], q[1]); x.lineTo(pts[pts.length - 1][0], gy + gh); x.closePath();
        x.fillStyle = css(this.rgb[p], 0.18); x.fill();
        x.beginPath(); pts.forEach((q, i) => i ? x.lineTo(q[0], q[1]) : x.moveTo(q[0], q[1])); x.strokeStyle = this.hex[p]; x.lineWidth = 2; x.stroke();
      }
    }
    if (out) {
      x.fillStyle = 'rgba(244,240,232,0.86)'; rrect(x, X0, Y0, w, h, 14); x.fill();
      x.save(); x.translate(X0 + w / 2, Y0 + h / 2 + 10); x.rotate(-0.08);
      x.strokeStyle = RED; x.lineWidth = 3; rrect(x, -110, -30, 220, 60, 8); x.stroke();
      x.fillStyle = RED; x.textAlign = 'center'; x.font = F(800, 26); x.fillText('出局', 0, -2);
      x.font = F(500, 14); x.fillText('第 ' + m.eliminatedAt[p] + ' 回合', 0, 20);
      x.restore();
    }
  }

  frontCount(k) { const c = this._front || (this._front = new Map()); if (!c.has(k)) c.set(k, this.m.frontAt(k).length); return c.get(k); }
  drawFleetCard(x, tau, X0, Y0, w, h) {
    const m = this.m, P = m.P, ks = this.stateIndex(tau);
    card(x, X0, Y0, w, h);
    x.textAlign = 'left'; x.font = F(700, 16); x.fillStyle = INK; x.fillText('航道战况', X0 + 22, Y0 + 38);
    x.font = F(800, 52); x.fillText(String(this.battleCount[ks]), X0 + 22, Y0 + 104);
    x.font = F(400, 14); x.fillStyle = SOFT; x.fillText('次航道遭遇战（累计）', X0 + 22, Y0 + 130);
    x.textAlign = 'right'; x.font = F(800, 30); x.fillStyle = INK; x.fillText(String(this.frontCount(ks)), X0 + w - 22, Y0 + 98);
    x.font = F(400, 14); x.fillStyle = SOFT; x.fillText('条前线航道', X0 + w - 22, Y0 + 130);
    // in flight bar: ships on the way per player
    const tot = Math.max(1, ...Array.from({ length: P }, (_, p) => m.flying[ks * P + p]));
    x.textAlign = 'left'; x.font = F(400, 13); x.fillStyle = SOFT; x.fillText('路上的船', X0 + 22, Y0 + 168);
    this.order().forEach((p, j) => {
      const y = Y0 + 184 + j * 24, v = m.flying[ks * P + p], bw = (w - 44 - 70) * v / tot;
      x.fillStyle = RULE; x.fillRect(X0 + 22, y, w - 44 - 70, 12);
      x.fillStyle = this.hex[p]; x.fillRect(X0 + 22, y, bw, 12);
      x.fillStyle = INK; x.font = F(600, 14); x.textAlign = 'right'; x.fillText(fmt(v), X0 + w - 22, y + 11);
    });
  }

  /* ---------- commentary ---------- */
  noteAt(k) {
    if (this.noteCache.has(k)) return this.noteCache.get(k);
    const m = this.m, P = m.P, nm = p => short(m.names[p], 14), NP = m.NP;
    let note = null;
    if (k >= m.T && m.end) {
      const e = m.end, w = e.winner != null ? nm(e.winner) : null;
      note = { k0: m.T, head: '终局', text: (w ? w + ' 获胜。' : '平局。') + e.reason + '。' + this.planetLine(m.T) };
      this.noteCache.set(k, note); return note;
    }
    const pri = { home: 6, elim: 5, lead: 4, timeout: 3, malformed: 3, crashed: 3, take: 2, battle: 1 };
    const ev = m.events.filter(e => e.turn <= k && e.turn > k - 6 && e.turn > 0 && (e.kind !== 'battle' || e.n >= 4) && (e.kind !== 'take' || m.planets[e.planet].size >= 2 || m.planets[e.planet].kind !== 'normal'));
    let e = null; for (const c of ev) if (!e || (pri[c.kind] || 0) > (pri[e.kind] || 0) || ((pri[c.kind] || 0) === (pri[e.kind] || 0) && c.turn >= e.turn)) e = c;
    const pdesc = i => { const q = m.planets[i]; return SF.SIZE_NAME[q.size] + SF.KIND_NAME[q.kind]; };
    const qz = m.quietAt ? m.quietAt(k) : null;
    if (qz && k - qz[0] >= 5 && (!e || (pri[e.kind] || 0) < 4)) {
      const fl = m.frontAt(k), n = k - qz[0] + 1;
      let txt = '已经 ' + n + ' 回合没有大规模交火。';
      if (fl.length) {
        const seen = new Set(), stock = new Float64Array(P);
        for (const j of fl) for (const i of [m.lanes[j].a, m.lanes[j].b]) if (!seen.has(i)) { seen.add(i); const o = m.owner[k * NP + i]; if (o >= 0) stock[o] += m.ships[k * NP + i]; }
        const parts = []; for (let p = 0; p < P; p++) if (this.alive(p, k) && stock[p] > 0) parts.push(nm(p) + ' ' + fmt(stock[p]) + ' 艘');
        txt += '前线有 ' + fl.length + ' 条航道两头分属不同玩家，前线行星上屯着' + parts.join('，') + '，谁也不先打。';
      } else txt += '两家之间还隔着中立星，没有直接接壤，各自在后方屯船。';
      if (m.decayCum) { const dl = []; for (let p = 0; p < P; p++) { const v = m.decayCum[k * P + p] - m.decayCum[Math.max(0, qz[0] - 1) * P + p]; if (v >= 1) dl.push(nm(p) + ' ' + fmt(v) + ' 艘'); } if (dl.length) txt += '屯得太多也在流失，这段对峙里超额流失了' + dl.join('，') + '。'; }
      note = { k0: qz[0], head: '对峙中', text: txt };
    }
    if (!note && m.decayByTurn && (!e || (pri[e.kind] || 0) < 2) && !(e && e.kind === 'battle' && e.turn >= k - 2)) {
      // a big stack bleeding ships over the cap
      let best = null; for (let kk = Math.max(1, k - 3); kk <= k; kk++) for (const d of m.decayByTurn[kk] || []) if (d.p >= 0 && d.n >= 8 && (!best || d.n > best.n || (d.n === best.n && d.k > best.k))) best = d;
      if (best) { const q = m.planets[best.planet]; note = { k0: best.k, head: '超额流失', text: nm(best.p) + ' 在' + pdesc(best.planet) + ' #' + best.planet + ' 屯了 ' + fmt(best.after + best.n) + ' 艘，上限只有 ' + q.cap + '，第 ' + best.k + ' 回合流失 ' + best.n + ' 艘。屯得越多流失越快，不如派出去打。' }; }
    }
    if (e && !note) {
      if (e.kind === 'home') note = { k0: e.turn, head: '攻陷母星', text: nm(e.p) + ' 打下了 ' + nm(e.q) + ' 的母星。' + this.planetLine(e.turn) };
      else if (e.kind === 'lead') { const s = []; for (let p = 0; p < P; p++) s.push([m.score[e.turn * P + p], p]); s.sort((a, b) => b[0] - a[0]); note = { k0: e.turn, head: '领先易主', text: nm(e.p) + ' 反超领先，得分 ' + fmt(s[0][0]) + ' 比 ' + fmt(s[1][0]) + '。' }; }
      else if (e.kind === 'elim') note = { k0: e.turn, head: '出局', text: nm(e.p) + ' 在第 ' + e.turn + ' 回合失去了最后一颗星和最后一支舰队，出局。' };
      else if (e.kind === 'take') note = { k0: e.turn, head: '夺星', text: nm(e.p) + ' 带着 ' + e.att + ' 艘船登陆，从 ' + nm(e.q) + ' 手里夺走一颗' + pdesc(e.planet) + '。' };
      else if (e.kind === 'battle') { const b = e.b; note = { k0: e.turn, head: '遭遇战', text: '两支舰队在半路撞上：' + nm(b.pa) + ' ' + b.na + ' 艘对 ' + nm(b.pb) + ' ' + b.nb + ' 艘，双方各损失 ' + b.d + ' 艘。' }; }
      else { const what = { timeout: '第一次超时', malformed: '第一次输出了无效指令', crashed: '程序崩溃' }[e.kind]; note = { k0: e.turn, head: '选手状态', text: nm(e.p) + ' 在第 ' + e.turn + ' 回合' + what + '。' }; }
    }
    if (!note) {
      const b = Math.max(0, k - (k % 8));
      let neutral = 0; for (let i = 0; i < NP; i++) if (m.owner[b * NP + i] < 0) neutral++;
      let txt;
      if (b < 12 && neutral > NP * 0.4) txt = '开局抢中立星：还有 ' + neutral + ' 颗中立星。中立星有守军，得派够船才打得下来。' + this.planetLine(b);
      else { txt = this.planetLine(b); const fl = []; for (let p = 0; p < P; p++) if (this.alive(p, b)) fl.push(nm(p) + ' ' + this.flyCount[b * P + p] + ' 支'); txt += '路上的舰队：' + fl.join('，') + '。'; }
      note = { k0: b, head: '战况', text: txt };
    }
    if (this.noteCache.size > 400) this.noteCache.clear();
    this.noteCache.set(k, note); return note;
  }
  planetLine(k) {
    const m = this.m, P = m.P, nm = p => short(m.names[p], 14);
    const ps = []; for (let p = 0; p < P; p++) if (this.alive(p, k)) ps.push([p, m.statAt(k, p, 0), m.statAt(k, p, 2)]);
    if (P === 2 && ps.length === 2) return nm(ps[0][0]) + ' ' + ps[0][1] + ' 颗星、产能 ' + ps[0][2].toFixed(0) + '；' + nm(ps[1][0]) + ' ' + ps[1][1] + ' 颗星、产能 ' + ps[1][2].toFixed(0) + '。';
    ps.sort((a, b) => b[2] - a[2]);
    return '产能最高的是 ' + nm(ps[0][0]) + '（' + ps[0][2].toFixed(0) + '/回合，' + ps[0][1] + ' 颗星）。';
  }
  drawNote(x, tau, X0, Y0, w, h) {
    const ks = this.stateIndex(tau), n = this.noteAt(ks);
    card(x, X0, Y0, w, h);
    x.fillStyle = INK; rrect(x, X0 + 22, Y0 + 20, 54, 24, 12); x.fill();
    x.fillStyle = CARD; x.font = F(700, 13); x.textAlign = 'center'; x.fillText('解说', X0 + 49, Y0 + 37);
    x.textAlign = 'left'; x.font = F(400, 13); x.fillStyle = SOFT; x.fillText(n.head + ' · 第 ' + n.k0 + ' 回合', X0 + 88, Y0 + 37);
    x.globalAlpha = sstep(n.k0 - 0.5, n.k0 + 0.2, tau);
    x.font = F(400, 18); x.fillStyle = INK; wrap(x, n.text, X0 + 22, Y0 + 82, w - 44, 30, 5);
    x.globalAlpha = 1;
  }
  drawNoteInline(x, tau) {
    const L = this.layout.map, ks = this.stateIndex(tau), n = this.noteAt(ks), X0 = L.x + 6, Y0 = L.y + 14, w = 250;
    x.fillStyle = INK; rrect(x, X0, Y0, 54, 24, 12); x.fill();
    x.fillStyle = CARD; x.font = F(700, 13); x.textAlign = 'center'; x.fillText('解说', X0 + 27, Y0 + 17);
    x.textAlign = 'left'; x.font = F(400, 13); x.fillStyle = SOFT; x.fillText(n.head + ' · 第 ' + n.k0 + ' 回合', X0 + 64, Y0 + 17);
    x.globalAlpha = sstep(n.k0 - 0.5, n.k0 + 0.2, tau);
    x.font = F(400, 15); x.fillStyle = INK; wrap(x, n.text, X0, Y0 + 50, w, 23, 4);
    x.globalAlpha = 1;
  }

  /* ---------- curve ---------- */
  buildMarks() {
    const m = this.m, out = [];
    for (const e of m.events) {
      if (e.kind === 'lead') out.push({ k: e.turn, p: e.p, label: short(m.names[e.p], 10) + ' 反超' });
      else if (e.kind === 'elim') out.push({ k: e.turn, p: e.p, label: short(m.names[e.p], 10) + ' 出局' });
      else if (e.kind === 'home' && !(m.end && e.turn >= m.T - 1)) out.push({ k: e.turn, p: e.p, label: '攻陷母星', home: true });
    }
    if (m.end && m.end.kind === 'ko' && m.end.winner != null) out.push({ k: m.T, p: m.end.winner, label: 'K.O.' });
    return out;
  }
  chartGeom() { const C = this.layout.chart; return { C, gx: C.x + 200, gw: C.w - 230, gy: C.y + 20, gh: C.h - 50 }; }
  chartHit(x, y) {
    const { C, gx, gw } = this.chartGeom(), T = this.m.T;
    if (x < C.x || x > C.x + C.w || y < C.y || y > C.y + C.h || x < gx - 12 || x > gx + gw + 12) return null;
    let k = clamp(Math.round((x - gx) / gw * T), 0, T);
    for (const mk of this.marks) if (Math.abs(gx + gw * mk.k / T - x) < 9) { k = mk.k; break; }
    return k;
  }
  drawChart(x, tau, view) {
    const m = this.m, P = m.P, T = Math.max(1, m.T), { C, gx, gw, gy, gh } = this.chartGeom();
    card(x, C.x, C.y, C.w, C.h);
    x.textAlign = 'left'; x.font = F(700, 16); x.fillStyle = INK; x.fillText(P === 2 ? '胜率曲线' : '得分占比曲线', C.x + 22, C.y + 32);
    x.font = F(400, 13); x.fillStyle = SOFT; x.fillText(P === 2 ? '按得分估算' : '每人得分 / 全场得分', C.x + 22, C.y + 52);
    if (!view.recording && !view.reveal) x.fillText('点击曲线跳到该回合', C.x + 22, C.y + 72);
    const reveal = !!view.reveal;
    const top = P === 2 && this.slot[0] !== 0 ? 1 : 0; // the player on the left is drawn above the 50 % line
    const av = kk => P === 2 ? this.adv[kk * P + top] : 0;
    let span = 1;
    if (P === 2) { span = 0.12; for (let kk = 0; kk <= m.T; kk++) span = Math.max(span, Math.abs(av(kk) - 0.5)); span = Math.min(0.5, span * 1.12); }
    const yOf = v => P === 2 ? gy + gh * (0.5 - (v - 0.5) / span / 2) : gy + gh * (1 - v / span);
    const order = this.order();
    const stackMid = (kk, p) => { let b = 0; for (const q of order) { if (q === p) break; b += this.adv[kk * P + q]; } return gy + gh * (1 - b - this.adv[kk * P + p] / 2); };
    x.strokeStyle = RULE; x.lineWidth = 1;
    const midY = P === 2 ? yOf(0.5) : gy + gh;
    x.beginPath(); x.moveTo(gx, Math.round(midY) + 0.5); x.lineTo(gx + gw, Math.round(midY) + 0.5); x.stroke();
    x.font = F(400, 11); x.fillStyle = SOFT; x.textAlign = 'right';
    if (P === 2) { x.fillText('50%', gx - 8, midY + 4); x.fillText(Math.round((0.5 + span) * 100) + '%', gx - 8, gy + 8); }
    else { x.fillText('100%', gx - 8, gy + 8); x.fillText('0', gx - 8, gy + gh + 4); }
    // standoffs: stretches of 20+ turns with no big fight, shaded
    for (const q of m.quiet || []) {
      if (reveal && tau < q[0] + 19) continue;
      const e1 = reveal ? Math.min(q[1], tau) : q[1], X0 = gx + gw * (q[0] - 1) / T, X1 = gx + gw * e1 / T;
      if (X1 - X0 < 1) continue;
      x.fillStyle = 'rgba(37,35,31,0.06)'; x.fillRect(X0, gy - 2, X1 - X0, gh + 4);
      x.save(); x.beginPath(); x.rect(X0, gy - 2, X1 - X0, gh + 4); x.clip(); x.strokeStyle = 'rgba(37,35,31,0.07)'; x.lineWidth = 1;
      for (let hx = X0 - gh; hx < X1; hx += 9) { x.beginPath(); x.moveTo(hx, gy + gh + 2); x.lineTo(hx + gh + 4, gy - 2); x.stroke(); }
      x.restore();
      if (X1 - X0 > 64) { x.font = F(600, 11); x.fillStyle = SOFT; x.textAlign = 'center'; x.fillText('对峙 ' + (Math.floor(e1) - q[0] + 1) + ' 回合', (X0 + X1) / 2, gy + gh - 4); }
    }
    // lane battles along the bottom edge
    for (const b of m.battles) {
      const X = gx + gw * b.tau / T, sz = clamp(1.5 + Math.sqrt(b.d), 2, 5.5);
      x.fillStyle = b.tau <= tau + 1e-6 ? INK : 'rgba(37,35,31,0.22)';
      x.beginPath(); x.moveTo(X, gy + gh + 5 - sz); x.lineTo(X + sz * 0.7, gy + gh + 5); x.lineTo(X, gy + gh + 5 + sz); x.lineTo(X - sz * 0.7, gy + gh + 5); x.closePath(); x.fill();
    }
    const { k, kp, f } = this.frac(tau);
    const drawSeries = (upto, alpha) => {
      x.globalAlpha = alpha;
      const kmax = Math.min(m.T, Math.floor(upto + 1e-9));
      if (P === 2) {
        const pts = []; for (let kk = 0; kk <= kmax; kk++) pts.push([gx + gw * kk / T, yOf(av(kk))]);
        if (upto < m.T && upto > kmax) pts.push([gx + gw * upto / T, yOf(lerp(av(kp), av(k), f))]);
        if (pts.length < 2) { x.globalAlpha = 1; return; }
        for (const [p, above] of [[top, true], [1 - top, false]]) {
          x.save(); x.beginPath(); x.rect(gx, above ? gy - 4 : midY, gw + 2, above ? midY - gy + 4 : gy + gh - midY + 4); x.clip();
          x.beginPath(); x.moveTo(pts[0][0], midY); for (const q of pts) x.lineTo(q[0], q[1]); x.lineTo(pts[pts.length - 1][0], midY); x.closePath();
          x.fillStyle = css(this.rgb[p], 0.32); x.fill(); x.restore();
        }
        x.beginPath(); pts.forEach((q, i) => i ? x.lineTo(q[0], q[1]) : x.moveTo(q[0], q[1])); x.strokeStyle = INK; x.lineWidth = 2; x.stroke();
      } else {
        const ks = []; for (let kk = 0; kk <= kmax; kk++) ks.push([kk, kk]);
        if (upto < m.T && upto > kmax) ks.push([upto, -1]);
        const val = (kk, p) => kk >= 0 ? this.adv[kk * P + p] : lerp(this.adv[kp * P + p], this.adv[k * P + p], f);
        const base = ks.map(() => 0);
        for (const p of order) {
          x.beginPath();
          ks.forEach(([t, kk], j) => { const X = gx + gw * t / T, Y = gy + gh * (1 - base[j]); j ? x.lineTo(X, Y) : x.moveTo(X, Y); });
          for (let j = ks.length - 1; j >= 0; j--) { const [t, kk] = ks[j]; x.lineTo(gx + gw * t / T, gy + gh * (1 - base[j] - val(kk, p))); }
          x.closePath(); x.fillStyle = css(this.rgb[p], 0.75); x.fill();
          ks.forEach(([, kk], j) => { base[j] += val(kk, p); });
        }
      }
      x.globalAlpha = 1;
    };
    if (!reveal) drawSeries(m.T, 0.22);
    drawSeries(tau, 1);
    if (P === 2) {
      x.font = F(600, 12); x.textAlign = 'left';
      x.fillStyle = this.hex[top]; x.fillText(short(m.names[top], 14) + ' 优势', gx + 6, gy + 12);
      x.fillStyle = this.hex[1 - top]; x.fillText(short(m.names[1 - top], 14) + ' 优势', gx + 6, gy + gh - 8);
    }
    let lastLabel = -1e9;
    for (const mk of this.marks) {
      const past = mk.k <= tau + 1e-6;
      if (!past && reveal) continue;
      const X = gx + gw * mk.k / T, Y = P === 2 ? yOf(av(mk.k)) : stackMid(Math.max(0, mk.k - (this.adv[mk.k * P + mk.p] > 0.01 ? 0 : 1)), mk.p);
      x.globalAlpha = past ? 1 : 0.35;
      x.fillStyle = mk.home ? this.hex[mk.p] : CARD; x.beginPath(); x.arc(X, Y, 6, 0, TWO_PI); x.fill(); x.strokeStyle = INK; x.lineWidth = 2; x.stroke();
      if (X - lastLabel > 90) {
        x.font = F(600, 12); x.fillStyle = INK; x.textAlign = X > gx + gw - 40 ? 'right' : 'center';
        x.fillText(mk.label, X, Y + (Y < gy + 22 ? 22 : -12)); lastLabel = X;
      }
      x.globalAlpha = 1;
    }
    const nx = gx + gw * tau / T; x.fillStyle = INK; x.fillRect(nx - 1, gy - 6, 2, gh + 12);
    x.beginPath(); x.moveTo(nx - 6, gy - 12); x.lineTo(nx + 6, gy - 12); x.lineTo(nx, gy - 4); x.closePath(); x.fill();
    if (view.chartHover != null && !view.recording) {
      const hx = gx + gw * view.chartHover / T;
      x.save(); x.setLineDash([4, 4]); x.strokeStyle = SOFT; x.lineWidth = 1; x.beginPath(); x.moveTo(hx + 0.5, gy - 4); x.lineTo(hx + 0.5, gy + gh + 4); x.stroke(); x.restore();
      const t = '第 ' + view.chartHover + ' 回合'; x.font = F(600, 12); const tw = x.measureText(t).width + 14;
      const bx = clamp(hx - tw / 2, gx, gx + gw - tw);
      x.fillStyle = INK; rrect(x, bx, gy + gh + 10, tw, 20, 10); x.fill(); x.fillStyle = CARD; x.textAlign = 'center'; x.fillText(t, bx + tw / 2, gy + gh + 24);
    }
    x.font = F(400, 12); x.fillStyle = SOFT; x.textAlign = 'left'; x.fillText('第 0 回合', gx, gy + gh + 24);
    x.textAlign = 'right'; x.fillText('第 ' + m.T + ' 回合', gx + gw, gy + gh + 24);
    x.fillStyle = SOFT; x.font = F(400, 12); x.textAlign = 'center'; x.fillText('◆ 航道遭遇战（越大损失越多）    斜线阴影 = 对峙（20 回合以上没有大规模交火）', gx + gw / 2, gy + gh + 24);
  }

  /* ---------- intro & victory ---------- */
  drawIntro(x, alpha, t) {
    const m = this.m, P = m.P, cx = W / 2, cy = H / 2;
    x.save(); x.globalAlpha = alpha;
    x.fillStyle = css(PAPER); x.fillRect(0, 0, W, H);
    x.strokeStyle = 'rgba(120,105,80,0.06)'; x.lineWidth = 1;
    for (let g = 0; g <= W; g += 48) { x.beginPath(); x.moveTo(g + 0.5, 0); x.lineTo(g + 0.5, H); x.stroke(); }
    for (let g = 0; g <= H; g += 48) { x.beginPath(); x.moveTo(0, g + 0.5); x.lineTo(W, g + 0.5); x.stroke(); }
    // the lane network, faint, behind the title
    { const k = 430 / (m.mapR || 60), c = Math.cos(this.rot), sn = Math.sin(this.rot), P2 = q => [cx + k * (q.x * c - q.y * sn), cy + 20 - k * (q.x * sn + q.y * c)];
      x.strokeStyle = 'rgba(120,105,80,0.13)'; x.lineWidth = 2;
      for (const l of m.lanes) { const a = P2(m.planets[l.a]), b = P2(m.planets[l.b]); x.beginPath(); x.moveTo(a[0], a[1]); x.lineTo(b[0], b[1]); x.stroke(); }
      x.fillStyle = 'rgba(120,105,80,0.10)'; for (const q of m.planets) { const a = P2(q); x.beginPath(); x.arc(a[0], a[1], 5 + 3 * q.size, 0, TWO_PI); x.fill(); } }
    const rise = (1 - easeOut(clamp(t / 1.0, 0, 1))) * 18;
    x.textAlign = 'center'; x.fillStyle = SOFT; x.font = F(600, 18);
    x.fillText('STAR FLEET  ·  星际舰队', cx, cy - 210 + rise);
    x.fillStyle = INK; x.font = F(400, 24);
    x.fillText((P === 2 ? '1 对 1 对决' : P + ' 人混战') + (m.seed != null ? '  ·  地图 #' + m.seed : '') + '  ·  ' + m.NP + ' 颗行星', cx, cy - 168 + rise);
    x.fillStyle = RULE; x.fillRect(cx - 160, cy - 138 + rise, 320, 1);
    if (P === 2) {
      x.globalAlpha = alpha * sstep(0.3, 0.9, t);
      const L0 = this.slot[0] === 0 ? 0 : 1;
      for (const p of [L0, 1 - L0]) {
        const L = p === L0, X = cx + (L ? -90 : 90);
        x.font = F(800, 76); x.textAlign = L ? 'right' : 'left'; x.fillStyle = this.hex[p]; x.fillText(short(m.names[p], 16), X, cy + 28);
      }
      x.font = F(300, 34); x.fillStyle = SOFT; x.textAlign = 'center'; x.fillText('vs', cx, cy + 20);
    } else {
      for (let p = 0; p < P; p++) {
        x.globalAlpha = alpha * sstep(0.25 + p * 0.15, 0.75 + p * 0.15, t);
        const col = p % 2, row = Math.floor(p / 2), X = cx + (col ? 70 : -70), Y = cy + 10 + row * 100;
        x.font = F(800, 62); x.textAlign = col ? 'left' : 'right'; x.fillStyle = this.hex[p]; x.fillText(short(m.names[p], 16), X, Y);
      }
    }
    x.restore();
  }

  drawVictory(x, e) {
    const m = this.m, end = m.end, L = this.layout.map, cx = L.x + L.w / 2, cy = L.y + L.h / 2 + 10;
    x.save();
    x.fillStyle = css(PAPER, 0.82 * sstep(0, 0.8, e)); x.fillRect(L.x - 20, L.y - 10, L.w + 40, L.h + 14);
    const win = end.winner, wc = win != null ? this.hex[win] : INK, ko = end.kind === 'ko';
    x.textAlign = 'center'; x.textBaseline = 'middle';
    if (ko && e < 2.0) {
      const s = 1 + 0.22 * Math.pow(1 - clamp(e / 0.35, 0, 1), 3);
      const a = clamp(e / 0.2, 0, 1) * (1 - sstep(1.45, 1.95, e));
      x.save(); x.translate(cx, cy); x.rotate(-0.09); x.scale(s, s); x.globalAlpha = a;
      x.strokeStyle = RED; x.lineWidth = 9; rrect(x, -300, -110, 600, 220, 18); x.stroke();
      x.lineWidth = 2.5; rrect(x, -282, -92, 564, 184, 12); x.stroke();
      x.fillStyle = RED; x.font = F(900, 150); x.fillText('K.O.', 0, 6);
      x.restore();
    }
    const t0 = ko ? 1.85 : 0.3, a = sstep(t0, t0 + 0.6, e);
    if (a > 0) {
      x.globalAlpha = a;
      const lift = (1 - easeOut(clamp((e - t0) / 0.8, 0, 1))) * 24;
      const P = m.P, bw = P <= 2 ? 300 : 210, gap = 16, n = P, rowW = n * bw + (n - 1) * gap, cw = Math.max(760, rowW + 80), ch = 380;
      const X0 = cx - cw / 2, Y0 = cy - ch / 2 + lift;
      x.fillStyle = CARD; rrect(x, X0, Y0, cw, ch, 18); x.fill(); x.strokeStyle = RULE; x.lineWidth = 1; x.stroke();
      x.textAlign = 'center'; x.fillStyle = SOFT; x.font = F(600, 18);
      x.fillText(end.draw ? '对局结束' : '胜者', cx, Y0 + 44);
      x.fillStyle = wc; x.font = F(800, 72); x.fillText(win != null ? short(m.names[win], 18) : '平局', cx, Y0 + 108);
      x.fillStyle = INK; x.font = F(400, 22); x.fillText(end.reason + ' · 第 ' + end.turn + ' 回合', cx, Y0 + 164);
      const ord = [...Array(P).keys()].sort((p, q) => end.ranks[p] - end.ranks[q] || end.scores[q] - end.scores[p]);
      const x0 = cx - rowW / 2;
      ord.forEach((p, i) => {
        const X = x0 + i * (bw + gap), Y = Y0 + 210;
        x.fillStyle = css(this.rgb[p], 0.1); rrect(x, X, Y, bw, 130, 12); x.fill();
        x.fillStyle = this.hex[p]; x.fillRect(X, Y, bw, 4);
        x.textAlign = 'left'; x.font = F(700, 16); x.fillStyle = SOFT; x.fillText('第 ' + end.ranks[p] + ' 名', X + 18, Y + 32);
        x.font = F(700, 22); x.fillStyle = this.hex[p]; x.fillText(short(m.names[p], 14), X + 18, Y + 64);
        const ea = m.eliminatedAt[p];
        x.font = F(800, 26); x.fillStyle = INK; x.fillText(ea != null && !(win === p) ? '第 ' + ea + ' 回合出局' : fmt(end.scores[p]) + ' 分', X + 18, Y + 104);
      });
    }
    x.restore();
  }
}
SF.Renderer = Renderer;
SF.W = W; SF.H = H;
})(typeof window !== 'undefined' ? window : globalThis);
