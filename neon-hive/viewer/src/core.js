/* Neon Hive replay viewer: core (no DOM). Parsing, gzip fallback, model, renderer.
 * Runs in the browser (inlined into neonhive_viewer.html) and in Node (tools/render.js). */
(function (root) {
'use strict';
const NH = {};
NH.VERSION = '1.0.0';
const SQ3 = Math.sqrt(3);
const TAU = Math.PI * 2;

/* ------------------------------------------------------------------ palette */
NH.DEFAULT_COLORS = ['#25E8FF', '#FF3FD0', '#A6FF3A', '#FFB22E', '#8C7BFF', '#FF7A59', '#3AFFB4', '#F0F0F0'];
function hexToRgb(h) {
  h = String(h).replace('#', '');
  if (h.length === 3) h = h.split('').map(c => c + c).join('');
  const v = parseInt(h, 16);
  return [(v >> 16) & 255, (v >> 8) & 255, v & 255];
}
function rgba(c, a) { return 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + (+a).toFixed(3) + ')'; }
function mix(a, b, t) { return [a[0] + (b[0] - a[0]) * t | 0, a[1] + (b[1] - a[1]) * t | 0, a[2] + (b[2] - a[2]) * t | 0]; }
NH.hexToRgb = hexToRgb;

/* ------------------------------------------------------------------ easing */
const clamp = (x, a, b) => x < a ? a : x > b ? b : x;
const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const easeInOut = t => t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
const easeOut = t => 1 - Math.pow(1 - t, 3);

/* ------------------------------------------------------------------ gzip (fallback inflater, used when DecompressionStream is missing) */
const LBASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
const LEXT = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const DBASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
const DEXT = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
const CLORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];
function huff(lengths, n) {
  const count = new Uint16Array(16), sym = new Uint16Array(n), offs = new Uint16Array(16);
  for (let i = 0; i < n; i++) count[lengths[i]]++;
  count[0] = 0;
  for (let l = 1; l < 15; l++) offs[l + 1] = offs[l] + count[l];
  for (let i = 0; i < n; i++) if (lengths[i]) sym[offs[lengths[i]]++] = i;
  return { count, sym };
}
let FIXED = null;
function fixedTables() {
  if (FIXED) return FIXED;
  const l = new Uint8Array(288);
  for (let i = 0; i < 144; i++) l[i] = 8;
  for (let i = 144; i < 256; i++) l[i] = 9;
  for (let i = 256; i < 280; i++) l[i] = 7;
  for (let i = 280; i < 288; i++) l[i] = 8;
  const d = new Uint8Array(30).fill(5);
  FIXED = { lit: huff(l, 288), dist: huff(d, 30) };
  return FIXED;
}
/** Inflate raw deflate data starting at `start`; returns {out, end}. */
function inflateRaw(data, start, sizeHint) {
  let inpos = start, bitbuf = 0, bitcnt = 0;
  let out = new Uint8Array(Math.max(1 << 16, sizeHint || data.length * 5)), outlen = 0;
  const need = n => { while (bitcnt < n) { if (inpos >= data.length) throw new Error('gzip 数据被截断'); bitbuf |= data[inpos++] << bitcnt; bitcnt += 8; } };
  const bits = n => { need(n); const v = bitbuf & ((1 << n) - 1); bitbuf >>>= n; bitcnt -= n; return v; };
  const grow = n => { if (outlen + n > out.length) { let nl = out.length * 2; while (nl < outlen + n) nl *= 2; const o = new Uint8Array(nl); o.set(out.subarray(0, outlen)); out = o; } };
  const decode = h => {
    let code = 0, first = 0, index = 0;
    for (let len = 1; len < 16; len++) {
      if (bitcnt < 1) need(1);
      code |= bitbuf & 1; bitbuf >>>= 1; bitcnt--;
      const c = h.count[len];
      if (code - c < first) return h.sym[index + (code - first)];
      index += c; first += c; first <<= 1; code <<= 1;
    }
    throw new Error('gzip 数据损坏（哈夫曼码无效）');
  };
  let last;
  do {
    last = bits(1);
    const type = bits(2);
    if (type === 0) {
      bitbuf = 0; bitcnt = 0;
      if (inpos + 4 > data.length) throw new Error('gzip 数据被截断');
      const len = data[inpos] | (data[inpos + 1] << 8); inpos += 4;
      if (inpos + len > data.length) throw new Error('gzip 数据被截断');
      grow(len); out.set(data.subarray(inpos, inpos + len), outlen); outlen += len; inpos += len;
      continue;
    }
    let lit, dist;
    if (type === 1) { const f = fixedTables(); lit = f.lit; dist = f.dist; }
    else if (type === 2) {
      const nlen = bits(5) + 257, ndist = bits(5) + 1, ncode = bits(4) + 4;
      const cl = new Uint8Array(19);
      for (let i = 0; i < ncode; i++) cl[CLORDER[i]] = bits(3);
      const ch = huff(cl, 19);
      const lens = new Uint8Array(nlen + ndist);
      for (let i = 0; i < nlen + ndist;) {
        const s = decode(ch);
        if (s < 16) lens[i++] = s;
        else {
          let rep, val = 0;
          if (s === 16) { if (i === 0) throw new Error('gzip 数据损坏'); val = lens[i - 1]; rep = 3 + bits(2); }
          else if (s === 17) rep = 3 + bits(3);
          else rep = 11 + bits(7);
          if (i + rep > nlen + ndist) throw new Error('gzip 数据损坏');
          while (rep--) lens[i++] = val;
        }
      }
      lit = huff(lens.subarray(0, nlen), nlen);
      dist = huff(lens.subarray(nlen), ndist);
    } else throw new Error('gzip 数据损坏（块类型无效）');
    for (;;) {
      let s = decode(lit);
      if (s < 256) { if (outlen >= out.length) grow(1); out[outlen++] = s; }
      else if (s === 256) break;
      else {
        s -= 257;
        if (s >= 29) throw new Error('gzip 数据损坏');
        const len = LBASE[s] + bits(LEXT[s]);
        const ds = decode(dist);
        if (ds >= 30) throw new Error('gzip 数据损坏');
        const d = DBASE[ds] + bits(DEXT[ds]);
        if (d > outlen) throw new Error('gzip 数据损坏（回溯距离越界）');
        grow(len);
        for (let i = 0; i < len; i++) { out[outlen] = out[outlen - d]; outlen++; }
      }
    }
  } while (!last);
  return { out: out.subarray(0, outlen), end: inpos };
}
NH.isGzip = u8 => u8.length > 2 && u8[0] === 0x1f && u8[1] === 0x8b;
/** Pure-JS gunzip (handles multi-member files). */
NH.gunzipJS = function (u8) {
  const parts = []; let pos = 0, total = 0;
  while (pos + 10 <= u8.length && u8[pos] === 0x1f && u8[pos + 1] === 0x8b) {
    if (u8[pos + 2] !== 8) throw new Error('不支持的 gzip 压缩方式');
    const flg = u8[pos + 3]; let p = pos + 10;
    if (flg & 4) { const xlen = u8[p] | (u8[p + 1] << 8); p += 2 + xlen; }
    if (flg & 8) { while (p < u8.length && u8[p]) p++; p++; }
    if (flg & 16) { while (p < u8.length && u8[p]) p++; p++; }
    if (flg & 2) p += 2;
    const isize = u8.length >= 4 ? (u8[u8.length - 4] | (u8[u8.length - 3] << 8) | (u8[u8.length - 2] << 16) | (u8[u8.length - 1] << 24)) >>> 0 : 0;
    const r = inflateRaw(u8, p, parts.length === 0 ? isize + 16 : 0);
    parts.push(r.out); total += r.out.length;
    pos = r.end + 8;
  }
  if (parts.length === 1) return parts[0];
  const all = new Uint8Array(total); let o = 0;
  for (const p of parts) { all.set(p, o); o += p.length; }
  return all;
};
/** gunzip using the browser's DecompressionStream when present, else the JS inflater. */
NH.gunzip = async function (u8, opts) {
  opts = opts || {};
  if (!opts.forceJS && typeof DecompressionStream !== 'undefined' && typeof Blob !== 'undefined' && typeof Response !== 'undefined') {
    try {
      const stream = new Blob([u8]).stream().pipeThrough(new DecompressionStream('gzip'));
      const buf = await new Response(stream).arrayBuffer();
      return { bytes: new Uint8Array(buf), method: 'DecompressionStream' };
    } catch (e) { /* fall back below */ }
  }
  return { bytes: NH.gunzipJS(u8), method: 'js-inflate' };
};
NH.bytesToText = async function (u8, opts) {
  let method = 'plain';
  if (NH.isGzip(u8)) { const r = await NH.gunzip(u8, opts); u8 = r.bytes; method = r.method; }
  return { text: new TextDecoder('utf-8').decode(u8), method };
};

/* ------------------------------------------------------------------ parsing */
function classify(o) {
  if (!o || typeof o !== 'object') return null;
  if (o.type) return o.type;
  if (o.map && (o.players || o.rules)) return 'header';
  if (Array.isArray(o.changes) || (o.turn != null && (o.stats || o.orders))) return 'turn';
  if (o.ranks || (o.scores && 'winner' in o)) return 'result';
  return null;
}
NH.parseReplay = function (text) {
  const warnings = [];
  let header = null, result = null; const turns = [];
  let objs = [];
  const head = text.slice(0, 64).trimStart();
  if (head[0] === '[') {
    objs = JSON.parse(text);
  } else {
    let bad = 0, lineNo = 0, start = 0;
    const n = text.length;
    while (start < n) {
      let end = text.indexOf('\n', start); if (end < 0) end = n;
      lineNo++;
      const line = text.slice(start, end).trim();
      start = end + 1;
      if (!line) continue;
      try { objs.push(JSON.parse(line)); }
      catch (e) { bad++; if (bad <= 3) warnings.push('第 ' + lineNo + ' 行不是合法 JSON，已跳过' + (start >= n ? '（文件可能被截断）' : '')); }
    }
    if (bad > 3) warnings.push('共有 ' + bad + ' 行无法解析');
  }
  for (const o of objs) {
    const t = classify(o);
    if (t === 'header' && !header) header = o;
    else if (t === 'turn') turns.push(o);
    else if (t === 'result') result = o;
  }
  if (!header) throw new Error('找不到 header 行：这不像是霓虹蜂巢的回放文件');
  if (header.format && !/^neonhive-replay\/[12]$/.test(header.format)) warnings.push('回放格式是 ' + header.format + '，播放器按 neonhive-replay/1–2 读取，可能有偏差');
  let sorted = true;
  for (let i = 1; i < turns.length; i++) if ((turns[i].turn || 0) < (turns[i - 1].turn || 0)) { sorted = false; break; }
  if (!sorted) turns.sort((a, b) => (a.turn || 0) - (b.turn || 0));
  if (!result) warnings.push('没有 result 行，这局可能没有正常结束');
  return { header, turns, result, warnings };
};

/* ------------------------------------------------------------------ model */
// Neighbour directions in the order of the shared edge (corner d -> d+1) for pointy-top hexes.
const DIRS = [[1, 0], [0, 1], [-1, 1], [-1, 0], [0, -1], [1, -1]];
const CORNERS = [];
for (let i = 0; i < 6; i++) { const a = (60 * i - 30) * Math.PI / 180; CORNERS.push([Math.cos(a), Math.sin(a)]); }
NH.CORNERS = CORNERS;
const ringOf = (q, r) => Math.max(Math.abs(q), Math.abs(r), Math.abs(q + r));

NH.buildModel = function (raw) {
  const h = raw.header, map = h.map || {}, rules = h.rules || {}, res = raw.result || null;
  const warnings = raw.warnings.slice();
  const asList = v => Array.isArray(v) ? v : [];
  let R = map.radius;
  if (R == null) {
    R = 0;
    for (const lst of [map.mountains, map.energy, map.spawns, h.initial]) for (const c of asList(lst)) R = Math.max(R, ringOf(c[0], c[1]));
    for (const t of raw.turns) for (const c of asList(t.changes)) R = Math.max(R, ringOf(c[0], c[1]));
    warnings.push('header 里没有地图半径，按格子推断为 ' + R);
  }
  let names = asList(h.players).length ? h.players : (res && asList(res.players).length ? res.players : null);
  let P = names ? names.length : (rules.players || 0);
  if (!P) for (const t of raw.turns) { if (t.stats) { P = t.stats.length; break; } if (t.orders) { P = t.orders.length; break; } }
  if (!P) P = asList(map.spawns).length || 2;
  if (!names) names = Array.from({ length: P }, (_, i) => '玩家 ' + (i + 1));
  names = names.map((n, i) => (n == null || n === '') ? '玩家 ' + (i + 1) : String(n));

  const W = 2 * R + 1;
  const cq = [], cr = [];
  for (let r = -R; r <= R; r++) for (let q = -R; q <= R; q++) if (ringOf(q, r) <= R) { cq.push(q); cr.push(r); }
  const N = cq.length;
  const grid = new Int32Array(W * W).fill(-1);
  for (let i = 0; i < N; i++) grid[(cr[i] + R) * W + (cq[i] + R)] = i;
  const idx = (q, r) => (q < -R || q > R || r < -R || r > R) ? -1 : grid[(r + R) * W + (q + R)];
  const ring = new Uint8Array(N), px = new Float32Array(N), py = new Float32Array(N), nbr = new Int32Array(N * 6);
  for (let i = 0; i < N; i++) {
    ring[i] = ringOf(cq[i], cr[i]);
    px[i] = SQ3 * (cq[i] + cr[i] / 2); py[i] = 1.5 * cr[i];
    for (let d = 0; d < 6; d++) nbr[i * 6 + d] = idx(cq[i] + DIRS[d][0], cr[i] + DIRS[d][1]);
  }
  const mountain = new Uint8Array(N), energy = new Uint8Array(N), spawnOf = new Int8Array(N).fill(-1);
  for (const c of asList(map.mountains)) { const i = idx(c[0], c[1]); if (i >= 0) mountain[i] = 1; }
  for (const c of asList(map.energy)) { const i = idx(c[0], c[1]); if (i >= 0) energy[i] = 1; }
  asList(map.spawns).forEach((c, k) => { const i = idx(c[0], c[1]); if (i >= 0) spawnOf[i] = k; });

  const T = raw.turns.length;
  const owner = new Int8Array((T + 1) * N).fill(-1), troops = new Int32Array((T + 1) * N);
  if (Array.isArray(h.initial)) {
    for (const c of h.initial) { const i = idx(c[0], c[1]); if (i >= 0) { owner[i] = c[2] == null ? -1 : c[2]; troops[i] = c[3] | 0; } }
  } else {
    warnings.push('header 里没有 initial，按规则推断开局');
    asList(map.spawns).forEach((c, k) => { const i = idx(c[0], c[1]); if (i >= 0) { owner[i] = k; troops[i] = rules.start_troops || 5; } });
    for (let i = 0; i < N; i++) if (energy[i]) troops[i] = (cq[i] === 0 && cr[i] === 0) ? (rules.center_garrison || 40) : (rules.energy_garrison || 20);
  }
  const voidFrom = new Int32Array(N).fill(1 << 30);
  const radiusAt = new Int16Array(T + 1); radiusAt[0] = R;
  const statCells = new Float32Array((T + 1) * P), statTroops = new Float32Array((T + 1) * P);
  const badCum = new Int32Array((T + 1) * P * 3); // timeout, malformed, crashed (cumulative)
  const eliminatedAt = new Array(P).fill(null);
  const collapses = [];
  let knockout = null;
  const bank = new Float32Array((T + 1) * P).fill(-1);
  const turnNo = new Int32Array(T + 1);
  let unknownCells = 0, statMismatch = null;
  const tally = k => {
    const o = k * N;
    for (let i = 0; i < N; i++) {
      const w = owner[o + i];
      if (w >= 0 && w < P && voidFrom[i] > k) { statCells[k * P + w]++; statTroops[k * P + w] += troops[o + i]; }
    }
  };
  tally(0);
  for (let k = 1; k <= T; k++) {
    const t = raw.turns[k - 1];
    turnNo[k] = t.turn != null ? t.turn : k;
    const o = k * N;
    owner.copyWithin(o, o - N, o); troops.copyWithin(o, o - N, o);
    for (const c of asList(t.changes)) {
      const i = idx(c[0], c[1]);
      if (i < 0) { unknownCells++; continue; }
      owner[o + i] = c[2] == null ? -1 : c[2]; troops[o + i] = c[3] | 0;
    }
    radiusAt[k] = radiusAt[k - 1];
    if (t.collapsed_ring != null) {
      const cr0 = t.collapsed_ring;
      for (let i = 0; i < N; i++) if (ring[i] >= cr0 && voidFrom[i] > k) { voidFrom[i] = k; owner[o + i] = -1; troops[o + i] = 0; }
      radiusAt[k] = Math.min(radiusAt[k - 1], cr0 - 1);
      collapses.push({ turn: k, ring: cr0 });
    }
    for (const p of asList(t.eliminated)) if (p >= 0 && p < P && eliminatedAt[p] == null) eliminatedAt[p] = k;
    if (t.knockout != null && knockout == null) knockout = { turn: k, p: t.knockout };
    for (let p = 0; p < P; p++) bank[k * P + p] = Array.isArray(t.bank_ms) && t.bank_ms[p] != null ? t.bank_ms[p] : bank[(k - 1) * P + p];
    tally(k);
    if (Array.isArray(t.stats) && !statMismatch) {
      for (let p = 0; p < Math.min(P, t.stats.length); p++) {
        const s = t.stats[p];
        if (Array.isArray(s) && (s[0] !== statCells[k * P + p] || s[1] !== statTroops[k * P + p])) { statMismatch = { turn: turnNo[k], p, file: s, mine: [statCells[k * P + p], statTroops[k * P + p]] }; break; }
      }
    }
    for (let p = 0; p < P; p++) for (let j = 0; j < 3; j++) badCum[(k * P + p) * 3 + j] = badCum[((k - 1) * P + p) * 3 + j];
    if (Array.isArray(t.status)) t.status.forEach((s, p) => {
      if (p >= P) return;
      const j = s === 'timeout' ? 0 : s === 'malformed' ? 1 : s === 'crashed' ? 2 : -1;
      if (j >= 0) badCum[(k * P + p) * 3 + j]++;
    });
  }
  if (unknownCells) warnings.push(unknownCells + ' 条格子变化不在地图范围内，已忽略');
  if (statMismatch) warnings.push('第 ' + statMismatch.turn + ' 回合玩家 ' + (statMismatch.p + 1) + ' 的统计和还原的局面对不上（文件 ' + statMismatch.file + '，还原 ' + statMismatch.mine + '）');
  if (res && Array.isArray(res.eliminated_at)) res.eliminated_at.forEach((v, p) => {
    if (v != null && p < P && eliminatedAt[p] == null) { let k = 0; for (let j = 1; j <= T; j++) if (turnNo[j] <= v) k = j; eliminatedAt[p] = k; }
  });

  // cumulative timeline helpers & events
  const events = [];
  for (const c of collapses) events.push({ turn: c.turn, kind: 'collapse', ring: c.ring, radius: radiusAt[c.turn] });
  for (let p = 0; p < P; p++) if (eliminatedAt[p] != null) events.push({ turn: eliminatedAt[p], kind: 'elim', p });
  // leader by score; a lead change is logged only if the new leader keeps it for 3 turns (filters early noise)
  const score = (k, p) => statCells[k * P + p] + statTroops[k * P + p];
  const leadAt = new Int8Array(T + 1).fill(-1);
  for (let k = 0; k <= T; k++) {
    let best = -1, bv = -1, tie = false;
    for (let p = 0; p < P; p++) { const v = score(k, p); if (v > bv) { bv = v; best = p; tie = false; } else if (v === bv) tie = true; }
    leadAt[k] = tie ? -1 : best;
  }
  let leader = -1;
  for (let k = 1; k <= T; k++) {
    const b = leadAt[k];
    if (b >= 0 && b !== leader) {
      let stable = true;
      for (let j = k; j <= Math.min(T, k + 2); j++) if (leadAt[j] !== b) { stable = false; break; }
      if (stable) { if (leader >= 0 && k >= 12) events.push({ turn: k, kind: 'lead', p: b }); leader = b; }
    }
    for (let p = 0; p < P; p++) for (let j = 0; j < 3; j++) {
      if (badCum[(k * P + p) * 3 + j] > 0 && badCum[((k - 1) * P + p) * 3 + j] === 0) events.push({ turn: k, kind: ['timeout', 'malformed', 'crashed'][j], p });
    }
  }
  events.sort((a, b) => a.turn - b.turn);

  // biggest fights per turn index (for log & effects scale)
  const maxTurns = rules.max_turns || (res && res.max_turns) || null;
  const m = {
    raw, header: h, result: res, rules, warnings, mode: h.mode || (res && res.mode) || (P === 2 ? 'duel' : 'ffa'), seed: h.seed != null ? h.seed : (res ? res.seed : null),
    names, P, R, N, cq, cr, idx, ring, px, py, nbr, mountain, energy, spawnOf,
    T, owner, troops, voidFrom, radiusAt, collapses, statCells, statTroops, badCum, eliminatedAt, events, turnNo, knockout, bank,
    bankMax: rules.time_bank_ms || null,
    maxTurns, minRadius: rules.min_radius != null ? rules.min_radius : 3
  };
  m.end = computeEnd(m);
  // share series for charts
  return m;
};

function computeEnd(m) {
  const res = m.result, P = m.P, T = m.T;
  const out = { kind: 'unknown', winner: null, turn: T, scores: null, ranks: null, reason: '' };
  if (!res) {
    // infer from last state
    let best = -1, bv = -1, tie = false;
    for (let p = 0; p < P; p++) { const v = m.statCells[T * P + p] + m.statTroops[T * P + p]; if (v > bv) { bv = v; best = p; tie = false; } else if (v === bv) tie = true; }
    out.kind = 'unfinished'; out.winner = tie ? null : best; out.reason = '回放没有结束记录';
    return out;
  }
  out.scores = res.scores || null; out.ranks = res.ranks || null;
  out.winner = res.winner != null ? res.winner : null;
  const alive = Array.isArray(res.alive) ? res.alive : null;
  const reasonField = (typeof res.end === 'string' ? res.end : null) || res.end_reason || res.reason || res.ended_by || null;
  const turns = res.turns != null ? res.turns : T;
  out.turn = turns;
  if (res.draw || out.winner == null) { out.kind = 'draw'; out.reason = '平局'; return out; }
  const others = [...Array(P).keys()].filter(p => p !== out.winner);
  const allOut = alive ? others.every(p => !alive[p]) : others.every(p => m.eliminatedAt[p] != null);
  if (reasonField && /ko|knock/i.test(reasonField)) out.kind = 'ko';
  else if (reasonField && /elim/i.test(reasonField)) out.kind = 'elim';
  else if (reasonField && /turn|time|score/i.test(reasonField)) out.kind = 'score';
  else if (m.knockout) out.kind = 'ko';
  else if (allOut) out.kind = 'elim';
  else if (m.mode === 'duel' && m.maxTurns && turns < m.maxTurns) out.kind = 'ko';
  else out.kind = 'score';
  if (out.kind === 'ko') {
    const s = out.scores; const l = others.slice().sort((a, b) => (s ? s[b] - s[a] : 0))[0];
    const ratio = s && s[l] > 0 ? s[out.winner] / s[l] : null;
    out.reason = '碾压判胜' + (ratio ? ' · 得分 ' + Math.round(s[out.winner]) + ' : ' + Math.round(s[l]) + '（' + ratio.toFixed(ratio >= 10 ? 0 : 1) + ' 倍）' : '');
  } else if (out.kind === 'elim') out.reason = m.mode === 'duel' ? '全歼对手' : '最后的幸存者';
  else out.reason = '回合用尽 · 按得分';
  return out;
}

/* ------------------------------------------------------------------ number formatting */
function fmt(n) {
  n = Math.round(n);
  if (n >= 100000) return (n / 1000).toFixed(0) + 'k';
  if (n >= 10000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  return String(n);
}
function fmtCell(n) {
  if (n >= 10000) return Math.round(n / 1000) + 'k';
  if (n >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  return String(n);
}
NH.fmt = fmt;

/* ------------------------------------------------------------------ renderer */
const FONT_UI = '"PingFang SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC","WenQuanYi Zen Hei",system-ui,sans-serif';
const FONT_NUM = '"JetBrains Mono","SF Mono","Cascadia Mono",Consolas,"DejaVu Sans Mono","WenQuanYi Zen Hei Mono",monospace';
NH.W = 1920; NH.H = 1080;
const RED = [255, 46, 74];

class Renderer {
  /** opts: { makeCanvas(w,h), scale (pixel ratio, default 1), colors: [hex...] } */
  constructor(model, opts) {
    this.m = model; this.o = opts || {};
    this.S = this.o.scale || 1;
    this.makeCanvas = this.o.makeCanvas;
    const cols = (this.o.colors && this.o.colors.length ? this.o.colors : []).concat(NH.DEFAULT_COLORS);
    this.rgb = []; for (let p = 0; p < Math.max(8, model.P); p++) this.rgb.push(hexToRgb(cols[p % cols.length]));
    this.layout = model.P <= 2 ? {
      map: { x: 410, y: 20, w: 1100, h: 850 }, left: { x: 44, y: 40, w: 320 }, right: { x: 1556, y: 40, w: 324 }, chart: { x: 44, y: 896, w: 1836, h: 150 }
    } : {
      map: { x: 410, y: 14, w: 1100, h: 866 }, left: { x: 44, y: 40, w: 320 }, right: { x: 1556, y: 40, w: 324 }, chart: { x: 44, y: 896, w: 1836, h: 150 }
    };
    this._prepSprites();
    this._prepBackground();
    this._prepCharts();
    this.tmpR = new Float32Array(model.N); this.tmpG = new Float32Array(model.N); this.tmpB = new Float32Array(model.N); this.tmpA = new Float32Array(model.N);
    this.tmpT = new Float32Array(model.N);
    this.fx = { supportsFilter: false };
    try {
      const c = this.makeCanvas(4, 4), x = c.getContext('2d');
      x.filter = 'blur(2px)'; this.fx.supportsFilter = x.filter === 'blur(2px)';
    } catch (e) { /* no filter */ }
    if (this.o.noFilter) this.fx.supportsFilter = false;
    const L = this.layout.map;
    this.mapCanvas = this.makeCanvas(Math.ceil(L.w * this.S), Math.ceil(L.h * this.S));
    this.bloomA = this.makeCanvas(Math.ceil(L.w * this.S / 4), Math.ceil(L.h * this.S / 4));
    this.bloomB = this.makeCanvas(Math.ceil(L.w * this.S / 8), Math.ceil(L.h * this.S / 8));
    // fights grouped per turn index for quick access
    this.fightsMax = 1;
    for (const t of model.raw.turns) for (const f of (t.fights || [])) { let s = 0; for (let j = 2; j < f.length; j++) s += (f[j] && f[j][1]) || 0; if (s > this.fightsMax) this.fightsMax = s; }
  }

  _prepSprites() {
    const sz = 128;
    this.glow = this.rgb.map(c => {
      const cv = this.makeCanvas(sz, sz), x = cv.getContext('2d');
      const g = x.createRadialGradient(sz / 2, sz / 2, 0, sz / 2, sz / 2, sz / 2);
      g.addColorStop(0, rgba(mix(c, [255, 255, 255], 0.55), 1));
      g.addColorStop(0.18, rgba(c, 0.85));
      g.addColorStop(0.45, rgba(c, 0.28));
      g.addColorStop(1, rgba(c, 0));
      x.fillStyle = g; x.fillRect(0, 0, sz, sz); return cv;
    });
    const mk = (c, inner) => {
      const cv = this.makeCanvas(sz, sz), x = cv.getContext('2d');
      const g = x.createRadialGradient(sz / 2, sz / 2, 0, sz / 2, sz / 2, sz / 2);
      g.addColorStop(0, rgba(inner, 1)); g.addColorStop(0.3, rgba(c, 0.6)); g.addColorStop(1, rgba(c, 0));
      x.fillStyle = g; x.fillRect(0, 0, sz, sz); return cv;
    };
    this.glowWhite = mk([200, 210, 255], [255, 255, 255]);
    this.glowRed = mk(RED, [255, 200, 200]);
  }

  _prepBackground() {
    const S = this.S, W = NH.W, H = NH.H;
    const cv = this.makeCanvas(W * S, H * S), x = cv.getContext('2d');
    x.setTransform(S, 0, 0, S, 0, 0);
    x.fillStyle = '#03040a'; x.fillRect(0, 0, W, H);
    const L = this.layout.map, cx = L.x + L.w / 2, cy = L.y + L.h / 2;
    let g = x.createRadialGradient(cx, cy, 50, cx, cy, 900);
    g.addColorStop(0, 'rgba(40,50,120,0.32)'); g.addColorStop(0.5, 'rgba(20,18,60,0.16)'); g.addColorStop(1, 'rgba(0,0,0,0)');
    x.fillStyle = g; x.fillRect(0, 0, W, H);
    // faint dot lattice
    x.fillStyle = 'rgba(120,140,255,0.05)';
    for (let yy = 8; yy < H; yy += 22) for (let xx = (yy / 22 & 1) ? 19 : 8; xx < W; xx += 22) x.fillRect(xx, yy, 1.2, 1.2);
    // panel plates
    const plate = (r) => {
      const gg = x.createLinearGradient(r.x, 0, r.x + r.w, 0);
      gg.addColorStop(0, 'rgba(255,255,255,0.025)'); gg.addColorStop(1, 'rgba(255,255,255,0.01)');
      x.fillStyle = gg; x.fillRect(r.x - 14, r.y - 14, r.w + 28, (r.h || 830) + 10);
    };
    plate({ x: this.layout.left.x, y: this.layout.left.y, w: this.layout.left.w, h: 820 });
    plate({ x: this.layout.right.x, y: this.layout.right.y, w: this.layout.right.w, h: 820 });
    const C = this.layout.chart;
    x.fillStyle = 'rgba(255,255,255,0.02)'; x.fillRect(C.x - 14, C.y - 10, C.w + 28, C.h + 20);
    // vignette
    g = x.createRadialGradient(W / 2, H / 2, H * 0.45, W / 2, H / 2, H * 1.05);
    g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,0.65)');
    x.fillStyle = g; x.fillRect(0, 0, W, H);
    this.bg = cv;
  }

  _prepCharts() {
    const m = this.m, S = this.S, C = this.layout.chart, P = m.P, T = m.T;
    const labelW = 108;
    const cw = C.w - labelW, chH = (C.h - 14) / 2;
    this.chartGeom = { x0: C.x + labelW, w: cw, h: chH, y1: C.y, y2: C.y + chH + 14, labelW };
    const mk = (getter) => {
      const cv = this.makeCanvas(Math.ceil(cw * S), Math.ceil(chH * S)), x = cv.getContext('2d');
      x.setTransform(S, 0, 0, S, 0, 0);
      const xs = k => T > 0 ? k / T * cw : 0;
      // stacked areas from top: player 0 at top
      const base = new Float32Array(T + 1);
      const tot = new Float32Array(T + 1);
      for (let k = 0; k <= T; k++) { let s = 0; for (let p = 0; p < P; p++) s += getter(k, p); tot[k] = s; }
      for (let p = 0; p < P; p++) {
        const c = this.rgb[p];
        x.beginPath();
        for (let k = 0; k <= T; k++) { const v = tot[k] > 0 ? base[k] / tot[k] : 0; const X = xs(k), Y = v * chH; k ? x.lineTo(X, Y) : x.moveTo(X, Y); }
        for (let k = T; k >= 0; k--) { const v = tot[k] > 0 ? (base[k] + getter(k, p)) / tot[k] : 0; x.lineTo(xs(k), v * chH); }
        x.closePath();
        const gr = x.createLinearGradient(0, 0, 0, chH);
        gr.addColorStop(0, rgba(c, 0.62)); gr.addColorStop(1, rgba(c, 0.38));
        x.fillStyle = gr; x.fill();
        // top edge line
        x.beginPath();
        for (let k = 0; k <= T; k++) { const v = tot[k] > 0 ? (base[k] + getter(k, p)) / tot[k] : 0; const X = xs(k), Y = v * chH; k ? x.lineTo(X, Y) : x.moveTo(X, Y); }
        x.strokeStyle = rgba(mix(c, [255, 255, 255], 0.4), 0.9); x.lineWidth = 1.2; x.stroke();
        for (let k = 0; k <= T; k++) base[k] += getter(k, p);
      }
      return cv;
    };
    this.chartCells = mk((k, p) => m.statCells[k * P + p]);
    this.chartTroops = mk((k, p) => m.statTroops[k * P + p]);
  }

  /* ---- camera ---- */
  camRadius(tau, mode) {
    const m = this.m;
    if (mode !== 'storm') return m.R + 0.35;
    let r = m.R + 0.35;
    let prev = m.R;
    for (const c of m.collapses) {
      const drop = prev - m.radiusAt[c.turn]; prev = m.radiusAt[c.turn];
      r -= drop * sstep(c.turn - 0.4, c.turn + 1.6, tau);
    }
    return Math.max(r + 0.6, m.minRadius + 1.4);
  }
  camera(tau, view) {
    const L = this.layout.map;
    const Rr = this.camRadius(tau, view.cam);
    let sc = Math.min(L.w / 2 / (SQ3 * (Rr + 0.5)), L.h / 2 / (1.5 * Rr + 1));
    const z = view.zoom || 1;
    sc *= z;
    return { sc, ox: L.x + L.w / 2 + (view.panX || 0), oy: L.y + L.h / 2 + (view.panY || 0) };
  }
  /** screen point -> cell index (or -1) */
  pick(x, y, tau, view) {
    const cam = this.camera(tau, view), m = this.m;
    const ux = (x - cam.ox) / cam.sc, uy = (y - cam.oy) / cam.sc;
    const r = uy / 1.5, q = ux / SQ3 - r / 2;
    let rq = Math.round(q), rr = Math.round(r); const rs = Math.round(-q - r);
    const dq = Math.abs(rq - q), dr = Math.abs(rr - r), ds = Math.abs(rs + q + r);
    if (dq > dr && dq > ds) rq = -rr - rs; else if (dr > ds) rr = -rq - rs;
    return m.idx(rq, rr);
  }
  cellInfo(i, tau) {
    const m = this.m, k = this.stateIndex(tau);
    return { q: m.cq[i], r: m.cr[i], ring: m.ring[i], mountain: !!m.mountain[i], energy: !!m.energy[i], void: m.voidFrom[i] <= k,
      owner: m.owner[k * m.N + i], troops: m.troops[k * m.N + i], turn: m.turnNo[k] };
  }
  stateIndex(tau) { return clamp(Math.floor(tau + 0.5), 0, this.m.T); }

  /* ---- per-cell dye (fade over D turns, starting OFF after the turn begins) ---- */
  computeDye(tau, D) {
    const m = this.m, N = m.N, T = m.T, OFF = 0.18;
    const R = this.tmpR, G = this.tmpG, B = this.tmpB, A = this.tmpA, TR = this.tmpT;
    const jb = clamp(Math.floor(tau - OFF - D + 1), 0, T);
    const jEnd = clamp(Math.ceil(tau - OFF + 1), 0, T);
    const rgb = this.rgb, own = m.owner, trp = m.troops;
    let o = jb * N;
    for (let i = 0; i < N; i++) {
      const w = own[o + i];
      if (w >= 0) { const c = rgb[w]; R[i] = c[0]; G[i] = c[1]; B[i] = c[2]; A[i] = 1; } else { R[i] = G[i] = B[i] = A[i] = 0; }
    }
    for (let j = jb + 1; j <= jEnd; j++) {
      const e0 = clamp((tau - (j - 1) - OFF) / D, 0, 1);
      if (e0 <= 0) continue;
      const e = e0 * e0 * (3 - 2 * e0);
      const a = j * N, b = (j - 1) * N;
      for (let i = 0; i < N; i++) {
        const wn = own[a + i], wo = own[b + i];
        if (wn === wo) continue;
        let r1 = 0, g1 = 0, b1 = 0, a1 = 0, r0 = 0, g0 = 0, b0 = 0, a0 = 0;
        if (wn >= 0) { const c = rgb[wn]; r1 = c[0]; g1 = c[1]; b1 = c[2]; a1 = 1; }
        if (wo >= 0) { const c = rgb[wo]; r0 = c[0]; g0 = c[1]; b0 = c[2]; a0 = 1; }
        R[i] += (r1 - r0) * e; G[i] += (g1 - g0) * e; B[i] += (b1 - b0) * e; A[i] += (a1 - a0) * e;
      }
    }
    // troops: quick interpolation within the turn
    const k = clamp(Math.ceil(tau), 0, T), kp = Math.max(0, k - 1);
    const f = k === 0 ? 1 : easeInOut(clamp((tau - kp - 0.25) / 0.6, 0, 1));
    const a = k * N, b = kp * N;
    for (let i = 0; i < N; i++) TR[i] = trp[b + i] + (trp[a + i] - trp[b + i]) * f;
  }

  /* ---- main frame ---- */
  /**
   * view: { tau, cam:'fixed'|'storm', zoom, panX, panY, fade (turns), numbers:bool|null, orders:bool, bloom:bool,
   *         endTime (s since final turn, or <0), intro (0..1 alpha of the title card), reveal (charts reveal only past), hover (cell idx), recording }
   */
  render(ctx, view) {
    const m = this.m, S = this.S, W = NH.W, H = NH.H;
    const tau = clamp(view.tau, 0, m.T);
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    ctx.drawImage(this.bg, 0, 0);
    ctx.setTransform(S, 0, 0, S, 0, 0);
    this.renderMap(tau, view);
    const L = this.layout.map;
    ctx.drawImage(this.mapCanvas, L.x, L.y, L.w, L.h);
    if (view.bloom !== false) this.applyBloom(ctx, view.bloomStrength != null ? view.bloomStrength : 0.75);
    this.drawScreenFx(ctx, tau, view);
    this.drawHUD(ctx, tau, view);
    if (view.endTime != null && view.endTime >= 0 && tau >= m.T - 1e-6) this.drawVictory(ctx, view.endTime);
    if (view.intro > 0) this.drawIntro(ctx, view.intro, view.introT || 0);
    ctx.restore();
  }

  applyBloom(ctx, strength) {
    const L = this.layout.map, a = this.bloomA, b = this.bloomB;
    const xa = a.getContext('2d'), xb = b.getContext('2d');
    xa.globalCompositeOperation = 'copy'; xa.filter = 'none';
    xa.drawImage(this.mapCanvas, 0, 0, a.width, a.height);
    xb.globalCompositeOperation = 'copy';
    if (this.fx.supportsFilter) { xb.filter = 'blur(' + (2.2 * this.S) + 'px)'; }
    xb.drawImage(a, 0, 0, b.width, b.height);
    xb.filter = 'none';
    if (this.fx.supportsFilter) { xa.filter = 'blur(' + (2.5 * this.S) + 'px)'; xa.drawImage(this.mapCanvas, 0, 0, a.width, a.height); xa.filter = 'none'; }
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    ctx.imageSmoothingEnabled = true;
    ctx.globalAlpha = 0.55 * strength; ctx.drawImage(a, L.x, L.y, L.w, L.h);
    ctx.globalAlpha = 0.65 * strength; ctx.drawImage(b, L.x - 4, L.y - 4, L.w + 8, L.h + 8);
    ctx.restore();
  }

  renderMap(tau, view) {
    const m = this.m, S = this.S, L = this.layout.map, N = m.N;
    const cv = this.mapCanvas, x = cv.getContext('2d');
    x.setTransform(1, 0, 0, 1, 0, 0);
    x.globalCompositeOperation = 'source-over'; x.globalAlpha = 1;
    x.clearRect(0, 0, cv.width, cv.height);
    x.setTransform(S, 0, 0, S, -L.x * S, -L.y * S);
    const cam = this.camera(tau, view), sc = cam.sc, ox = cam.ox, oy = cam.oy;
    const k = this.stateIndex(tau), kc = clamp(Math.ceil(tau), 0, m.T);
    const C = CORNERS;
    const px = m.px, py = m.py;
    const hex = (i, s) => {
      const X = ox + px[i] * sc, Y = oy + py[i] * sc;
      x.moveTo(X + C[0][0] * s, Y + C[0][1] * s);
      for (let j = 1; j < 6; j++) x.lineTo(X + C[j][0] * s, Y + C[j][1] * s);
      x.closePath();
    };
    // visibility culling bounds
    const minX = L.x - sc * 2, maxX = L.x + L.w + sc * 2, minY = L.y - sc * 2, maxY = L.y + L.h + sc * 2;
    const vis = this._vis || (this._vis = new Uint8Array(N));
    for (let i = 0; i < N; i++) { const X = ox + px[i] * sc, Y = oy + py[i] * sc; vis[i] = (X > minX && X < maxX && Y > minY && Y < maxY) ? 1 : 0; }
    const isVoid = i => m.voidFrom[i] <= tau - 0.9; // fully gone (crumble finished)
    const collapsing = i => m.voidFrom[i] < (1 << 30) && tau > m.voidFrom[i] - 1 && tau <= m.voidFrom[i] + 0.9;

    // ghost grid of the original map (where void now is)
    x.beginPath();
    for (let i = 0; i < N; i++) if (vis[i] && isVoid(i)) hex(i, sc * 0.92);
    x.strokeStyle = 'rgba(255,60,90,0.05)'; x.lineWidth = 1; x.stroke();

    // empty cell bodies
    x.beginPath();
    for (let i = 0; i < N; i++) if (vis[i] && !m.mountain[i] && !isVoid(i) && !collapsing(i)) hex(i, sc * 0.93);
    x.fillStyle = 'rgba(22,26,52,0.55)'; x.fill();
    x.strokeStyle = 'rgba(110,130,255,0.10)'; x.lineWidth = Math.max(0.6, sc * 0.06); x.stroke();

    // mountains
    x.beginPath();
    for (let i = 0; i < N; i++) if (vis[i] && m.mountain[i] && !isVoid(i)) hex(i, sc * 0.97);
    x.fillStyle = '#1e2238'; x.fill();
    x.strokeStyle = 'rgba(170,180,240,0.24)'; x.lineWidth = Math.max(0.7, sc * 0.07); x.stroke();
    x.beginPath();
    for (let i = 0; i < N; i++) if (vis[i] && m.mountain[i] && !isVoid(i)) {
      const X = ox + px[i] * sc, Y = oy + py[i] * sc, s = sc * 0.45;
      x.moveTo(X - s * 0.9, Y + s * 0.45); x.lineTo(X - s * 0.15, Y - s * 0.55); x.lineTo(X + s * 0.25, Y - s * 0.05); x.lineTo(X + s * 0.45, Y - s * 0.3); x.lineTo(X + s * 0.95, Y + s * 0.45);
    }
    x.strokeStyle = 'rgba(190,200,255,0.22)'; x.lineWidth = Math.max(0.6, sc * 0.06); x.stroke();

    // dye
    const D = view.fade != null ? view.fade : 2;
    this.computeDye(tau, D);
    const R = this.tmpR, G = this.tmpG, B = this.tmpB, A = this.tmpA, TR = this.tmpT;
    for (let i = 0; i < N; i++) {
      if (!vis[i] || m.mountain[i] || isVoid(i)) continue;
      const a = A[i];
      if (a < 0.02) continue;
      const tn = Math.min(1, Math.log10(1 + Math.max(0, TR[i])) / 3.2);
      const r = R[i] / a | 0, g = G[i] / a | 0, b = B[i] / a | 0;
      x.beginPath(); hex(i, sc * 0.93);
      x.fillStyle = 'rgba(' + r + ',' + g + ',' + b + ',' + (a * (0.26 + 0.34 * tn)).toFixed(3) + ')';
      x.fill();
    }

    // borders & front lines (state k)
    const own = m.owner, o = k * N, P = m.P;
    const lw = Math.max(1, sc * 0.11);
    const edgePaths = [];
    for (let p = 0; p < P; p++) edgePaths.push([]);
    const front = [], wall = [];
    for (let i = 0; i < N; i++) {
      if (!vis[i]) continue;
      const vi = m.voidFrom[i] <= k, mi = m.mountain[i];
      const wi = (vi || mi) ? -1 : own[o + i];
      for (let d = 0; d < 6; d++) {
        const j = m.nbr[i * 6 + d];
        const vj = j < 0 || m.voidFrom[j] <= k;
        if (!vi && vj) { wall.push(i, d); }
        if (d > 2 || j < 0) { if (j < 0 && wi >= 0) edgePaths[wi].push(i, d); continue; }
        const wj = (vj || m.mountain[j]) ? -1 : own[o + j];
        if (wi === wj) continue;
        if (wi >= 0 && wj >= 0) front.push(i, d);
        else if (wi >= 0) edgePaths[wi].push(i, d);
        else if (wj >= 0) edgePaths[wj].push(j, (d + 3) % 6);
      }
    }
    const strokeEdges = (arr, s) => {
      x.beginPath();
      for (let n = 0; n < arr.length; n += 2) {
        const i = arr[n], d = arr[n + 1], X = ox + px[i] * sc, Y = oy + py[i] * sc;
        x.moveTo(X + C[d][0] * s, Y + C[d][1] * s); x.lineTo(X + C[(d + 1) % 6][0] * s, Y + C[(d + 1) % 6][1] * s);
      }
    };
    x.lineCap = 'round';
    // storm wall
    const nextC = this.nextCollapse(tau);
    const danger = nextC ? clamp(1 - (nextC.turn - tau) / 3, 0, 1) : 0;
    const pulse = 0.5 + 0.5 * Math.sin(tau * Math.PI * 2 * 1.2);
    strokeEdges(wall, sc);
    x.strokeStyle = rgba(RED, 0.35 + 0.45 * danger * (0.6 + 0.4 * pulse)); x.lineWidth = lw * (1.3 + 1.2 * danger); x.stroke();
    // danger ring overlay
    if (nextC && danger > 0) {
      x.beginPath();
      for (let i = 0; i < N; i++) if (vis[i] && m.ring[i] >= nextC.ring && m.voidFrom[i] > k && !m.mountain[i]) hex(i, sc * 0.93);
      x.fillStyle = rgba(RED, 0.10 + 0.20 * danger * (0.55 + 0.45 * pulse)); x.fill();
    }
    x.globalCompositeOperation = 'lighter';
    for (let p = 0; p < P; p++) {
      if (!edgePaths[p].length) continue;
      strokeEdges(edgePaths[p], sc * 0.97);
      x.strokeStyle = rgba(this.rgb[p], 0.85); x.lineWidth = lw; x.stroke();
    }
    if (front.length) {
      strokeEdges(front, sc);
      x.strokeStyle = 'rgba(255,255,255,0.20)'; x.lineWidth = lw * 3.2; x.stroke();
      x.strokeStyle = 'rgba(255,250,240,0.85)'; x.lineWidth = lw * 1.1; x.stroke();
    }

    // troop glow (size by troops); in 2-player mode also numbers
    for (let i = 0; i < N; i++) {
      if (!vis[i] || m.mountain[i] || isVoid(i)) continue;
      const a = A[i], t = TR[i];
      if (t <= 0.5) continue;
      const lt = Math.log10(1 + t);
      let spr, al;
      if (a < 0.3) { spr = this.glowWhite; al = 0.25 * Math.min(1, lt / 1.8) * (1 - a); }
      else {
        const w = own[o + i] >= 0 ? own[o + i] : own[(kc) * N + i];
        if (w < 0) continue;
        spr = this.glow[w]; al = a * clamp((lt - 0.55) / 2.5, 0.05, 1);
      }
      const rad = sc * (0.55 + 0.75 * Math.min(2.4, Math.max(0, lt - 0.6) / 1.3));
      x.globalAlpha = Math.min(1, al);
      const X = ox + px[i] * sc, Y = oy + py[i] * sc;
      x.drawImage(spr, X - rad, Y - rad, rad * 2, rad * 2);
    }
    x.globalAlpha = 1;

    // energy cells
    const tnow = tau;
    for (let i = 0; i < N; i++) {
      if (!vis[i] || !m.energy[i] || isVoid(i)) continue;
      const w = own[o + i];
      const X = ox + px[i] * sc, Y = oy + py[i] * sc, s = sc * 0.36;
      const c = w >= 0 ? mix(this.rgb[w], [255, 255, 255], 0.35) : [255, 230, 160];
      x.beginPath(); x.moveTo(X, Y - s); x.lineTo(X + s * 0.75, Y); x.lineTo(X, Y + s); x.lineTo(X - s * 0.75, Y); x.closePath();
      x.strokeStyle = rgba(c, 0.75 + 0.25 * Math.sin(tnow * 3 + i)); x.lineWidth = Math.max(1, sc * 0.09); x.stroke();
      x.fillStyle = rgba(c, w >= 0 ? 0.35 : 0.12); x.fill();
    }

    // orders (comets) for the turn being played
    if (view.orders !== false && tau > 0) this.drawOrders(x, tau, cam);
    // fights / clashes
    // after the last turn, let one-shot effects finish playing out during the victory screen
    const ftau = (view.endTime != null && view.endTime > 0 && tau >= m.T - 1e-6) ? tau + view.endTime * 1.5 : tau;
    this.drawFights(x, ftau, cam);
    // collapse crumble
    this.drawCollapse(x, ftau, cam, hex);
    // eliminations shockwave
    this.drawElimWaves(x, ftau, cam);
    x.globalCompositeOperation = 'source-over'; x.globalAlpha = 1;

    // numbers
    const showNum = view.numbers != null ? view.numbers : (m.P <= 2);
    if (showNum && sc >= 11) {
      x.textAlign = 'center'; x.textBaseline = 'middle';
      const fs = Math.max(8, Math.min(sc * 0.62, 22));
      x.font = '600 ' + fs.toFixed(1) + 'px ' + FONT_NUM;
      const thr = m.P <= 2 ? 10 : 40;
      for (let i = 0; i < N; i++) {
        if (!vis[i] || m.mountain[i] || isVoid(i)) continue;
        const t = Math.round(TR[i]);
        if (t < thr) continue;
        const X = ox + px[i] * sc, Y = oy + py[i] * sc;
        const s = fmtCell(t);
        const small = s.length >= 4 ? 0.8 : 1;
        if (small !== 1) x.font = '600 ' + (fs * small).toFixed(1) + 'px ' + FONT_NUM;
        x.fillStyle = 'rgba(0,0,0,0.55)'; x.fillText(s, X + 0.8, Y + 1);
        x.fillStyle = A[i] > 0.3 ? 'rgba(255,255,255,0.92)' : 'rgba(255,236,190,0.75)';
        x.fillText(s, X, Y);
        if (small !== 1) x.font = '600 ' + fs.toFixed(1) + 'px ' + FONT_NUM;
      }
    }
    // hover outline
    if (view.hover != null && view.hover >= 0) {
      x.beginPath(); hex(view.hover, sc * 1.0);
      x.strokeStyle = 'rgba(255,255,255,0.9)'; x.lineWidth = 2; x.stroke();
    }
  }

  nextCollapse(tau) {
    for (const c of this.m.collapses) if (c.turn > tau - 0.05) return c;
    return null;
  }

  drawOrders(x, tau, cam) {
    const m = this.m, k = Math.ceil(tau - 1e-9);
    if (k < 1 || k > m.T) return;
    const t = m.raw.turns[k - 1]; if (!t || !Array.isArray(t.orders)) return;
    const f = tau - (k - 1);
    const e = easeInOut(clamp(f / 0.72, 0, 1));
    const fadeA = 1 - sstep(0.62, 0.95, f);
    if (fadeA <= 0) return;
    const sc = cam.sc, ox = cam.ox, oy = cam.oy;
    x.globalCompositeOperation = 'lighter'; x.lineCap = 'round';
    const tail = 0.42;
    for (let p = 0; p < t.orders.length && p < m.P; p++) {
      const os = t.orders[p]; if (!Array.isArray(os) || !os.length) continue;
      const buckets = [[], [], [], [], [], []];
      for (const od of os) {
        const n = od[4] || 0; if (n <= 0) continue;
        const b = Math.min(5, Math.floor(Math.log2(1 + n) / 1.6));
        buckets[b].push(od);
      }
      const c = this.rgb[p], ch = mix(c, [255, 255, 255], 0.5);
      for (let b = 0; b < 6; b++) {
        const arr = buckets[b]; if (!arr.length) continue;
        x.beginPath();
        for (const od of arr) {
          const fx = ox + SQ3 * (od[0] + od[1] / 2) * sc, fy = oy + 1.5 * od[1] * sc;
          const tx = ox + SQ3 * (od[2] + od[3] / 2) * sc, ty = oy + 1.5 * od[3] * sc;
          const h = e, tl = Math.max(0, e - tail);
          x.moveTo(fx + (tx - fx) * tl, fy + (ty - fy) * tl); x.lineTo(fx + (tx - fx) * h, fy + (ty - fy) * h);
        }
        const w = sc * (0.07 + 0.075 * b * 1.25);
        x.strokeStyle = rgba(c, 0.55 * fadeA); x.lineWidth = w * 2.2; x.stroke();
        x.strokeStyle = rgba(ch, 0.85 * fadeA); x.lineWidth = w; x.stroke();
      }
    }
  }

  drawFights(x, tau, cam) {
    const m = this.m, sc = cam.sc, ox = cam.ox, oy = cam.oy;
    x.globalCompositeOperation = 'lighter';
    const k0 = Math.max(1, Math.floor(tau - 1.5)), k1 = Math.min(m.T, Math.ceil(tau));
    for (let k = k0; k <= k1; k++) {
      const t = m.raw.turns[k - 1]; if (!t) continue;
      const u = (tau - (k - 1) - 0.5) / 1.1;
      if (u > 0 && u < 1 && Array.isArray(t.fights)) {
        for (const f of t.fights) {
          if (!Array.isArray(f) || f.length < 3) continue;
          let tot = 0, players = 0;
          for (let j = 2; j < f.length; j++) { const sd = f[j]; if (sd) { tot += sd[1] || 0; if (sd[0] >= 0) players++; } }
          if (tot < 2) continue;
          const win = f[2] && f[2][0];
          const c = win >= 0 ? this.rgb[win] : [255, 255, 255];
          const X = ox + SQ3 * (f[0] + f[1] / 2) * sc, Y = oy + 1.5 * f[1] * sc;
          const mag = Math.log10(1 + tot);
          const rad = sc * (0.35 + (0.55 + 0.55 * mag) * easeOut(u));
          const al = Math.pow(1 - u, 1.6) * Math.min(1, 0.25 + mag / 2.2);
          x.beginPath(); x.arc(X, Y, rad, 0, TAU);
          x.strokeStyle = rgba(mix(c, [255, 255, 255], 0.3), al); x.lineWidth = Math.max(1, sc * (0.08 + 0.06 * mag) * (1 - u)); x.stroke();
          if (u < 0.45) {
            const fl = 1 - u / 0.45, r2 = sc * (0.4 + 0.45 * mag) * (0.6 + 0.4 * fl);
            x.globalAlpha = fl * Math.min(1, 0.3 + mag / 2.5) * (players >= 2 ? 1 : 0.6);
            x.drawImage(this.glowWhite, X - r2, Y - r2, r2 * 2, r2 * 2);
            x.globalAlpha = 1;
          }
          if (mag >= 2.2 && u < 0.7) {
            const sp = 8, L0 = rad * 0.9, L1 = rad * (1.25 + 0.2 * mag);
            x.beginPath();
            for (let s = 0; s < sp; s++) { const a = s / sp * TAU + (f[0] * 7 + f[1] * 13) * 0.1; x.moveTo(X + Math.cos(a) * L0, Y + Math.sin(a) * L0); x.lineTo(X + Math.cos(a) * L1, Y + Math.sin(a) * L1); }
            x.strokeStyle = rgba(mix(c, [255, 255, 255], 0.6), (1 - u / 0.7) * 0.8); x.lineWidth = Math.max(1, sc * 0.06); x.stroke();
          }
        }
      }
      const uc = (tau - (k - 1) - 0.3) / 0.7;
      if (uc > 0 && uc < 1 && Array.isArray(t.clashes)) {
        for (const c of t.clashes) {
          const X = ox + SQ3 * ((c[0] + c[2]) / 2 + (c[1] + c[3]) / 4) * sc, Y = oy + 0.75 * (c[1] + c[3]) * sc;
          const mag = Math.log10(1 + (c.length >= 6 ? Math.max(c[4] || 0, c[5] || 0) : (c[4] || 1)));
          const r2 = sc * (0.35 + 0.35 * mag) * (1 - uc * 0.5);
          x.globalAlpha = (1 - uc) * 0.9;
          x.drawImage(this.glowWhite, X - r2, Y - r2, r2 * 2, r2 * 2);
          x.globalAlpha = 1;
        }
      }
    }
  }

  drawCollapse(x, tau, cam, hex) {
    const m = this.m, sc = cam.sc;
    for (const c of m.collapses) {
      const k = c.turn;
      if (tau <= k - 1 || tau > k + 0.9) continue;
      const heat = sstep(k - 1, k - 0.15, tau);
      const crumble = clamp((tau - (k - 0.2)) / 1.1, 0, 1);
      x.globalCompositeOperation = 'lighter';
      x.beginPath();
      const s = sc * 0.93 * (1 - easeInOut(crumble) * 0.85);
      for (let i = 0; i < m.N; i++) if (m.voidFrom[i] === k && !m.mountain[i]) hex(i, s);
      const col = mix(RED, [255, 200, 120], 0.25 * (1 - crumble));
      x.fillStyle = rgba(col, (0.10 + 0.45 * heat) * (1 - crumble));
      x.fill();
      x.strokeStyle = rgba([255, 120, 130], (0.3 + 0.6 * heat) * (1 - crumble)); x.lineWidth = Math.max(1, sc * 0.1); x.stroke();
      // mountains on the ring darken out
      x.globalCompositeOperation = 'source-over';
      if (crumble > 0) {
        x.beginPath();
        for (let i = 0; i < m.N; i++) if (m.voidFrom[i] === k && m.mountain[i]) hex(i, sc * 0.97 * (1 - easeInOut(crumble) * 0.85));
        x.fillStyle = rgba([40, 10, 16], 1 - crumble); x.fill();
      }
      // embers
      if (crumble > 0 && crumble < 1) {
        x.globalCompositeOperation = 'lighter';
        x.globalAlpha = (1 - crumble) * 0.8;
        let n = 0;
        for (let i = 0; i < m.N; i++) if (m.voidFrom[i] === k && (i * 7919) % 3 === 0) {
          const X = cam.ox + m.px[i] * sc, Y = cam.oy + m.py[i] * sc;
          const ang = (i * 2.399) % TAU, d = sc * 1.4 * easeOut(crumble);
          const r2 = sc * 0.35;
          x.drawImage(this.glowRed, X + Math.cos(ang) * d - r2, Y + Math.sin(ang) * d - r2, r2 * 2, r2 * 2);
          if (++n > 500) break;
        }
        x.globalAlpha = 1;
      }
    }
  }

  drawElimWaves(x, tau, cam) {
    const m = this.m, sc = cam.sc;
    for (let p = 0; p < m.P; p++) {
      const k = m.eliminatedAt[p]; if (k == null) continue;
      const u = (tau - (k - 0.6)) / 1.8;
      if (u <= 0 || u >= 1) continue;
      // centroid of p's cells before elimination
      let sx = 0, sy = 0, n = 0;
      for (let kk = Math.max(0, k - 1); kk >= 0 && n === 0; kk--) {
        const o = kk * m.N;
        for (let i = 0; i < m.N; i++) if (m.owner[o + i] === p) { sx += m.px[i]; sy += m.py[i]; n++; }
        if (kk < k - 6) break;
      }
      if (!n) continue;
      const X = cam.ox + sx / n * sc, Y = cam.oy + sy / n * sc;
      x.globalCompositeOperation = 'lighter';
      for (let w = 0; w < 3; w++) {
        const uu = u - w * 0.12; if (uu <= 0) continue;
        x.beginPath(); x.arc(X, Y, sc * (1 + 14 * easeOut(uu)), 0, TAU);
        x.strokeStyle = rgba(mix(this.rgb[p], [255, 255, 255], 0.3), (1 - uu) * 0.8); x.lineWidth = Math.max(1.5, sc * 0.35 * (1 - uu)); x.stroke();
      }
    }
  }

  drawScreenFx(ctx, tau, view) {
    const m = this.m, W = NH.W, H = NH.H;
    // red vignette: collapse warning + flash
    let warn = 0, flash = 0;
    const nc = this.nextCollapse(tau);
    if (nc) warn = clamp(1 - (nc.turn - tau) / 2.5, 0, 1) * (0.55 + 0.45 * Math.sin(tau * Math.PI * 2.4));
    for (const c of m.collapses) { const d = tau - (c.turn - 0.15); if (d > -0.1 && d < 2) flash = Math.max(flash, d < 0 ? (d + 0.1) / 0.1 : Math.exp(-d * 2.2)); }
    const a = Math.max(0.2 * warn, 0.62 * flash);
    if (a > 0.005) {
      ctx.save();
      const g = ctx.createRadialGradient(W / 2, H * 0.44, H * 0.28, W / 2, H * 0.44, H * 0.95);
      g.addColorStop(0, rgba(RED, 0)); g.addColorStop(0.6, rgba(RED, a * 0.35)); g.addColorStop(1, rgba([200, 0, 30], a));
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      if (flash > 0.05) { ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = rgba([120, 0, 20], flash * 0.18); ctx.fillRect(0, 0, W, H); }
      ctx.restore();
    }
    // elimination banners
    ctx.save();
    for (let p = 0; p < m.P; p++) {
      const k = m.eliminatedAt[p]; if (k == null) continue;
      const u = tau - (k - 0.3);
      if (u <= 0 || u >= 2.8) continue;
      if (m.end && m.end.kind !== 'score' && k === m.T) continue; // the victory card covers the final knockout
      const al = sstep(0, 0.25, u) * (1 - sstep(2.2, 2.8, u));
      const L = this.layout.map, cx = L.x + L.w / 2, y = L.y + 70 + 0 * p;
      const c = this.rgb[p];
      ctx.globalAlpha = al;
      ctx.fillStyle = 'rgba(5,6,14,0.72)';
      const bw = 560, bh = 64;
      ctx.fillRect(cx - bw / 2, y - bh / 2, bw, bh);
      ctx.fillStyle = rgba(c, 0.9); ctx.fillRect(cx - bw / 2, y - bh / 2, 6, bh); ctx.fillRect(cx + bw / 2 - 6, y - bh / 2, 6, bh);
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.font = '700 30px ' + FONT_UI;
      ctx.shadowColor = rgba(c, 0.9); ctx.shadowBlur = 18;
      ctx.fillStyle = rgba(mix(c, [255, 255, 255], 0.35), 1);
      ctx.fillText(this.short(m.names[p], 14) + '  出局', cx, y - 2);
      ctx.shadowBlur = 0;
      ctx.font = '500 15px ' + FONT_UI; ctx.fillStyle = 'rgba(220,225,255,0.65)';
      ctx.fillText('第 ' + m.turnNo[k] + ' 回合', cx, y + 22);
    }
    ctx.restore();
  }

  short(s, n) { s = String(s); let w = 0, out = ''; for (const ch of s) { w += ch.charCodeAt(0) > 255 ? 2 : 1; if (w > n) return out + '…'; out += ch; } return out; }

  glowText(ctx, text, X, Y, font, color, blur, align) {
    ctx.font = font; ctx.textAlign = align || 'left';
    ctx.shadowColor = color; ctx.shadowBlur = blur; ctx.fillStyle = color; ctx.fillText(text, X, Y);
    ctx.shadowBlur = 0;
  }

  drawHUD(ctx, tau, view) {
    const m = this.m, P = m.P, T = m.T, Ll = this.layout.left, Lr = this.layout.right;
    const k = this.stateIndex(tau);
    ctx.save();
    ctx.textBaseline = 'alphabetic';
    // ---- left: title, turn, storm, log
    let y = Ll.y + 34;
    ctx.font = '800 38px ' + FONT_UI;
    this.glowText(ctx, 'NEON HIVE', Ll.x, y, '800 38px ' + FONT_NUM, 'rgba(140,230,255,1)', 22);
    y += 34;
    ctx.fillStyle = 'rgba(200,210,255,0.78)'; ctx.font = '600 22px ' + FONT_UI; ctx.textAlign = 'left';
    ctx.fillText('霓虹蜂巢', Ll.x + 2, y);
    ctx.fillStyle = 'rgba(160,170,220,0.55)'; ctx.font = '500 16px ' + FONT_UI;
    ctx.fillText((m.mode === 'duel' ? '1 对 1 对决' : m.mode === 'ffa' ? P + ' 人混战' : String(m.mode)) + (m.seed != null ? '  ·  地图 #' + m.seed : ''), Ll.x + 112, y);
    y += 62;
    ctx.fillStyle = 'rgba(160,170,220,0.6)'; ctx.font = '600 15px ' + FONT_UI; ctx.fillText('回合 TURN', Ll.x, y);
    y += 78;
    const tn = m.turnNo[Math.floor(clamp(tau, 0, T))] || 0;
    const tdisp = Math.min(m.turnNo[T] || T, Math.floor(tau + 1e-6) === 0 ? 0 : m.turnNo[clamp(Math.floor(tau + 1e-6), 0, T)]);
    this.glowText(ctx, String(tdisp).padStart(3, '0'), Ll.x - 4, y, '700 84px ' + FONT_NUM, 'rgba(235,240,255,1)', 14);
    ctx.fillStyle = 'rgba(160,170,220,0.6)'; ctx.font = '500 24px ' + FONT_NUM; ctx.textAlign = 'left';
    ctx.fillText('/ ' + (m.maxTurns || (m.turnNo[T] || T)), Ll.x + 160, y);
    // progress bar
    y += 18;
    const pw = Ll.w;
    ctx.fillStyle = 'rgba(255,255,255,0.08)'; ctx.fillRect(Ll.x, y, pw, 4);
    const maxT = m.maxTurns || T || 1;
    ctx.fillStyle = 'rgba(180,220,255,0.85)'; ctx.fillRect(Ll.x, y, pw * clamp(tdisp / maxT, 0, 1), 4);
    for (const c of m.collapses) { ctx.fillStyle = rgba(RED, 0.9); ctx.fillRect(Ll.x + pw * clamp(m.turnNo[c.turn] / maxT, 0, 1) - 1, y - 3, 2, 10); }
    // storm box
    y += 52;
    const nc = this.nextCollapse(tau);
    ctx.fillStyle = 'rgba(160,170,220,0.6)'; ctx.font = '600 15px ' + FONT_UI; ctx.fillText('塌陷 STORM', Ll.x, y);
    y += 50;
    const kf = clamp(Math.floor(tau + 1e-6), 0, T);
    const curR = m.radiusAt[kf];
    if (nc) {
      const left = Math.max(0, nc.turn - kf);
      const hot = left <= 3;
      const pulse = hot ? 0.75 + 0.25 * Math.sin(tau * Math.PI * 2.4) : 1;
      this.glowText(ctx, String(left), Ll.x - 2, y, '700 52px ' + FONT_NUM, hot ? rgba(RED, pulse) : 'rgba(255,190,200,0.9)', hot ? 24 : 6);
      ctx.font = '500 18px ' + FONT_UI; ctx.fillStyle = hot ? 'rgba(255,170,180,0.95)' : 'rgba(200,205,235,0.75)'; ctx.textAlign = 'left';
      ctx.fillText(left === 0 ? '回合后塌陷：本回合结束！' : '回合后最外圈塌陷', Ll.x + (left >= 10 ? 70 : 42), y - 8);
      ctx.font = '500 15px ' + FONT_UI; ctx.fillStyle = 'rgba(170,175,210,0.6)';
      ctx.fillText('安全半径 ' + curR + ' → ' + (nc.ring - 1), Ll.x + (left >= 10 ? 70 : 42), y + 14);
    } else {
      ctx.font = '600 22px ' + FONT_UI; ctx.fillStyle = 'rgba(200,205,235,0.7)';
      ctx.fillText(curR <= m.minRadius ? '已缩到最小半径 ' + curR : '安全半径 ' + curR, Ll.x, y - 10);
    }
    // ring meter
    y += 30;
    const rw = Ll.w;
    for (let r = m.R; r >= 1; r--) {
      const X = Ll.x + (m.R - r) / m.R * rw;
      const alive = r <= curR;
      ctx.fillStyle = alive ? (nc && r === nc.ring && nc.turn - tau <= 3 ? rgba(RED, 0.9) : 'rgba(140,160,255,0.45)') : 'rgba(255,60,90,0.12)';
      ctx.fillRect(X, y, rw / m.R - 2, 8);
    }
    // event log
    y += 54;
    ctx.fillStyle = 'rgba(160,170,220,0.6)'; ctx.font = '600 15px ' + FONT_UI; ctx.fillText('战报 LOG', Ll.x, y);
    y += 12;
    const ev = m.events.filter(e => e.turn <= tau + 0.05);
    const shown = ev.slice(-9).reverse();
    shown.forEach((e, i) => {
      const yy = y + 30 + i * 32;
      if (yy > 870) return;
      const age = tau >= m.T - 1e-6 ? 9 : tau - e.turn;
      const al = (i === 0 ? 1 : 0.85 - i * 0.07) * (age < 0.4 ? sstep(-0.05, 0.4, age) : 1);
      ctx.globalAlpha = Math.max(0.15, al);
      ctx.font = '500 14px ' + FONT_NUM; ctx.fillStyle = 'rgba(150,160,210,0.8)'; ctx.textAlign = 'left';
      ctx.fillText('T' + String(m.turnNo[e.turn]).padStart(3, '0'), Ll.x, yy);
      let col = 'rgba(230,232,255,0.92)', text = '';
      if (e.kind === 'collapse') { col = rgba([255, 120, 135], 1); text = '第 ' + e.ring + ' 圈塌陷 · 半径 ' + e.radius; }
      else if (e.kind === 'elim') { col = rgba(mix(this.rgb[e.p], [255, 255, 255], 0.25), 1); text = this.short(m.names[e.p], 12) + ' 出局'; }
      else if (e.kind === 'lead') { col = rgba(mix(this.rgb[e.p], [255, 255, 255], 0.25), 1); text = this.short(m.names[e.p], 12) + ' 夺得领先'; }
      else { col = 'rgba(255,200,120,0.95)'; text = this.short(m.names[e.p], 12) + (e.kind === 'timeout' ? ' 首次超时' : e.kind === 'malformed' ? ' 输出格式错误' : ' 程序崩溃'); }
      if (e.p != null) { ctx.fillStyle = rgba(this.rgb[e.p], 1); ctx.fillRect(Ll.x + 52, yy - 11, 4, 14); }
      else { ctx.fillStyle = rgba(RED, 1); ctx.fillRect(Ll.x + 52, yy - 11, 4, 14); }
      ctx.font = '500 17px ' + FONT_UI; ctx.fillStyle = col; ctx.fillText(text, Ll.x + 64, yy);
    });
    ctx.globalAlpha = 1;

    // ---- right: player cards
    const fl = clamp(tau, 0, T), k0 = Math.floor(fl), k1 = Math.min(T, k0 + 1), fr = easeInOut(clamp((fl - k0 - 0.25) / 0.6, 0, 1));
    const stat = (arr, p) => arr[k0 * P + p] + (arr[k1 * P + p] - arr[k0 * P + p]) * fr;
    let totC = 0, totT = 0;
    for (let p = 0; p < P; p++) { totC += stat(m.statCells, p); totT += stat(m.statTroops, p); }
    const scores = [];
    for (let p = 0; p < P; p++) scores.push(stat(m.statCells, p) + stat(m.statTroops, p));
    const order = [...Array(P).keys()].sort((a, b) => scores[b] - scores[a]);
    const rank = new Array(P); order.forEach((p, i) => rank[p] = i + 1);
    const cardH = P <= 2 ? 196 : 186, gap = P <= 2 ? 26 : 10;
    ctx.textAlign = 'left';
    ctx.fillStyle = 'rgba(160,170,220,0.6)'; ctx.font = '600 15px ' + FONT_UI;
    ctx.fillText('玩家 PLAYERS', Lr.x, Lr.y + 4);
    const showEnd = view.endTime != null && view.endTime >= 0 && tau >= T - 1e-6;
    for (let p = 0; p < P; p++) {
      const cy = Lr.y + 24 + p * (cardH + gap), cx = Lr.x, cw = Lr.w;
      const c = this.rgb[p];
      const out = m.eliminatedAt[p] != null && m.eliminatedAt[p] <= tau + 0.05;
      ctx.globalAlpha = out ? 0.42 : 1;
      // card body
      const g = ctx.createLinearGradient(cx, cy, cx + cw, cy);
      g.addColorStop(0, rgba(c, 0.16)); g.addColorStop(1, rgba(c, 0.02));
      ctx.fillStyle = g; ctx.fillRect(cx, cy, cw, cardH);
      ctx.fillStyle = rgba(c, 1);
      ctx.shadowColor = rgba(c, 1); ctx.shadowBlur = out ? 0 : 16;
      ctx.fillRect(cx, cy, 5, cardH);
      ctx.shadowBlur = 0;
      // rank badge
      ctx.font = '700 26px ' + FONT_NUM; ctx.textAlign = 'right';
      ctx.fillStyle = rank[p] === 1 && !out ? rgba(mix(c, [255, 255, 255], 0.4), 1) : 'rgba(200,205,235,0.45)';
      ctx.fillText(out ? '—' : '#' + rank[p], cx + cw - 14, cy + 40);
      // name
      ctx.textAlign = 'left';
      this.glowText(ctx, this.short(m.names[p], 16), cx + 22, cy + 40, '700 27px ' + FONT_UI, rgba(mix(c, [255, 255, 255], 0.3), 1), out ? 0 : 12);
      // stats
      const cells = stat(m.statCells, p), trp = stat(m.statTroops, p);
      ctx.font = '500 14px ' + FONT_UI; ctx.fillStyle = 'rgba(170,178,220,0.7)';
      ctx.fillText('领土', cx + 22, cy + 78); ctx.fillText('兵力', cx + 170, cy + 78);
      ctx.font = '700 30px ' + FONT_NUM; ctx.fillStyle = 'rgba(240,242,255,0.95)';
      ctx.fillText(fmt(cells), cx + 22, cy + 112); ctx.fillText(fmt(trp), cx + 170, cy + 112);
      // share bars
      const bw = cw - 44, by = cy + (P <= 2 ? 130 : 124);
      const sh1 = totC > 0 ? cells / totC : 0, sh2 = totT > 0 ? trp / totT : 0;
      ctx.fillStyle = 'rgba(255,255,255,0.07)'; ctx.fillRect(cx + 22, by, bw, 6); ctx.fillRect(cx + 22, by + 14, bw, 6);
      ctx.fillStyle = rgba(c, 0.95); ctx.fillRect(cx + 22, by, bw * sh1, 6);
      ctx.fillStyle = rgba(mix(c, [255, 255, 255], 0.35), 0.85); ctx.fillRect(cx + 22, by + 14, bw * sh2, 6);
      // status line
      ctx.font = '500 14px ' + FONT_UI; ctx.textAlign = 'left';
      let st = '', stc = 'rgba(170,178,220,0.6)';
      const bc = (j) => m.badCum[(clamp(Math.floor(tau + 1e-6), 0, T) * P + p) * 3 + j];
      if (out) { st = '出局 · 第 ' + m.turnNo[m.eliminatedAt[p]] + ' 回合'; stc = 'rgba(255,150,160,0.95)'; }
      else {
        const parts = [];
        if (bc(0)) parts.push('超时 ×' + bc(0)); if (bc(1)) parts.push('格式错 ×' + bc(1)); if (bc(2)) parts.push('已崩溃');
        const bk = m.bank[clamp(Math.floor(tau + 1e-6), 0, T) * P + p];
        if (m.bankMax && bk >= 0 && bk < m.bankMax - 0.5) parts.push('备用时间 ' + (bk / 1000).toFixed(1) + 's');
        if (parts.length) { st = parts.join('  '); stc = 'rgba(255,200,120,0.95)'; }
        else st = '占比  领土 ' + Math.round(sh1 * 100) + '%  兵力 ' + Math.round(sh2 * 100) + '%';
      }
      const sy = by + (P <= 2 ? 46 : 44);
      ctx.fillStyle = stc; ctx.fillText(st, cx + 22, sy);
      if (showEnd && m.end.winner === p) {
        ctx.globalAlpha = sstep(0.4, 1.2, view.endTime);
        ctx.font = '800 15px ' + FONT_UI; ctx.textAlign = 'right';
        ctx.fillStyle = rgba(mix(c, [255, 255, 255], 0.5), 1); ctx.fillText('★ 胜者', cx + cw - 14, sy);
      }
      ctx.globalAlpha = 1;
    }

    // ---- bottom charts
    const G = this.chartGeom, S = this.S;
    const xNow = G.x0 + (T > 0 ? clamp(tau / T, 0, 1) : 0) * G.w;
    const drawChart = (cv, y0, label) => {
      ctx.font = '600 14px ' + FONT_UI; ctx.fillStyle = 'rgba(170,178,220,0.65)'; ctx.textAlign = 'left';
      ctx.fillText(label, this.layout.chart.x, y0 + G.h / 2 + 5);
      ctx.fillStyle = 'rgba(255,255,255,0.03)'; ctx.fillRect(G.x0, y0, G.w, G.h);
      if (!view.reveal) {
        ctx.globalAlpha = 0.18; ctx.drawImage(cv, G.x0, y0, G.w, G.h); ctx.globalAlpha = 1;
      }
      const vw = xNow - G.x0;
      if (vw > 0.5) ctx.drawImage(cv, 0, 0, vw * S, G.h * S, G.x0, y0, vw, G.h);
    };
    drawChart(this.chartCells, G.y1, '领土占比');
    drawChart(this.chartTroops, G.y2, '兵力占比');
    // markers
    for (const c of m.collapses) {
      if (view.reveal && c.turn > tau) continue;
      const X = G.x0 + c.turn / T * G.w;
      ctx.fillStyle = rgba(RED, 0.55); ctx.fillRect(X - 0.5, G.y1, 1, G.y2 + G.h - G.y1);
    }
    for (let p = 0; p < P; p++) {
      const kk = m.eliminatedAt[p]; if (kk == null || (view.reveal && kk > tau)) continue;
      const X = G.x0 + kk / T * G.w;
      ctx.strokeStyle = rgba(this.rgb[p], 0.95); ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(X - 5, G.y1 - 9); ctx.lineTo(X + 5, G.y1 - 1); ctx.moveTo(X + 5, G.y1 - 9); ctx.lineTo(X - 5, G.y1 - 1); ctx.stroke();
    }
    // playhead
    ctx.fillStyle = 'rgba(255,255,255,0.9)'; ctx.shadowColor = 'rgba(180,220,255,1)'; ctx.shadowBlur = 10;
    ctx.fillRect(xNow - 1, G.y1 - 4, 2, G.y2 + G.h - G.y1 + 8);
    ctx.shadowBlur = 0;
    ctx.restore();
  }

  drawVictory(ctx, e) {
    const m = this.m, W = NH.W, H = NH.H, L = this.layout.map, end = m.end;
    const cx = L.x + L.w / 2, cy = L.y + L.h / 2 - 10;
    ctx.save();
    const dark = sstep(0, 0.9, e);
    ctx.fillStyle = 'rgba(2,3,8,' + (0.74 * dark).toFixed(3) + ')';
    ctx.fillRect(L.x - 10, L.y - 10, L.w + 20, L.h + 20);
    const win = end.winner;
    const c = win != null ? this.rgb[win] : [220, 225, 255];
    // flash + rings
    if (e < 0.45) { ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = rgba(mix(c, [255, 255, 255], 0.6), 0.32 * Math.pow(1 - e / 0.45, 2)); ctx.fillRect(0, 0, W, H); ctx.globalCompositeOperation = 'source-over'; }
    ctx.globalCompositeOperation = 'lighter';
    for (let w = 0; w < 3; w++) {
      const u = (e - w * 0.18) / 1.6; if (u <= 0 || u >= 1) continue;
      ctx.beginPath(); ctx.arc(cx, cy, 60 + 620 * easeOut(u), 0, TAU);
      ctx.strokeStyle = rgba(c, (1 - u) * 0.75); ctx.lineWidth = 10 * (1 - u) + 1; ctx.stroke();
    }
    ctx.globalCompositeOperation = 'source-over';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    // KO slam
    const ko = end.kind === 'ko';
    if (ko && e < 1.9) {
      const s = 1 + 1.6 * Math.pow(1 - clamp(e / 0.35, 0, 1), 3) + 0.25 * sstep(1.3, 1.9, e);
      const a = clamp(e / 0.12, 0, 1) * (1 - sstep(1.3, 1.85, e));
      ctx.save(); ctx.translate(cx, cy); ctx.scale(s, s); ctx.globalAlpha = a;
      ctx.font = '900 200px ' + FONT_NUM; ctx.textAlign = 'center'; ctx.lineJoin = 'round';
      ctx.lineWidth = 16; ctx.strokeStyle = 'rgba(2,3,10,0.85)'; ctx.strokeText('K.O.', 0, 0);
      ctx.shadowColor = rgba(c, 1); ctx.shadowBlur = 70;
      ctx.fillStyle = rgba(mix(c, [255, 255, 255], 0.75), 1); ctx.fillText('K.O.', 0, 0);
      ctx.shadowBlur = 0;
      ctx.restore();
    }
    const t0 = ko ? 1.8 : 0.35;
    const a = sstep(t0, t0 + 0.6, e);
    if (a > 0) {
      ctx.globalAlpha = a;
      const lift = (1 - easeOut(clamp((e - t0) / 0.8, 0, 1))) * 30;
      ctx.font = '700 22px ' + FONT_UI; ctx.fillStyle = 'rgba(210,215,245,0.85)';
      ctx.fillText(end.kind === 'draw' ? '对局结束' : '胜者  WINNER', cx, cy - 120 + lift);
      const title = win != null ? this.short(m.names[win], 18) : '平局 DRAW';
      this.glowText(ctx, title, cx, cy - 40 + lift, '800 96px ' + FONT_UI, rgba(mix(c, [255, 255, 255], 0.2), 1), 46, 'center');
      ctx.font = '600 26px ' + FONT_UI; ctx.fillStyle = 'rgba(230,233,255,0.9)';
      ctx.fillText(end.reason + ' · 第 ' + end.turn + ' 回合', cx, cy + 50 + lift);
      // ranking row
      if (end.scores) {
        const ord = [...Array(m.P).keys()].sort((p, q) => (end.ranks ? end.ranks[p] - end.ranks[q] : end.scores[q] - end.scores[p]));
        const n = ord.length, bw = 230, gap = 18, x0 = cx - (n * bw + (n - 1) * gap) / 2;
        ord.forEach((p, i) => {
          const X = x0 + i * (bw + gap), Y = cy + 110 + lift;
          const pc = this.rgb[p];
          ctx.fillStyle = rgba(pc, 0.12); ctx.fillRect(X, Y, bw, 76);
          ctx.fillStyle = rgba(pc, 1); ctx.fillRect(X, Y, bw, 3);
          ctx.textAlign = 'left'; ctx.font = '700 20px ' + FONT_NUM; ctx.fillStyle = 'rgba(220,225,255,0.7)';
          ctx.fillText('#' + (end.ranks ? end.ranks[p] : i + 1), X + 12, Y + 26);
          ctx.font = '700 20px ' + FONT_UI; ctx.fillStyle = rgba(mix(pc, [255, 255, 255], 0.3), 1);
          ctx.fillText(this.short(m.names[p], 13), X + 52, Y + 26);
          ctx.font = '600 22px ' + FONT_NUM; ctx.fillStyle = 'rgba(240,242,255,0.92)';
          const ea = m.eliminatedAt[p];
          if (ea != null && !(end.scores[p] > 0)) { ctx.font = '600 18px ' + FONT_UI; ctx.fillStyle = 'rgba(200,205,235,0.6)'; ctx.fillText('第 ' + m.turnNo[ea] + ' 回合出局', X + 12, Y + 58); }
          else ctx.fillText(fmt(end.scores[p] || 0) + ' 分', X + 12, Y + 58);
        });
        ctx.textAlign = 'center';
      }
    }
    ctx.restore();
  }

  drawIntro(ctx, alpha, t) {
    const m = this.m, W = NH.W, H = NH.H;
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.fillStyle = 'rgba(2,3,8,0.86)'; ctx.fillRect(0, 0, W, H);
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    const cx = W / 2, cy = H / 2;
    const rise = (1 - easeOut(clamp(t / 1.0, 0, 1))) * 24;
    this.glowText(ctx, 'NEON HIVE', cx, cy - 200 + rise, '800 54px ' + FONT_NUM, 'rgba(140,230,255,1)', 30, 'center');
    ctx.font = '600 26px ' + FONT_UI; ctx.fillStyle = 'rgba(210,215,250,0.85)';
    ctx.fillText('霓虹蜂巢 · ' + (m.mode === 'duel' ? '1 对 1 对决' : m.P + ' 人混战') + (m.seed != null ? ' · 地图 #' + m.seed : ''), cx, cy - 140 + rise);
    const P = m.P;
    if (P === 2) {
      const a2 = sstep(0.3, 0.9, t);
      ctx.globalAlpha = alpha * a2;
      this.glowText(ctx, this.short(m.names[0], 16), cx - 60, cy + 10, '800 76px ' + FONT_UI, rgba(mix(this.rgb[0], [255, 255, 255], 0.2), 1), 40, 'right');
      this.glowText(ctx, this.short(m.names[1], 16), cx + 60, cy + 10, '800 76px ' + FONT_UI, rgba(mix(this.rgb[1], [255, 255, 255], 0.2), 1), 40, 'left');
      ctx.font = '800 34px ' + FONT_NUM; ctx.fillStyle = 'rgba(255,255,255,0.75)'; ctx.textAlign = 'center';
      ctx.fillText('VS', cx, cy + 12);
    } else {
      for (let p = 0; p < P; p++) {
        const a2 = sstep(0.25 + p * 0.15, 0.75 + p * 0.15, t);
        ctx.globalAlpha = alpha * a2;
        const col = p % 2, row = Math.floor(p / 2);
        const X = cx + (col ? 60 : -60), Y = cy - 10 + row * 96;
        this.glowText(ctx, this.short(m.names[p], 16), X, Y, '800 64px ' + FONT_UI, rgba(mix(this.rgb[p], [255, 255, 255], 0.2), 1), 34, col ? 'left' : 'right');
      }
    }
    ctx.restore();
  }
}
NH.Renderer = Renderer;

/* ------------------------------------------------------------------ record timeline */
/** Returns {total, at(t) -> {tau, endTime, intro, introT}} for a scripted video. */
NH.recordTimeline = function (model, opt) {
  opt = opt || {};
  const tps = opt.tps || (model.P <= 2 ? 3 : 5);
  const I = opt.intro != null ? opt.intro : 3.2, O = opt.outro != null ? opt.outro : 6.5, lead = 0.6;
  const play = model.T / tps;
  const total = I + lead + play + O;
  return {
    total, tps,
    at(t) {
      if (t < I) return { tau: 0, endTime: -1, intro: t < I - 0.8 ? 1 : 1 - (t - (I - 0.8)) / 0.8, introT: t };
      if (t < I + lead) return { tau: 0, endTime: -1, intro: 0 };
      const tp = t - I - lead;
      if (tp < play) return { tau: tp * tps, endTime: -1, intro: 0 };
      return { tau: model.T, endTime: t - I - lead - play, intro: 0 };
    }
  };
};

root.NH = NH;
if (typeof module !== 'undefined' && module.exports) module.exports = NH;
})(typeof window !== 'undefined' ? window : globalThis);
