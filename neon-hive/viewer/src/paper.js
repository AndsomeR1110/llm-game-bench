/* Neon Hive replay viewer · paper style (layout A, chosen 2026-12-15).
 * Flat paper palette, a flat 2D sand-table board (darker = more troops; the old 3D columns stay behind board:'3d'), broadcast scoreboard, player cards on both sides,
 * an advantage bar estimated from the score, a clickable win-rate curve, a commentary note and a collapse card.
 * Same interface as NH.Renderer in core.js: new NH.PaperRenderer(model, {makeCanvas, scale, colors}).render(ctx, view)
 * No glow, no flashes: every change eases in over the turn. */
(function (root) {
'use strict';
const NH = root.NH || (typeof require !== 'undefined' ? require('./core.js') : null);
const W = 1920, H = 1080, SQ3 = Math.sqrt(3), TILT = 0.56;
const clamp = (x, a, b) => x < a ? a : x > b ? b : x;
const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const easeOut = t => 1 - Math.pow(1 - t, 3);
const lerp = (a, b, t) => a + (b - a) * t;
const hex2rgb = h => { h = String(h).replace('#', ''); if (h.length === 3) h = h.split('').map(c => c + c).join(''); const n = parseInt(h, 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const css = (c, a) => a == null || a >= 1 ? 'rgb(' + (c[0] | 0) + ',' + (c[1] | 0) + ',' + (c[2] | 0) + ')' : 'rgba(' + (c[0] | 0) + ',' + (c[1] | 0) + ',' + (c[2] | 0) + ',' + (+a).toFixed(3) + ')';
const fmt = n => { n = Math.round(n); if (n >= 100000) return Math.round(n / 1000) + 'k'; return n.toLocaleString('en-US'); };

NH.PAPER_COLORS = ['#3F6A9E', '#B85C45', '#5E8B5A', '#B58A3C', '#7A5C9E', '#3E8A8A', '#9E5C7A', '#6B6B6B'];
const PAPER = hex2rgb('#F0EBE1'), CARD = '#FAF7F1', INK = '#25231F', SOFT = '#857E72', RULE = '#DCD5C8';
const SHADE = hex2rgb('#2A2520'), NEUT = hex2rgb('#E2DBCD'), ROCK = hex2rgb('#B5AC9C'), PLATE = '#D9D1C2', RED = '#A8473A';
const FONT = '"Inter","PingFang SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC","WenQuanYi Zen Hei",system-ui,sans-serif';
const F = (w, px) => w + ' ' + px + 'px ' + FONT;
const CORN = []; for (let i = 0; i < 6; i++) { const a = (60 * i - 30) * Math.PI / 180; CORN.push([Math.cos(a), Math.sin(a)]); }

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

class PaperRenderer {
  constructor(m, opts) {
    this.m = m; this.o = opts || {}; this.S = this.o.scale || 1; this.makeCanvas = this.o.makeCanvas;
    const cols = (this.o.colors && this.o.colors.length ? this.o.colors : []).concat(NH.PAPER_COLORS);
    this.rgb = []; for (let p = 0; p < Math.max(8, m.P); p++) this.rgb.push(hex2rgb(cols[p % cols.length]));
    this.hex = this.rgb.map(c => css(c));
    const P = m.P, N = m.N, T = m.T;
    this.layout = { map: { x: 400, y: 182, w: 1120, h: 690 }, chart: { x: 50, y: 890, w: 1820, h: 168 } };
    // mirror so that seat 0 starts on the left (a reflection keeps every adjacency)
    let s0 = -1; for (let i = 0; i < N; i++) if (m.spawnOf[i] === 0) { s0 = i; break; }
    this.flip = s0 >= 0 && m.px[s0] > 0.01 ? -1 : 1;
    this.fx = Float32Array.from(m.px, v => v * this.flip);
    this.order = Array.from({ length: N }, (_, i) => i).sort((a, b) => (m.py[a] - m.py[b]) || (this.fx[a] - this.fx[b]));
    this.topX = new Float32Array(N); this.topY = new Float32Array(N); this.hgt = new Float32Array(N); this.vis = new Uint8Array(N);
    this.lastSc = 0;
    this.flat = (this.o.board || '2d') !== '3d';
    this.rims = new Map(); this.frontCache = new Map();
    // per-turn derived series
    this.score = new Float32Array((T + 1) * P);
    for (let k = 0; k <= T; k++) for (let p = 0; p < P; p++) this.score[k * P + p] = m.statCells[k * P + p] + m.statTroops[k * P + p];
    this.adv = new Float32Array((T + 1) * P);
    for (let k = 0; k <= T; k++) { const a = this.advOf(Array.from({ length: P }, (_, p) => this.score[k * P + p])); for (let p = 0; p < P; p++) this.adv[k * P + p] = a[p]; }
    // column height reference: the tallest stack, smoothed so columns do not jump
    const raw = new Float32Array(T + 1);
    for (let k = 0; k <= T; k++) { let mx = 0; const o = k * N; for (let i = 0; i < N; i++) if (m.owner[o + i] >= 0 && m.troops[o + i] > mx && m.voidFrom[i] > k) mx = m.troops[o + i]; raw[k] = Math.max(120, mx); }
    this.tref = new Float32Array(T + 1); this.tref[0] = raw[0];
    for (let k = 1; k <= T; k++) this.tref[k] = this.tref[k - 1] + (raw[k] - this.tref[k - 1]) * 0.3;
    this.totalEnergy = new Int16Array(T + 1); this.energyOf = new Int16Array((T + 1) * P); this.bigOf = new Int32Array((T + 1) * P);
    for (let k = 0; k <= T; k++) { const o = k * N; for (let i = 0; i < N; i++) { if (m.voidFrom[i] <= k) continue; const w = m.owner[o + i]; if (m.energy[i]) { this.totalEnergy[k]++; if (w >= 0) this.energyOf[k * P + w]++; } if (w >= 0 && m.troops[o + i] > this.bigOf[k * P + w]) this.bigOf[k * P + w] = m.troops[o + i]; } }
    this.hotCache = new Map(); this.noteCache = new Map();
    this.marks = this.buildMarks();
    if (this.makeCanvas) this.prepBackground();
  }

  /** Advantage estimate from the score only: the engine has no evaluation. 2 players: tanh-sharpened, more: plain share. */
  advOf(s) {
    const tot = s.reduce((a, b) => a + b, 0) || 1;
    if (s.length === 2) { const p = 0.5 + 0.5 * Math.tanh(8 * (s[0] - s[1]) / tot); return [p, 1 - p]; }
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
    const pc = this.makeCanvas(12, 12), px = pc.getContext('2d');
    px.fillStyle = '#E6DFD2'; px.fillRect(0, 0, 12, 12);
    px.strokeStyle = 'rgba(120,105,80,0.22)'; px.lineWidth = 1;
    px.beginPath(); px.moveTo(-3, 15); px.lineTo(15, -3); px.moveTo(-3, 3); px.lineTo(3, -3); px.moveTo(9, 15); px.lineTo(15, 9); px.stroke();
    this.hatchCanvas = pc;
  }

  /* ---------- turn bookkeeping ---------- */
  stateIndex(tau) { return clamp(Math.floor(tau + 0.5), 0, this.m.T); }
  frac(tau) { const k = clamp(Math.ceil(tau - 1e-9), 0, this.m.T); const kp = Math.max(0, k - 1); return { k, kp, f: k === 0 ? 1 : sstep(0.05, 0.85, tau - kp) }; }
  stat(arr, k, kp, f, p) { const P = this.m.P; return lerp(arr[kp * P + p], arr[k * P + p], f); }

  /** hottest front of turn k: the border edge whose 3-hex neighbourhood carries the most troops */
  hot(k) {
    if (this.hotCache.has(k)) return this.hotCache.get(k);
    const m = this.m, N = m.N, P = m.P, o = k * N, own = m.owner, tr = m.troops, fx = this.fx, py = m.py;
    const alive = i => m.voidFrom[i] > k;
    const edges = [];
    for (let i = 0; i < N; i++) {
      const wi = own[o + i]; if (wi < 0 || !alive(i)) continue;
      for (let d = 0; d < 6; d++) {
        const j = m.nbr[i * 6 + d]; if (j < i || !alive(j)) continue; const wj = own[o + j];
        if (wj < 0 || wj === wi) continue;
        edges.push([i, j, (fx[i] + fx[j]) / 2, (py[i] + py[j]) / 2, tr[o + i] + tr[o + j]]);
      }
    }
    let best = null, bh = -1;
    for (const e of edges) { let h = 0; for (const g of edges) { const dx = g[2] - e[2], dy = g[3] - e[3]; if (dx * dx + dy * dy < 9) h += g[4]; } if (h > bh) { bh = h; best = e; } }
    const res = { cells: new Set(), troops: new Array(P).fill(0), cx: 0, cy: 0, ok: !!best };
    if (best) {
      let n = 0;
      for (const g of edges) { const dx = g[2] - best[2], dy = g[3] - best[3]; if (dx * dx + dy * dy < 9) { res.cells.add(g[0]); res.cells.add(g[1]); res.cx += g[2]; res.cy += g[3]; n++; } }
      res.cx /= n; res.cy /= n;
      for (let i = 0; i < N; i++) if (alive(i) && own[o + i] >= 0) { const dx = fx[i] - best[2], dy = py[i] - best[3]; if (dx * dx + dy * dy < 12) res.troops[own[o + i]] += tr[o + i]; }
    }
    if (this.hotCache.size > 400) this.hotCache.clear();
    this.hotCache.set(k, res); return res;
  }

  radiusVis(tau) { const { k, kp, f } = this.frac(tau); return lerp(this.m.radiusAt[kp], this.m.radiusAt[k], f); }
  camRadius(tau, mode) {
    const m = this.m;
    if (mode !== 'storm') return m.R + 0.35;
    let r = m.R + 0.35, prev = m.R;
    for (const c of m.collapses) { const drop = prev - m.radiusAt[c.turn]; prev = m.radiusAt[c.turn]; r -= drop * sstep(c.turn - 0.4, c.turn + 1.6, tau); }
    return Math.max(r + 0.6, m.minRadius + 1.4);
  }
  camera(tau, view) {
    const L = this.layout.map, Rv = this.camRadius(tau, view.cam) + 0.15;
    if (this.flat) {
      const sc = Math.min(L.w / (SQ3 * (2 * Rv + 1)), (L.h - 8) / (3 * Rv + 2)) * (view.zoom || 1);
      return { sc, ox: L.x + L.w / 2 + (view.panX || 0), oy: L.y + L.h / 2 + (view.panY || 0) };
    }
    let sc = Math.min(L.w / (SQ3 * (2 * Rv + 1)), L.h / ((3 * Rv + 1.5) * TILT + 3.4));
    sc *= view.zoom || 1;
    return { sc, ox: L.x + L.w / 2 + (view.panX || 0), oy: L.y + L.h / 2 + 1.55 * sc / (view.zoom || 1) + (view.panY || 0) };
  }
  /** screen point -> cell index, using the column tops of the last frame (front-most first) */
  pick(x, y) {
    if (!this.lastSc) return -1;
    const s = this.lastSc;
    if (this.flat) {
      let best = -1, bd = 0.8;
      for (let i = 0; i < this.m.N; i++) { if (!this.vis[i]) continue; const dx = (x - this.topX[i]) / s, dy = (y - this.topY[i]) / s, d = dx * dx + dy * dy; if (d < bd) { bd = d; best = i; } }
      return best;
    }
    for (let n = this.order.length - 1; n >= 0; n--) {
      const i = this.order[n]; if (!this.vis[i]) continue;
      const dx = (x - this.topX[i]) / s, dy = (y - this.topY[i]) / (s * TILT);
      if (dx * dx + dy * dy < 0.8) return i;
      // side faces
      if (Math.abs(dx) < 0.85 && y > this.topY[i] && y < this.topY[i] + this.hgt[i] + s * TILT * 0.5) return i;
    }
    return -1;
  }
  cellInfo(i, tau) {
    const m = this.m, k = this.stateIndex(tau);
    return { q: m.cq[i], r: m.cr[i], ring: m.ring[i], mountain: !!m.mountain[i], energy: !!m.energy[i], void: m.voidFrom[i] <= k,
      owner: m.owner[k * m.N + i], troops: m.troops[k * m.N + i], turn: m.turnNo[k] };
  }

  /* ---------- frame ---------- */
  render(ctx, view) {
    const m = this.m, S = this.S, tau = clamp(view.tau, 0, m.T);
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
    if (this.bg) ctx.drawImage(this.bg, 0, 0); else { ctx.fillStyle = css(PAPER); ctx.fillRect(0, 0, W * S, H * S); }
    ctx.setTransform(S, 0, 0, S, 0, 0);
    ctx.textBaseline = 'alphabetic';
    if (this.flat) this.drawBoardFlat(ctx, tau, view); else this.drawBoard(ctx, tau, view);
    this.drawHUD(ctx, tau, view);
    if (view.endTime != null && view.endTime >= 0 && tau >= m.T - 1e-6) this.drawVictory(ctx, view.endTime);
    if (view.intro > 0) this.drawIntro(ctx, view.intro, view.introT || 0);
    ctx.restore();
  }

  colH(t, w, i, tref, sc) {
    if (this.m.mountain[i]) return 0.5 * sc;
    if (w < 0) return (t > 0 ? 0.16 : 0.1) * sc;
    return sc * (0.24 + 2.9 * Math.min(1.25, Math.sqrt(t / tref)));
  }

  drawBoard(x, tau, view) {
    const m = this.m, N = m.N, L = this.layout.map;
    const cam = this.camera(tau, view), sc = cam.sc, ox = cam.ox, oy = cam.oy;
    const { k, kp, f } = this.frac(tau);
    const tref = lerp(this.tref[kp], this.tref[k], f);
    x.save();
    x.beginPath(); x.rect(L.x - 20, L.y - 10, L.w + 40, L.h + 14); x.clip();
    // ground plates: whole original map hatched, live area solid
    const plate = (R, dy, fill) => {
      x.beginPath();
      for (let j = 0; j < 6; j++) { const a = Math.PI / 3 * j, r = SQ3 * (R + 0.55) * sc; x.lineTo(ox + Math.cos(a) * r, oy + Math.sin(a) * r * TILT + dy); }
      x.closePath(); x.fillStyle = fill; x.fill();
    };
    const outerR = view.cam === 'storm' ? Math.min(m.R, this.camRadius(tau, 'storm') + 1.6) : m.R;
    plate(outerR, sc * 0.28, '#D3CBBB');
    if (this.hatchCanvas && this._patCtx !== x) { try { this._pat = x.createPattern(this.hatchCanvas, 'repeat'); } catch (e) { this._pat = null; } this._patCtx = x; }
    plate(outerR, 0, this._pat || '#E6DFD2');
    const rv = this.radiusVis(tau);
    plate(rv, sc * 0.22, '#C9C0AF');
    plate(rv, 0, PLATE);
    // next collapse warning: steady ramp, never blinking
    const nc = m.collapses.find(c => c.turn > tau + 1e-6) || null;
    const warn = nc ? sstep(nc.turn - 3.2, nc.turn - 1, tau) : 0;
    if (warn > 0.01) {
      x.save(); x.setLineDash([sc * 0.35, sc * 0.25]);
      x.beginPath();
      for (let j = 0; j < 6; j++) { const a = Math.PI / 3 * j, r = SQ3 * (nc.ring - 1 + 0.55) * sc; x.lineTo(ox + Math.cos(a) * r, oy + Math.sin(a) * r * TILT); }
      x.closePath(); x.strokeStyle = css(hex2rgb(RED), 0.85 * warn); x.lineWidth = Math.max(1.5, sc * 0.08); x.stroke();
      x.restore();
    }
    const own = m.owner, tr = m.troops, oA = kp * N, oB = k * N;
    const hotA = this.hot(kp), hotB = this.hot(k);
    const fights = this.fightsAt(k);
    const ft = tau - kp;
    this.vis.fill(0);
    const C = CORN;
    for (const i of this.order) {
      const vf = m.voidFrom[i];
      if (vf <= kp && !(kp === 0 && vf === 0)) continue;
      const dying = vf === k && k > kp ? f : 0;
      if (dying >= 1) continue;
      const w0 = own[oA + i], w1 = own[oB + i];
      const base = w => m.mountain[i] ? ROCK : w >= 0 ? this.rgb[w] : NEUT;
      const h0 = this.colH(tr[oA + i], w0, i, tref, sc), h1 = this.colH(tr[oB + i], w1, i, tref, sc);
      let col, h;
      if (w0 !== w1 && !dying) {
        // a capture: the old column sinks, the colour turns at the bottom, the new column rises
        const lo = 0.12 * sc, g = sstep(0.4, 0.6, f);
        col = mix(base(w0), base(w1), g);
        h = f < 0.5 ? lerp(h0, lo, sstep(0, 0.5, f)) : lerp(lo, h1, sstep(0.5, 1, f));
      } else { col = base(w0); h = lerp(h0, h1, f); }
      if (dying > 0) { col = mix(col, hex2rgb(PLATE), dying); h *= 1 - dying; }
      const X = ox + this.fx[i] * sc, Y = oy + m.py[i] * sc * TILT;
      if (X < L.x - 60 || X > L.x + L.w + 60 || Y < L.y - 200 || Y > L.y + L.h + 60) continue;
      const s = sc * 0.94 * (1 - 0.35 * dying);
      x.globalAlpha = 1 - dying * 0.6;
      const tp = j => [X + C[j][0] * s, Y + C[j][1] * s * TILT - h];
      for (const [a, b, sh] of [[1, 2, 0.34], [2, 3, 0.18]]) {
        const A = tp(a), B = tp(b);
        x.beginPath(); x.moveTo(A[0], A[1]); x.lineTo(B[0], B[1]); x.lineTo(B[0], B[1] + h); x.lineTo(A[0], A[1] + h); x.closePath();
        x.fillStyle = css(mix(col, SHADE, sh)); x.fill();
      }
      x.beginPath(); for (let j = 0; j < 6; j++) { const p = tp(j); j ? x.lineTo(p[0], p[1]) : x.moveTo(p[0], p[1]); } x.closePath();
      x.fillStyle = css(m.mountain[i] ? mix(col, [255, 255, 255], 0.12) : col); x.fill();
      x.globalAlpha = 1;
      this.topX[i] = X; this.topY[i] = Y - h; this.hgt[i] = h; this.vis[i] = 1;
      if (m.mountain[i]) {
        const cy = Y - h; x.strokeStyle = 'rgba(60,50,40,0.45)'; x.lineWidth = Math.max(0.8, sc * 0.04);
        x.beginPath(); x.moveTo(X - s * 0.4, cy + s * 0.1); x.lineTo(X - s * 0.13, cy - s * 0.12); x.lineTo(X + s * 0.05, cy + s * 0.02); x.lineTo(X + s * 0.19, cy - s * 0.14); x.lineTo(X + s * 0.42, cy + s * 0.1); x.stroke();
      }
      if (m.energy[i] && !dying) {
        const cy = Y - h, r = s * 0.22, ow = f < 0.5 ? w0 : w1;
        x.fillStyle = ow >= 0 ? 'rgba(250,247,241,0.95)' : '#8E8676';
        x.beginPath(); x.moveTo(X, cy - r * TILT); x.lineTo(X + r, cy); x.lineTo(X, cy + r * TILT); x.lineTo(X - r, cy); x.closePath(); x.fill();
      }
      // outlines: main front (cross-faded between turns), doomed ring, hover
      const ha = (hotA.cells.has(i) ? 1 - f : 0) + (hotB.cells.has(i) ? f : 0);
      const doomed = warn > 0.01 && vf === nc.turn;
      if (ha > 0.02 || doomed || view.hover === i) {
        x.beginPath(); for (let j = 0; j < 6; j++) { const p = tp(j); j ? x.lineTo(p[0], p[1]) : x.moveTo(p[0], p[1]); } x.closePath();
        if (doomed) { x.strokeStyle = css(hex2rgb(RED), 0.75 * warn); x.lineWidth = Math.max(1.2, sc * 0.06); x.stroke(); }
        if (ha > 0.02) { x.strokeStyle = css([37, 35, 31], ha); x.lineWidth = Math.max(1.5, sc * 0.085); x.stroke(); }
        if (view.hover === i) { x.strokeStyle = INK; x.lineWidth = Math.max(2, sc * 0.12); x.stroke(); }
      }
    }
    this.lastSc = sc;
    // fights of this turn: a thin ink ring that widens and fades, no flash
    if (fights.length && k > 0) {
      const u = clamp((ft - 0.1) / 0.9, 0, 1);
      if (u > 0 && u < 1) for (const fg of fights) {
        const i = m.idx(fg.q, fg.r); if (i < 0 || !this.vis[i]) continue;
        const c = fg.win >= 0 ? mix(this.rgb[fg.win], SHADE, 0.35) : [37, 35, 31];
        const r = sc * (0.55 + 0.55 * easeOut(u));
        x.beginPath(); x.ellipse(this.topX[i], this.topY[i], r, r * TILT, 0, 0, Math.PI * 2);
        x.strokeStyle = css(c, 0.55 * (1 - u) * fg.mag); x.lineWidth = Math.max(1, sc * 0.07); x.stroke();
      }
    }
    if (view.orders) this.drawOrders(x, tau, cam);
    // labels: the tallest stacks and the main front pin
    const placed = [];
    const pins = [];
    const pinFor = (hs) => {
      let top = Infinity; for (const i of hs.cells) if (this.vis[i]) top = Math.min(top, this.topY[i]);
      return top === Infinity ? null : { X: ox + hs.cx * sc, Y: top - 46, troops: hs.troops };
    };
    const pA = hotA.ok ? pinFor(hotA) : null, pB = hotB.ok ? pinFor(hotB) : null;
    if (pA && pB && Math.hypot(pA.X - pB.X, pA.Y - pB.Y) < 300) pins.push({ X: lerp(pA.X, pB.X, f), Y: lerp(pA.Y, pB.Y, f), a: 1, troops: pA.troops.map((v, p) => lerp(v, pB.troops[p], f)) });
    else {
      if (pA && f < 0.5) pins.push(Object.assign(pA, { a: 1 - sstep(0, 0.5, f) }));
      if (pB && f >= 0.5) pins.push(Object.assign(pB, { a: sstep(0.5, 1, f) }));
      if (pA && !pB && f >= 0.5) pins.push(Object.assign(pA, { a: 1 - sstep(0.5, 1, f) }));
      if (pB && !pA && f < 0.5) pins.push(Object.assign(pB, { a: sstep(0, 0.5, f) }));
    }
    for (const p of pins) placed.push([p.X, p.Y, 240]);
    if (view.numbers !== false) {
      const cand = new Map();
      const top = (kk, wgt) => {
        const o = kk * N, arr = [];
        for (let i = 0; i < N; i++) if (m.voidFrom[i] > kk && own[o + i] >= 0) arr.push(i);
        arr.sort((a, b) => tr[o + b] - tr[o + a]);
        for (const i of arr.slice(0, 10)) cand.set(i, (cand.get(i) || 0) + wgt);
      };
      top(kp, 1 - f); top(k, f);
      const list = [...cand.entries()].filter(e => e[1] > 0.02).sort((a, b) => (tr[oB + b[0]] + tr[oA + b[0]]) - (tr[oB + a[0]] + tr[oA + a[0]]));
      let n = 0; const maxN = m.P <= 2 ? 7 : 8;
      x.textAlign = 'center'; x.textBaseline = 'middle'; x.font = F(700, 14);
      for (const [i, a] of list) {
        if (n >= maxN || !this.vis[i]) continue;
        const X = this.topX[i], Y = this.topY[i] - 20;
        if (placed.some(([px, py, pw]) => Math.abs(px - X) < pw / 2 + 34 && Math.abs(py - Y) < 28)) continue;
        placed.push([X, Y, 64]); n++;
        const t = fmt(lerp(tr[oA + i], tr[oB + i], f)), w = x.measureText(t).width + 14;
        x.globalAlpha = Math.min(1, a);
        x.fillStyle = CARD; rrect(x, X - w / 2, Y - 11, w, 22, 11); x.fill(); x.strokeStyle = INK; x.lineWidth = 1; x.stroke();
        x.fillStyle = INK; x.fillText(t, X, Y + 1);
      }
      x.globalAlpha = 1;
    }
    for (const p of pins) {
      x.globalAlpha = p.a;
      x.strokeStyle = INK; x.lineWidth = 1.5; x.beginPath(); x.moveTo(p.X, p.Y + 18); x.lineTo(p.X, p.Y + 40); x.stroke();
      const parts = p.troops.map((v, q) => [v, q]).filter(e => e[0] > 0.5).sort((a, b) => b[0] - a[0]).slice(0, 3);
      x.font = F(700, 16); x.textAlign = 'left'; x.textBaseline = 'middle';
      const head = '主战场  ';
      let w = x.measureText(head).width + 34; const segs = [];
      parts.forEach(([v, q], j) => { const t = (j ? ' : ' : '') + fmt(v); segs.push([t, q]); w += x.measureText(t).width; });
      let X = p.X - w / 2;
      x.fillStyle = INK; rrect(x, X, p.Y - 16, w, 34, 17); x.fill();
      X += 17; x.fillStyle = CARD; x.fillText(head, X, p.Y + 1); X += x.measureText(head).width;
      for (const [t, q] of segs) { x.fillStyle = css(mix(this.rgb[q], [255, 255, 255], 0.45)); x.fillText(t, X, p.Y + 1); X += x.measureText(t).width; }
    }
    x.globalAlpha = 1; x.textBaseline = 'alphabetic';
    x.restore();
  }

  /* ---------- flat 2D sand table (default board) ---------- */
  rimEdges(R) {
    if (this.rims.has(R)) return this.rims.get(R);
    const m = this.m, out = [];
    for (let i = 0; i < m.N; i++) if (m.ring[i] === R) for (let d = 0; d < 6; d++) { const j = m.nbr[i * 6 + d]; if (j >= 0 && m.ring[j] <= R) continue; out.push(i * 6 + d); }
    this.rims.set(R, out); return out;
  }
  fronts(k) {
    if (this.frontCache.has(k)) return this.frontCache.get(k);
    const m = this.m, N = m.N, o = k * N, own = m.owner, out = new Map();
    for (let i = 0; i < N; i++) {
      const wi = own[o + i]; if (wi < 0 || m.voidFrom[i] <= k) continue;
      for (let d = 0; d < 6; d++) {
        const j = m.nbr[i * 6 + d]; if (j < i || m.voidFrom[j] <= k) continue;
        const wj = own[o + j]; if (wj < 0 || wj === wi) continue;
        out.set(i * 6 + d, 1);
      }
    }
    const hs = this.hot(k);
    for (const e of out.keys()) { const i = (e / 6) | 0, j = m.nbr[e]; if (hs.cells.has(i) && hs.cells.has(j)) out.set(e, 2); }
    if (this.frontCache.size > 400) this.frontCache.clear();
    this.frontCache.set(k, out); return out;
  }
  edgeXY(e, ox, oy, sc) {
    const i = (e / 6) | 0, d = e % 6, X = ox + this.fx[i] * sc, Y = oy + this.m.py[i] * sc, a = CORN[d], b = CORN[(d + 1) % 6], fl = this.flip;
    return [X + fl * a[0] * sc, Y + a[1] * sc, X + fl * b[0] * sc, Y + b[1] * sc];
  }
  strokeEdges(x, list, ox, oy, sc) {
    x.beginPath();
    for (const e of list) { const p = this.edgeXY(e, ox, oy, sc); x.moveTo(p[0], p[1]); x.lineTo(p[2], p[3]); }
    x.stroke();
  }

  drawBoardFlat(x, tau, view) {
    const m = this.m, N = m.N, L = this.layout.map;
    const cam = this.camera(tau, view), sc = cam.sc, ox = cam.ox, oy = cam.oy;
    const { k, kp, f } = this.frac(tau);
    const tref = lerp(this.tref[kp], this.tref[k], f), ref = Math.max(40, tref * 0.35);
    const own = m.owner, tr = m.troops, oA = kp * N, oB = k * N;
    const fl = this.flip, C = CORN;
    const hexAt = (X, Y, s) => { x.moveTo(X + fl * C[0][0] * s, Y + C[0][1] * s); for (let j = 1; j < 6; j++) x.lineTo(X + fl * C[j][0] * s, Y + C[j][1] * s); x.closePath(); };
    const inView = (X, Y) => X > L.x - 40 && X < L.x + L.w + 40 && Y > L.y - 40 && Y < L.y + L.h + 40;
    x.save();
    x.beginPath(); x.rect(L.x - 12, L.y - 14, L.w + 24, L.h + 24); x.clip();
    x.lineJoin = 'round'; x.lineCap = 'round';
    // collapsed cells simply leave the picture: the board shrinks with the safe zone
    const nc = m.collapses.find(c => c.turn > tau + 1e-6) || null;
    const warn = nc ? sstep(nc.turn - 3.2, nc.turn - 1, tau) : 0;
    const MID = hex2rgb('#ECE6DB'), RR = hex2rgb(RED);
    const colOf = (w, t, i) => {
      if (m.mountain[i]) return hex2rgb('#C6BBA6');
      if (w < 0) return t > 0 ? hex2rgb('#E3DCCF') : hex2rgb('#E9E3D8');
      return mix(PAPER, this.rgb[w], 0.24 + 0.76 * Math.sqrt(Math.min(1, t / ref)));
    };
    this.vis.fill(0);
    const doomedList = [], ridge = [];
    for (let i = 0; i < N; i++) {
      const vf = m.voidFrom[i];
      if (vf <= kp && !(kp === 0 && vf === 0)) continue;
      const dying = vf === k && k > kp ? sstep(0.1, 0.9, f) : 0;
      if (dying >= 1) continue;
      const X = ox + this.fx[i] * sc, Y = oy + m.py[i] * sc; if (!inView(X, Y)) continue;
      const w0 = own[oA + i], w1 = own[oB + i], t0 = tr[oA + i], t1 = tr[oB + i];
      let col;
      if (w0 !== w1) col = f < 0.5 ? mix(colOf(w0, t0, i), MID, sstep(0.15, 0.5, f)) : mix(MID, colOf(w1, t1, i), sstep(0.5, 0.85, f));
      else col = colOf(w0, lerp(t0, t1, f), i);
      const doomed = warn > 0.01 && vf === nc.turn;
      if (doomed) { col = mix(col, RR, 0.1 * warn); doomedList.push(i); }
      x.globalAlpha = 1 - dying;
      // mountains are drawn full size so neighbouring ones merge into one ridge; other cells keep a paper gap
      x.beginPath(); hexAt(X, Y, sc * (m.mountain[i] ? 1.02 : 0.955) * (1 - 0.25 * dying)); x.fillStyle = css(col); x.fill();
      if (m.mountain[i] && !dying) ridge.push(i);
      if (m.energy[i]) {
        const r = sc * 0.26, ow = f < 0.5 ? w0 : w1;
        x.strokeStyle = ow >= 0 ? css(PAPER) : INK; x.lineWidth = Math.max(1, sc * 0.09);
        x.beginPath(); x.moveTo(X, Y - r); x.lineTo(X + r, Y); x.lineTo(X, Y + r); x.lineTo(X - r, Y); x.closePath(); x.stroke();
      }
      x.globalAlpha = 1;
      if (!dying) { this.topX[i] = X; this.topY[i] = Y; this.hgt[i] = 0; this.vis[i] = 1; }
    }
    this.lastSc = sc;
    // ridges: merged cells with one outline around each connected range, so a range reads as one shape
    if (ridge.length) {
      const isM = new Uint8Array(N); for (const i of ridge) isM[i] = 1;
      const outline = [], lone = [];
      for (const i of ridge) {
        let deg = 0;
        for (let d = 0; d < 6; d++) { const j = m.nbr[i * 6 + d]; if (j >= 0 && isM[j]) deg++; else outline.push(i * 6 + d); }
        if (!deg) lone.push(i);
      }
      x.strokeStyle = 'rgba(95,82,62,0.6)'; x.lineWidth = Math.max(1, sc * 0.08); this.strokeEdges(x, outline, ox, oy, sc);
      x.strokeStyle = 'rgba(88,75,56,0.6)';
      x.lineWidth = Math.max(1, sc * 0.08);
      for (const i of lone) { const X = this.topX[i], Y = this.topY[i], q = sc; x.beginPath(); x.moveTo(X - q * 0.38, Y + q * 0.16); x.lineTo(X, Y - q * 0.24); x.lineTo(X + q * 0.38, Y + q * 0.16); x.stroke(); }
    }
    // the live board's edge (thin ink), and the next ring to go (dashed red, ramps in a few turns ahead)
    const rA = m.radiusAt[kp], rB = m.radiusAt[k];
    x.lineWidth = Math.max(1, sc * 0.06);
    if (rA === rB) { x.strokeStyle = 'rgba(37,35,31,0.45)'; this.strokeEdges(x, this.rimEdges(rB), ox, oy, sc); }
    else { x.strokeStyle = css([37, 35, 31], 0.45 * (1 - f)); this.strokeEdges(x, this.rimEdges(rA), ox, oy, sc); x.strokeStyle = css([37, 35, 31], 0.45 * f); this.strokeEdges(x, this.rimEdges(rB), ox, oy, sc); }
    x.setLineDash([Math.max(4, sc * 0.36), Math.max(3, sc * 0.24)]);
    if (warn > 0.01 && nc.ring - 1 >= 0) { x.strokeStyle = css(RR, 0.9 * warn); x.lineWidth = Math.max(1.5, sc * 0.11); this.strokeEdges(x, this.rimEdges(nc.ring - 1), ox, oy, sc); }
    x.setLineDash([]);
    if (doomedList.length) {
      x.beginPath(); for (const i of doomedList) hexAt(this.topX[i] || ox + this.fx[i] * sc, oy + m.py[i] * sc, sc * 0.86);
      x.strokeStyle = css(RR, 0.55 * warn); x.lineWidth = Math.max(1, sc * 0.06); x.stroke();
    }
    // fronts: thin ink on every border, heavy ink on the main one; both cross-fade over the turn
    const FA = this.fronts(kp), FB = this.fronts(k), thin = new Map(), heavy = new Map();
    const add = (F, wgt) => { for (const [e, v] of F) { thin.set(e, (thin.get(e) || 0) + wgt); if (v === 2) heavy.set(e, (heavy.get(e) || 0) + wgt); } };
    add(FA, 1 - f); add(FB, f);
    const bucket = (mp) => { const b = new Map(); for (const [e, a] of mp) { if (a < 0.03) continue; const q = Math.min(4, Math.round(a * 4)); if (!q) continue; if (!b.has(q)) b.set(q, []); b.get(q).push(e); } return b; };
    x.lineWidth = Math.max(1, sc * 0.075);
    for (const [q, list] of bucket(thin)) { x.strokeStyle = css([37, 35, 31], 0.5 * q / 4); this.strokeEdges(x, list, ox, oy, sc); }
    x.lineWidth = Math.max(2.5, sc * 0.2);
    for (const [q, list] of bucket(heavy)) { x.strokeStyle = css([37, 35, 31], q / 4); this.strokeEdges(x, list, ox, oy, sc); }
    if (view.hover >= 0 && this.vis[view.hover]) { x.beginPath(); hexAt(this.topX[view.hover], this.topY[view.hover], sc * 0.92); x.strokeStyle = INK; x.lineWidth = Math.max(2, sc * 0.12); x.stroke(); }
    // fights of this turn: a thin ink ring that widens and fades
    const fights = this.fightsAt(k), ft = tau - kp;
    if (fights.length && k > 0) {
      const u = clamp((ft - 0.1) / 0.9, 0, 1);
      if (u > 0 && u < 1) for (const fg of fights) {
        const i = m.idx(fg.q, fg.r); if (i < 0 || !this.vis[i]) continue;
        const c = fg.win >= 0 ? mix(this.rgb[fg.win], SHADE, 0.35) : [37, 35, 31];
        x.beginPath(); x.arc(this.topX[i], this.topY[i], sc * (0.6 + 0.7 * easeOut(u)), 0, Math.PI * 2);
        x.strokeStyle = css(c, 0.6 * (1 - u) * fg.mag); x.lineWidth = Math.max(1, sc * 0.08); x.stroke();
      }
    }
    if (view.orders) this.drawOrders(x, tau, cam);
    // the main battle callout: ink circle, leader line, a label in the empty top corner of the map
    const callFor = (hs) => {
      if (!hs.ok) return null;
      const X = ox + hs.cx * sc, Y = oy + hs.cy * sc, right = hs.cx >= 0;
      return { X, Y, r: Math.max(26, sc * 1.9), right, lx: right ? L.x + L.w - 330 : L.x + 24, ly: L.y + 34, troops: hs.troops };
    };
    const cA = callFor(this.hot(kp)), cB = callFor(this.hot(k)), calls = [];
    if (cA && cB && cA.right === cB.right && Math.hypot(cA.X - cB.X, cA.Y - cB.Y) < 260)
      calls.push({ X: lerp(cA.X, cB.X, f), Y: lerp(cA.Y, cB.Y, f), r: lerp(cA.r, cB.r, f), right: cB.right, lx: cB.lx, ly: cB.ly, a: 1, troops: cA.troops.map((v, p) => lerp(v, cB.troops[p], f)) });
    else {
      if (cA) calls.push(Object.assign(cA, { a: 1 - sstep(0, 0.5, f) }));
      if (cB) calls.push(Object.assign(cB, { a: sstep(0.5, 1, f) }));
    }
    const placed = [];
    for (const c of calls) placed.push([c.X, c.Y, c.r * 2.2, c.r * 2.2]);
    // numbers on the biggest stacks
    if (view.numbers !== false) {
      const cand = new Map();
      const top = (kk, wgt) => { const o = kk * N, arr = []; for (let i = 0; i < N; i++) if (m.voidFrom[i] > kk && own[o + i] >= 0) arr.push(i); arr.sort((a, b) => tr[o + b] - tr[o + a]); for (const i of arr.slice(0, 10)) cand.set(i, (cand.get(i) || 0) + wgt); };
      top(kp, 1 - f); top(k, f);
      const list = [...cand.entries()].filter(e => e[1] > 0.02).sort((a, b) => (tr[oB + b[0]] + tr[oA + b[0]]) - (tr[oB + a[0]] + tr[oA + a[0]]));
      let n = 0; const maxN = m.P <= 2 ? 6 : 8;
      x.textAlign = 'center'; x.textBaseline = 'middle'; x.font = F(700, 12);
      for (const [i, a] of list) {
        if (n >= maxN || !this.vis[i]) continue;
        const X = this.topX[i], Y = this.topY[i] - sc * 0.95;
        if (placed.some(([px, py, pw, ph]) => Math.abs(px - X) < pw / 2 + 26 && Math.abs(py - Y) < (ph || 20) / 2 + 12)) continue;
        placed.push([X, Y, 52, 20]); n++;
        const t = fmt(lerp(tr[oA + i], tr[oB + i], f)), w = x.measureText(t).width + 12;
        x.globalAlpha = Math.min(1, a);
        x.fillStyle = CARD; rrect(x, X - w / 2, Y - 9, w, 18, 9); x.fill(); x.strokeStyle = 'rgba(37,35,31,0.7)'; x.lineWidth = 1; x.stroke();
        x.fillStyle = INK; x.fillText(t, X, Y + 1);
      }
      x.globalAlpha = 1;
    }
    for (const c of calls) {
      if (c.a < 0.01) continue;
      x.globalAlpha = c.a;
      x.strokeStyle = INK; x.lineWidth = 1.4;
      x.beginPath(); x.arc(c.X, c.Y, c.r, 0, Math.PI * 2); x.stroke();
      const parts = c.troops.map((v, q) => [v, q]).filter(e => e[0] > 0.5).sort((a, b) => b[0] - a[0]).slice(0, 3);
      x.font = F(400, 15);
      const segs = parts.map(([v, q]) => [short(m.names[q], 12) + ' ' + fmt(v) + ' 兵', q]);
      const sep = ' ／ ', sw = x.measureText(sep).width;
      let lw = 0; segs.forEach(([t], j) => lw += x.measureText(t).width + (j ? sw : 0));
      x.font = F(700, 19); lw = Math.max(lw, x.measureText('A · 主战场').width, 180);
      const lx = c.right ? Math.min(c.lx, L.x + L.w - lw - 16) : c.lx, ly = c.ly;
      // leader: from the circle towards the label's underline
      const ux = c.right ? lx - 8 : lx + lw + 8, uy = ly + 10;
      const dx = ux - c.X, dy = uy - c.Y, dl = Math.hypot(dx, dy) || 1;
      x.fillStyle = 'rgba(240,235,225,0.93)'; x.fillRect(lx - 8, ly - 26, lw + 16, 82);
      x.beginPath(); x.moveTo(c.X + dx / dl * c.r, c.Y + dy / dl * c.r); x.lineTo(ux, uy); x.lineTo(c.right ? lx + lw + 4 : lx - 4, uy); x.stroke();
      x.textAlign = 'left'; x.textBaseline = 'alphabetic';
      x.fillStyle = INK; x.font = F(700, 19); x.fillText('A · 主战场', lx, ly);
      x.font = F(400, 15); let X = lx;
      segs.forEach(([t, q], j) => {
        if (j) { x.fillStyle = SOFT; x.fillText(sep, X, ly + 34); X += sw; }
        x.fillStyle = css(mix(this.rgb[q], SHADE, 0.15)); x.fillText(t, X, ly + 34); X += x.measureText(t).width;
      });
      x.fillStyle = SOFT; x.font = F(400, 13); x.fillText('前线附近 2 格内的兵力', lx, ly + 54);
    }
    x.globalAlpha = 1; x.textBaseline = 'alphabetic';
    x.restore();
  }

  fightsAt(k) {
    const t = this.m.raw.turns[k - 1]; if (!t || !Array.isArray(t.fights)) return [];
    const out = [];
    for (const fg of t.fights) {
      if (!Array.isArray(fg) || fg.length < 3) continue;
      let tot = 0; for (let j = 2; j < fg.length; j++) tot += (fg[j] && fg[j][1]) || 0;
      if (tot < 12) continue;
      out.push({ q: fg[0], r: fg[1], tot, win: fg[2] ? fg[2][0] : -1 });
    }
    out.sort((a, b) => b.tot - a.tot);
    const top = out.slice(0, 6), mx = top.length ? top[0].tot : 1;
    for (const o of top) o.mag = 0.35 + 0.65 * Math.sqrt(o.tot / mx);
    return top;
  }

  drawOrders(x, tau, cam) {
    const m = this.m, k = Math.ceil(tau - 1e-9);
    if (k < 1 || k > m.T) return;
    const t = m.raw.turns[k - 1]; if (!t || !Array.isArray(t.orders)) return;
    const f = tau - (k - 1), e = easeOut(clamp(f / 0.7, 0, 1)), a = 1 - sstep(0.65, 0.98, f);
    if (a <= 0) return;
    const sc = cam.sc;
    x.lineCap = 'round';
    for (let p = 0; p < t.orders.length && p < m.P; p++) {
      const os = t.orders[p]; if (!Array.isArray(os)) continue;
      const c = mix(this.rgb[p], SHADE, 0.45);
      for (const od of os) {
        const n = od[4] || 0; if (n < 8) continue;
        const i = m.idx(od[0], od[1]), j = m.idx(od[2], od[3]); if (i < 0 || j < 0 || !this.vis[i]) continue;
        const fx0 = this.topX[i], fy0 = this.topY[i], tx = this.vis[j] ? this.topX[j] : fx0, ty = this.vis[j] ? this.topY[j] : fy0;
        const ex = lerp(fx0, tx, e), ey = lerp(fy0, ty, e);
        x.beginPath(); x.moveTo(fx0, fy0); x.lineTo(ex, ey);
        x.strokeStyle = css(c, 0.7 * a); x.lineWidth = Math.max(1, sc * (0.04 + 0.025 * Math.log2(1 + n))); x.stroke();
      }
    }
  }

  /* ---------- HUD ---------- */
  ranks(k) { const P = this.m.P, s = []; for (let p = 0; p < P; p++) s.push([this.score[k * P + p], p]); s.sort((a, b) => b[0] - a[0]); const r = []; s.forEach(([, p], i) => r[p] = i + 1); return r; }
  alive(p, k) { const e = this.m.eliminatedAt[p]; return e == null || e > k; }

  drawHUD(x, tau, view) {
    const m = this.m, P = m.P, { k, kp, f } = this.frac(tau), ks = this.stateIndex(tau);
    const sc = []; for (let p = 0; p < P; p++) sc.push(this.stat(this.score, k, kp, f, p));
    this.drawScoreboard(x, sc, ks);
    this.drawAdvBar(x, sc, tau);
    const rk = this.ranks(ks);
    if (P <= 2) {
      this.drawPlayerCard(x, 0, 50, 200, 330, 400, tau, rk[0]);
      if (P > 1) this.drawPlayerCard(x, 1, W - 380, 200, 330, 400, tau, rk[1]);
      this.drawNote(x, tau, 50, 624, 330, 236);
      this.drawStorm(x, tau, W - 380, 624, 330, 236);
    } else {
      const slots = [[50, 200], [50, 540], [W - 380, 200], [W - 380, 540]];
      for (let p = 0; p < Math.min(P, 4); p++) this.drawPlayerCard(x, p, slots[p][0], slots[p][1], 330, 320, tau, rk[p]);
    }
    this.drawChart(x, tau, view);
  }

  drawScoreboard(x, sc, ks) {
    const m = this.m, P = m.P, X0 = 400, Y0 = 22, w = 1120, h = 96;
    card(x, X0, Y0, w, h);
    x.textAlign = 'center'; x.fillStyle = SOFT; x.font = F(600, 13); x.fillText('回合', X0 + w / 2, Y0 + 30);
    x.fillStyle = INK; x.font = F(800, 34); x.fillText(String(m.turnNo[ks] || 0), X0 + w / 2, Y0 + 68);
    x.font = F(400, 13); x.fillStyle = SOFT; x.fillText('/ ' + (m.maxTurns || m.turnNo[m.T] || m.T), X0 + w / 2, Y0 + 86);
    if (P <= 2) {
      for (let p = 0; p < P; p++) {
        const Lf = p === 0, bw = 180, bx = Lf ? X0 + w / 2 - 70 - bw : X0 + w / 2 + 70;
        x.fillStyle = this.hex[p]; rrect(x, bx, Y0 + 12, bw, h - 24, 10); x.fill();
        x.fillStyle = CARD; x.font = F(800, 42); x.textAlign = 'center'; x.fillText(fmt(sc[p]), bx + bw / 2, Y0 + 64);
        x.textAlign = Lf ? 'right' : 'left'; x.fillStyle = INK; x.font = F(700, 26);
        const nx = Lf ? bx - 24 : bx + bw + 24; x.fillText(short(m.names[p], 18), nx, Y0 + 52);
        x.font = F(400, 14); x.fillStyle = SOFT; x.fillText('得分', nx, Y0 + 74);
      }
    } else {
      const slot = (w / 2 - 70) / 2;
      for (let p = 0; p < Math.min(P, 4); p++) {
        const Lf = p < 2, j = p % 2, bx = Lf ? X0 + 16 + j * slot : X0 + w / 2 + 70 + j * slot;
        const out = !this.alive(p, ks);
        x.globalAlpha = out ? 0.45 : 1;
        x.fillStyle = this.hex[p]; rrect(x, bx, Y0 + 14, 8, h - 28, 4); x.fill();
        x.textAlign = 'left'; x.fillStyle = INK; x.font = F(700, 18); x.fillText(short(m.names[p], 14), bx + 20, Y0 + 40);
        x.font = F(800, 30); x.fillText(out ? '出局' : fmt(sc[p]), bx + 20, Y0 + 76);
        x.globalAlpha = 1;
      }
    }
  }

  drawAdvBar(x, sc, tau) {
    const m = this.m, P = m.P, X0 = 560, Y0 = 150, w = 800, a = this.advOf(sc);
    x.textAlign = 'left'; x.font = F(600, 13); x.fillStyle = SOFT;
    x.fillText(P === 2 ? '优势（按得分估算）' : '得分占比', X0, Y0 - 8);
    let cx = X0;
    for (let p = 0; p < P; p++) { const ww = w * a[p]; if (ww > 2) { x.fillStyle = this.hex[p]; x.fillRect(cx, Y0, ww - 2, 10); } cx += ww; }
    x.fillStyle = INK; x.fillRect(X0 + w / 2 - 1, Y0 - 4, 2, 18);
    x.font = F(700, 15); x.fillStyle = INK;
    if (P === 2) { x.textAlign = 'right'; x.fillText(Math.round(a[0] * 100) + '%', X0 - 12, Y0 + 10); x.textAlign = 'left'; x.fillText(Math.round(a[1] * 100) + '%', X0 + w + 12, Y0 + 10); }
    else {
      const R = this.m.radiusAt[this.stateIndex(tau)], nc = m.collapses.find(c => c.turn > tau + 1e-6);
      x.textAlign = 'right'; x.font = F(600, 13); x.fillStyle = nc && nc.turn - tau <= 3 ? RED : SOFT;
      x.fillText('安全半径 ' + R + (nc ? ' · ' + Math.ceil(nc.turn - tau) + ' 回合后塌陷' : ''), X0 + w, Y0 - 8);
    }
  }

  drawPlayerCard(x, p, X0, Y0, w, h, tau, rank) {
    const m = this.m, P = m.P, { k, kp, f } = this.frac(tau), ks = this.stateIndex(tau);
    const out = !this.alive(p, ks);
    card(x, X0, Y0, w, h);
    x.fillStyle = this.hex[p]; x.beginPath(); x.arc(X0 + 40, Y0 + 44, 18, 0, Math.PI * 2); x.fill();
    x.textAlign = 'left'; x.fillStyle = INK; x.font = F(700, 24); x.fillText(short(m.names[p], 16), X0 + 72, Y0 + 44);
    x.font = F(400, 14); x.fillStyle = SOFT; x.fillText('座位 ' + (p + 1) + (out ? '' : ' · 第 ' + rank + ' 名'), X0 + 72, Y0 + 66);
    const hA = this.hot(kp).troops[p] || 0, hB = this.hot(k).troops[p] || 0;
    const rows = [['领土', fmt(this.stat(m.statCells, k, kp, f, p)) + ' 格'], ['兵力', fmt(this.stat(m.statTroops, k, kp, f, p))],
      ['能源格', this.energyOf[ks * P + p] + ' / ' + this.totalEnergy[ks]], ['主战场兵力', fmt(lerp(hA, hB, f))]];
    const bank = m.bank[ks * P + p];
    if (bank != null && bank >= 0) rows.push(['备用时间', (bank / 1000).toFixed(1) + ' 秒']);
    else rows.push(['最大兵团', fmt(this.bigOf[ks * P + p])]);
    const rh = Math.min(44, (h - 100) / rows.length);
    rows.forEach(([a, b], r) => {
      const y = Y0 + 104 + r * rh;
      x.fillStyle = RULE; x.fillRect(X0 + 24, y - rh + 14, w - 48, 1);
      x.font = F(400, 16); x.fillStyle = SOFT; x.textAlign = 'left'; x.fillText(a, X0 + 24, y);
      x.font = F(600, 20); x.fillStyle = INK; x.textAlign = 'right'; x.fillText(b, X0 + w - 24, y);
    });
    const sy = Y0 + 104 + rows.length * rh, sh = Y0 + h - 24 - sy;
    if (sh > 50) {
      x.textAlign = 'left'; x.font = F(400, 13); x.fillStyle = SOFT; x.fillText('得分走势', X0 + 24, sy + 4);
      let mx = 1; for (let kk = 0; kk <= m.T; kk++) for (let q = 0; q < P; q++) mx = Math.max(mx, this.score[kk * P + q]);
      const gx = X0 + 24, gw = w - 48, gy = sy + 16, gh = sh - 16, T = Math.max(1, m.T);
      const pts = []; for (let kk = 0; kk <= Math.floor(tau); kk++) pts.push([gx + gw * kk / T, gy + gh * (1 - this.score[kk * P + p] / mx)]);
      if (tau > Math.floor(tau)) pts.push([gx + gw * tau / T, gy + gh * (1 - this.stat(this.score, k, kp, f, p) / mx)]);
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
      x.font = F(500, 14); x.fillText('第 ' + m.turnNo[m.eliminatedAt[p]] + ' 回合', 0, 20);
      x.restore();
    }
  }

  drawStorm(x, tau, X0, Y0, w, h) {
    const m = this.m, ks = this.stateIndex(tau), R = m.radiusAt[ks];
    card(x, X0, Y0, w, h);
    x.textAlign = 'left'; x.font = F(700, 16); x.fillStyle = INK; x.fillText('塌陷', X0 + 22, Y0 + 38);
    x.font = F(800, 56); x.fillText(String(R), X0 + 22, Y0 + 112);
    x.font = F(400, 14); x.fillStyle = SOFT; x.fillText('当前安全半径', X0 + 22, Y0 + 138);
    const nc = m.collapses.find(c => c.turn > tau + 1e-6);
    if (nc) {
      const n = Math.ceil(nc.turn - tau);
      x.font = F(700, 22); x.fillStyle = n <= 3 ? RED : INK; x.fillText(n + ' 回合后 → ' + (nc.ring - 1), X0 + 130, Y0 + 104);
    } else { x.font = F(600, 18); x.fillStyle = SOFT; x.fillText('不再塌陷', X0 + 130, Y0 + 104); }
    const total = Math.max(1, m.R - m.minRadius), done = m.R - R, bw = (w - 44 - (total - 1) * 4) / total;
    for (let r = 0; r < total; r++) { x.fillStyle = r < done ? RED : RULE; x.fillRect(X0 + 22 + r * (bw + 4), Y0 + 176, bw, 10); }
    x.font = F(400, 13); x.fillStyle = SOFT; x.fillText('已塌陷 ' + done + ' 圈 · 最小半径 ' + m.minRadius, X0 + 22, Y0 + 212);
  }

  /* ---------- commentary ---------- */
  noteAt(k) {
    if (this.noteCache.has(k)) return this.noteCache.get(k);
    const m = this.m, P = m.P, nm = p => short(m.names[p], 14);
    let note = null;
    const ev = m.events.filter(e => e.turn <= k && e.turn > k - 7 && e.turn > 0);
    const e = ev[ev.length - 1];
    if (e) {
      const t = m.turnNo[e.turn];
      if (e.kind === 'collapse') {
        const lost = new Array(P).fill(0), o = (e.turn - 1) * m.N;
        for (let i = 0; i < m.N; i++) if (m.voidFrom[i] === e.turn && m.owner[o + i] >= 0) lost[m.owner[o + i]]++;
        const ord = lost.map((v, p) => [v, p]).filter(a => a[0] > 0).sort((a, b) => b[0] - a[0]);
        let txt = '外圈塌陷，安全区缩到半径 ' + e.radius + '。';
        if (ord.length) txt += ord.slice(0, 2).map(([v, p], j) => (j ? '，' : '') + nm(p) + ' 被吞掉 ' + v + ' 格').join('') + '。';
        else txt += '这一圈上没有人的地盘。';
        note = { k0: e.turn, head: '外圈塌陷', text: txt };
      } else if (e.kind === 'lead') {
        const s = []; for (let p = 0; p < P; p++) s.push([this.score[e.turn * P + p], p]); s.sort((a, b) => b[0] - a[0]);
        note = { k0: e.turn, head: '领先易主', text: nm(e.p) + ' 反超领先，得分 ' + fmt(s[0][0]) + ' 比 ' + fmt(s[1][0]) + '。' };
      } else if (e.kind === 'elim') {
        note = { k0: e.turn, head: '出局', text: nm(e.p) + ' 在第 ' + t + ' 回合失去了最后一块地盘，出局。' };
      } else if (e.kind === 'timeout' || e.kind === 'malformed' || e.kind === 'crashed') {
        const what = { timeout: '第一次超时', malformed: '第一次输出了无效指令', crashed: '程序崩溃' }[e.kind];
        note = { k0: e.turn, head: '选手状态', text: nm(e.p) + ' 在第 ' + t + ' 回合' + what + '。' };
      }
    }
    if (!note) {
      const b = Math.max(1, k - (k % 6));
      const hs = this.hot(Math.min(b, m.T));
      let txt;
      if (b <= 2 || !hs.ok) {
        const s = []; for (let p = 0; p < P; p++) s.push(nm(p) + ' ' + m.statCells[b * P + p] + ' 格');
        txt = '双方还没正面接触，先抢地盘：' + s.join('，') + '。';
      } else {
        const ht = hs.troops.map((v, p) => [v, p]).sort((a, c) => c[0] - a[0]);
        txt = nm(ht[0][1]) + ' 在主战场压上了 ' + fmt(ht[0][0]) + ' 兵，' + nm(ht[1][1]) + ' 有 ' + fmt(ht[1][0]) + '。';
        if (ht[0][0] > 1.6 * ht[1][0]) txt = txt.slice(0, -1) + '，局部优势明显。';
        else if (ht[0][0] < 1.15 * ht[1][0]) txt = txt.slice(0, -1) + '，两边僵持。';
      }
      const nc = m.collapses.find(c => c.turn > b);
      if (nc && nc.turn - b <= 8) txt += '再过 ' + (nc.turn - b) + ' 回合外圈塌陷，安全区缩到半径 ' + (nc.ring - 1) + '。';
      note = { k0: b, head: '战况', text: txt };
    }
    if (this.noteCache.size > 400) this.noteCache.clear();
    this.noteCache.set(k, note); return note;
  }

  drawNote(x, tau, X0, Y0, w, h) {
    const m = this.m, ks = this.stateIndex(tau), n = this.noteAt(ks);
    card(x, X0, Y0, w, h);
    x.fillStyle = INK; rrect(x, X0 + 22, Y0 + 20, 54, 24, 12); x.fill();
    x.fillStyle = CARD; x.font = F(700, 13); x.textAlign = 'center'; x.fillText('解说', X0 + 49, Y0 + 37);
    x.textAlign = 'left'; x.font = F(400, 13); x.fillStyle = SOFT; x.fillText(n.head + ' · 第 ' + m.turnNo[n.k0] + ' 回合', X0 + 88, Y0 + 37);
    x.globalAlpha = sstep(n.k0 - 0.5, n.k0 + 0.2, tau);
    x.font = F(400, 18); x.fillStyle = INK; wrap(x, n.text, X0 + 22, Y0 + 80, w - 44, 30, 5);
    x.globalAlpha = 1;
  }

  /* ---------- curve ---------- */
  buildMarks() {
    const m = this.m, out = [];
    for (const e of m.events) {
      if (e.kind === 'lead') out.push({ k: e.turn, p: e.p, label: short(m.names[e.p], 10) + ' 反超' });
      else if (e.kind === 'elim') out.push({ k: e.turn, p: e.p, label: short(m.names[e.p], 10) + ' 出局' });
    }
    if (m.end && m.end.kind === 'ko' && m.end.winner != null) out.push({ k: m.T, p: m.end.winner, label: 'K.O.' });
    return out;
  }
  chartGeom() { const C = this.layout.chart; return { C, gx: C.x + 200, gw: C.w - 230, gy: C.y + 20, gh: C.h - 50 }; }
  /** screen point -> turn index on the curve (snapping to a marked moment), or null */
  chartHit(x, y) {
    const { C, gx, gw } = this.chartGeom(), T = this.m.T;
    if (x < C.x || x > C.x + C.w || y < C.y || y > C.y + C.h || x < gx - 12 || x > gx + gw + 12) return null;
    let k = clamp(Math.round((x - gx) / gw * T), 0, T);
    for (const mk of this.marks) if (Math.abs(gx + gw * mk.k / T - x) < 9) { k = mk.k; break; }
    for (const c of this.m.collapses) if (Math.abs(gx + gw * c.turn / T - x) < 6) { k = c.turn; break; }
    return k;
  }
  inChart(x, y) { const C = this.layout.chart; return x >= C.x && x <= C.x + C.w && y >= C.y && y <= C.y + C.h; }

  drawChart(x, tau, view) {
    const m = this.m, P = m.P, T = Math.max(1, m.T), { C, gx, gw, gy, gh } = this.chartGeom();
    card(x, C.x, C.y, C.w, C.h);
    x.textAlign = 'left'; x.font = F(700, 16); x.fillStyle = INK; x.fillText(P === 2 ? '胜率曲线' : '得分占比曲线', C.x + 22, C.y + 32);
    x.font = F(400, 13); x.fillStyle = SOFT; x.fillText(P === 2 ? '按得分估算' : '每人得分 / 全场得分', C.x + 22, C.y + 52);
    if (!view.recording && !view.reveal) x.fillText('点击曲线跳到该回合', C.x + 22, C.y + 72);
    const reveal = !!view.reveal;
    // vertical scale: zoom in on close games, labelled with the real values
    let span;
    if (P === 2) { span = 0.12; for (let kk = 0; kk <= m.T; kk++) span = Math.max(span, Math.abs(this.adv[kk * P] - 0.5)); span = Math.min(0.5, span * 1.12); }
    else span = 1;
    const yOf = v => P === 2 ? gy + gh * (0.5 - (v - 0.5) / span / 2) : gy + gh * (1 - v / span);
    const stackMid = (kk, p) => { let b = 0; for (let q = 0; q < p; q++) b += this.adv[kk * P + q]; return gy + gh * (1 - b - this.adv[kk * P + p] / 2); };
    x.strokeStyle = RULE; x.lineWidth = 1;
    const midY = P === 2 ? yOf(0.5) : gy + gh;
    x.beginPath(); x.moveTo(gx, Math.round(midY) + 0.5); x.lineTo(gx + gw, Math.round(midY) + 0.5); x.stroke();
    x.font = F(400, 11); x.fillStyle = SOFT; x.textAlign = 'right';
    if (P === 2) { x.fillText('50%', gx - 8, midY + 4); x.fillText(Math.round((0.5 + span) * 100) + '%', gx - 8, gy + 8); }
    else { x.fillText('100%', gx - 8, gy + 8); x.fillText('0', gx - 8, gy + gh + 4); }
    for (const c of m.collapses) {
      const X = gx + gw * c.turn / T; x.fillStyle = 'rgba(37,35,31,0.08)'; x.fillRect(X, gy, 1, gh);
      x.fillStyle = c.turn <= tau + 1e-6 ? RED : 'rgba(168,71,58,0.35)';
      x.beginPath(); x.moveTo(X - 5, gy + gh + 9); x.lineTo(X + 5, gy + gh + 9); x.lineTo(X, gy + gh + 1); x.closePath(); x.fill();
    }
    const { k, kp, f } = this.frac(tau);
    const series = (p, upto) => {
      const pts = [];
      const kmax = Math.min(m.T, Math.floor(upto + 1e-9));
      for (let kk = 0; kk <= kmax; kk++) pts.push([gx + gw * kk / T, yOf(this.adv[kk * P + p])]);
      if (upto < m.T && upto > kmax) pts.push([gx + gw * upto / T, yOf(this.stat(this.adv, k, kp, f, p))]);
      return pts;
    };
    const drawSeries = (upto, alpha) => {
      x.globalAlpha = alpha;
      if (P === 2) {
        const pts = series(0, upto); if (pts.length < 2) { x.globalAlpha = 1; return; }
        for (const [p, above] of [[0, true], [1, false]]) {
          x.save(); x.beginPath(); x.rect(gx, above ? gy - 4 : midY, gw + 2, above ? midY - gy + 4 : gy + gh - midY + 4); x.clip();
          x.beginPath(); x.moveTo(pts[0][0], midY); for (const q of pts) x.lineTo(q[0], q[1]); x.lineTo(pts[pts.length - 1][0], midY); x.closePath();
          x.fillStyle = css(this.rgb[p], 0.32); x.fill(); x.restore();
        }
        x.beginPath(); pts.forEach((q, i) => i ? x.lineTo(q[0], q[1]) : x.moveTo(q[0], q[1])); x.strokeStyle = INK; x.lineWidth = 2; x.stroke();
      } else {
        // 100 % stacked shares: each band is one player's part of the total score
        const kmax = Math.min(m.T, Math.floor(upto + 1e-9)), ks = [];
        for (let kk = 0; kk <= kmax; kk++) ks.push([kk, kk]);
        if (upto < m.T && upto > kmax) ks.push([upto, -1]);
        const val = (kk, p) => kk >= 0 ? this.adv[kk * P + p] : this.stat(this.adv, k, kp, f, p);
        const base = ks.map(() => 0);
        for (let p = 0; p < P; p++) {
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
      x.fillStyle = this.hex[0]; x.fillText(short(m.names[0], 14) + ' 优势', gx + 6, gy + 12);
      x.fillStyle = this.hex[1]; x.fillText(short(m.names[1], 14) + ' 优势', gx + 6, gy + gh - 6);
    }
    // marked moments
    let lastLabel = -1e9;
    for (const mk of this.marks) {
      const past = mk.k <= tau + 1e-6;
      if (!past && reveal) continue;
      const X = gx + gw * mk.k / T, Y = P === 2 ? yOf(this.adv[mk.k * P]) : stackMid(Math.max(0, mk.k - (this.adv[mk.k * P + mk.p] > 0.01 ? 0 : 1)), mk.p);
      x.globalAlpha = past ? 1 : 0.35;
      x.fillStyle = CARD; x.beginPath(); x.arc(X, Y, 6, 0, Math.PI * 2); x.fill(); x.strokeStyle = INK; x.lineWidth = 2; x.stroke();
      if (X - lastLabel > 90) {
        x.font = F(600, 12); x.fillStyle = INK; x.textAlign = X > gx + gw - 40 ? 'right' : 'center';
        x.fillText(mk.label, X, Y + (Y < gy + 22 ? 22 : -12)); lastLabel = X;
      }
      x.globalAlpha = 1;
    }
    // playhead
    const nx = gx + gw * tau / T; x.fillStyle = INK; x.fillRect(nx - 1, gy - 6, 2, gh + 12);
    x.beginPath(); x.moveTo(nx - 6, gy - 12); x.lineTo(nx + 6, gy - 12); x.lineTo(nx, gy - 4); x.closePath(); x.fill();
    if (view.chartHover != null && !view.recording) {
      const hx = gx + gw * view.chartHover / T;
      x.save(); x.setLineDash([4, 4]); x.strokeStyle = SOFT; x.lineWidth = 1; x.beginPath(); x.moveTo(hx + 0.5, gy - 4); x.lineTo(hx + 0.5, gy + gh + 4); x.stroke(); x.restore();
      const t = '第 ' + m.turnNo[view.chartHover] + ' 回合'; x.font = F(600, 12); const tw = x.measureText(t).width + 14;
      const bx = clamp(hx - tw / 2, gx, gx + gw - tw);
      x.fillStyle = INK; rrect(x, bx, gy + gh + 10, tw, 20, 10); x.fill(); x.fillStyle = CARD; x.textAlign = 'center'; x.fillText(t, bx + tw / 2, gy + gh + 24);
    }
    x.font = F(400, 12); x.fillStyle = SOFT; x.textAlign = 'left'; x.fillText('第 0 回合', gx, gy + gh + 24);
    x.textAlign = 'right'; x.fillText('第 ' + m.turnNo[m.T] + ' 回合', gx + gw, gy + gh + 24);
    x.fillStyle = RED; x.fillText('▲ 外圈塌陷', gx + gw - 110, gy + gh + 24);
  }

  /* ---------- intro & victory ---------- */
  drawIntro(x, alpha, t) {
    const m = this.m, P = m.P, cx = W / 2, cy = H / 2;
    x.save(); x.globalAlpha = alpha;
    x.fillStyle = css(PAPER); x.fillRect(0, 0, W, H);
    x.strokeStyle = 'rgba(120,105,80,0.06)'; x.lineWidth = 1;
    for (let g = 0; g <= W; g += 48) { x.beginPath(); x.moveTo(g + 0.5, 0); x.lineTo(g + 0.5, H); x.stroke(); }
    for (let g = 0; g <= H; g += 48) { x.beginPath(); x.moveTo(0, g + 0.5); x.lineTo(W, g + 0.5); x.stroke(); }
    const rise = (1 - easeOut(clamp(t / 1.0, 0, 1))) * 18;
    x.textAlign = 'center'; x.fillStyle = SOFT; x.font = F(600, 18);
    x.fillText('NEON HIVE  ·  霓虹蜂巢', cx, cy - 210 + rise);
    x.fillStyle = INK; x.font = F(400, 24);
    x.fillText((m.mode === 'duel' ? '1 对 1 对决' : P + ' 人混战') + (m.seed != null ? '  ·  地图 #' + m.seed : ''), cx, cy - 168 + rise);
    x.fillStyle = RULE; x.fillRect(cx - 160, cy - 138 + rise, 320, 1);
    if (P === 2) {
      const a2 = sstep(0.3, 0.9, t);
      x.globalAlpha = alpha * a2;
      for (const p of [0, 1]) {
        const L = p === 0, X = cx + (L ? -90 : 90);
        x.font = F(800, 76); x.textAlign = L ? 'right' : 'left'; x.fillStyle = this.hex[p];
        x.fillText(short(m.names[p], 16), X, cy + 28);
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
      x.fillText(end.kind === 'draw' ? '对局结束' : '胜者', cx, Y0 + 44);
      x.fillStyle = wc; x.font = F(800, 72); x.fillText(win != null ? short(m.names[win], 18) : '平局', cx, Y0 + 108);
      x.fillStyle = INK; x.font = F(400, 22); x.fillText(end.reason + ' · 第 ' + end.turn + ' 回合', cx, Y0 + 164);
      if (end.scores) {
        const ord = [...Array(P).keys()].sort((p, q) => end.ranks ? end.ranks[p] - end.ranks[q] : end.scores[q] - end.scores[p]);
        const x0 = cx - rowW / 2;
        ord.forEach((p, i) => {
          const X = x0 + i * (bw + gap), Y = Y0 + 210;
          x.fillStyle = css(this.rgb[p], 0.1); rrect(x, X, Y, bw, 130, 12); x.fill();
          x.fillStyle = this.hex[p]; x.fillRect(X, Y, bw, 4);
          x.textAlign = 'left'; x.font = F(700, 16); x.fillStyle = SOFT; x.fillText('第 ' + (end.ranks ? end.ranks[p] : i + 1) + ' 名', X + 18, Y + 32);
          x.font = F(700, 22); x.fillStyle = this.hex[p]; x.fillText(short(m.names[p], 14), X + 18, Y + 64);
          const ea = m.eliminatedAt[p];
          x.font = F(800, 26); x.fillStyle = INK;
          if (ea != null && !(end.scores[p] > 0)) { x.font = F(500, 17); x.fillStyle = SOFT; x.fillText('第 ' + m.turnNo[ea] + ' 回合出局', X + 18, Y + 102); }
          else x.fillText(fmt(end.scores[p] || 0) + ' 分', X + 18, Y + 102);
        });
      }
    }
    x.restore();
  }
}
NH.PaperRenderer = PaperRenderer;
if (typeof module !== 'undefined' && module.exports) module.exports = NH;
})(typeof window !== 'undefined' ? window : globalThis);
