/* Star Fleet (星际舰队) replay viewer: core (no DOM). gzip, parsing, model, record timeline.
 * Runs in the browser (inlined into starfleet_viewer.html) and in Node (tools/render.js).
 * The gzip fallback is copied from the Neon Hive viewer. */
(function (root) {
'use strict';
const SF = {};
SF.VERSION = '2.0.0';
const TAU = Math.PI * 2;
const clamp = (x, a, b) => x < a ? a : x > b ? b : x;

/* ------------------------------------------------------------------ gzip (fallback when DecompressionStream is missing) */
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
SF.isGzip = u8 => u8.length > 2 && u8[0] === 0x1f && u8[1] === 0x8b;
/** Pure-JS gunzip (handles multi-member files). */
SF.gunzipJS = function (u8) {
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
SF.gunzip = async function (u8, opts) {
  opts = opts || {};
  if (!opts.forceJS && typeof DecompressionStream !== 'undefined' && typeof Blob !== 'undefined' && typeof Response !== 'undefined') {
    try {
      const stream = new Blob([u8]).stream().pipeThrough(new DecompressionStream('gzip'));
      const buf = await new Response(stream).arrayBuffer();
      return { bytes: new Uint8Array(buf), method: 'DecompressionStream' };
    } catch (e) { /* fall back below */ }
  }
  return { bytes: SF.gunzipJS(u8), method: 'js-inflate' };
};
SF.bytesToText = async function (u8, opts) {
  let method = 'plain';
  if (SF.isGzip(u8)) { const r = await SF.gunzip(u8, opts); u8 = r.bytes; method = r.method; }
  return { text: new TextDecoder('utf-8').decode(u8), method };
};

/* ------------------------------------------------------------------ parsing */
SF.parseReplay = function (text) {
  const warnings = [];
  let header = null, result = null; const turns = [];
  let bad = 0, lineNo = 0, start = 0; const n = text.length;
  while (start < n) {
    let end = text.indexOf('\n', start); if (end < 0) end = n;
    lineNo++;
    const line = text.slice(start, end).trim(); start = end + 1;
    if (!line) continue;
    let o; try { o = JSON.parse(line); } catch (e) { bad++; if (bad <= 3) warnings.push('第 ' + lineNo + ' 行不是合法 JSON，已跳过' + (start >= n ? '（文件可能被截断）' : '')); continue; }
    if (!o || typeof o !== 'object') continue;
    const t = o.type || (o.planets && o.rules ? 'header' : o.turn != null ? 'turn' : o.ranks ? 'result' : null);
    if (t === 'header' && !header) header = o; else if (t === 'turn') turns.push(o); else if (t === 'result') result = o;
  }
  if (bad > 3) warnings.push('共有 ' + bad + ' 行无法解析');
  if (!header) throw new Error('找不到 header 行：这不像是星际舰队的回放文件');
  if (!Array.isArray(header.planets)) throw new Error('header 里没有 planets：这不像是星际舰队的回放文件');
  if (/^starfleet-replay\/1$/.test(header.format || '') || (header.planets[0] && header.planets[0].orbit != null && header.planets[0].x == null))
    throw new Error('这是旧版（公转轨道）规则的回放，这个播放器只读航道版（starfleet-replay/2）');
  if (header.format && !/^starfleet-replay\/2$/.test(header.format)) warnings.push('回放格式是 ' + header.format + '，播放器按 starfleet-replay/2 读取，可能有偏差');
  if (!Array.isArray(header.lanes)) throw new Error('header 里没有 lanes（航道）：这不像是航道版星际舰队的回放文件');
  turns.sort((a, b) => (a.turn || 0) - (b.turn || 0));
  if (!result) warnings.push('没有 result 行，这局可能没有正常结束');
  return { header, turns, result, warnings };
};

/* ------------------------------------------------------------------ model */
SF.KIND_NAME = { normal: '普通星', dock: '船坞星', fortress: '要塞星' };
SF.SIZE_NAME = ['', '小', '中', '大'];

SF.buildModel = function (raw) {
  const h = raw.header, R = raw.result, turns = raw.turns, warnings = raw.warnings.slice();
  const rules = h.rules || {};
  const P = (h.players && h.players.length) || rules.players || 2;
  const pl = h.planets, NP = pl.length;
  const T = turns.length ? turns[turns.length - 1].turn : 0;
  const names = Array.from({ length: P }, (_, p) => (h.players && h.players[p] != null ? String(h.players[p]) : '玩家 ' + (p + 1)));
  const m = { raw, P, NP, T, names, rules, mode: h.mode || (P === 2 ? 'duel' : 'ffa'), seed: h.seed, planets: pl, homes: h.homes || [],
    maxTurns: rules.max_turns || T, mapR: rules.map_radius || Math.max(...pl.map(q => Math.hypot(q.x, q.y))), warnings };
  // ---- lanes: [[a, b, length]], adjacency, lane index by planet pair, chokepoints
  m.lanes = (h.lanes || []).map(([a, b, len]) => ({ a: Math.min(a, b), b: Math.max(a, b), len: len != null ? len : Math.hypot(pl[a].x - pl[b].x, pl[a].y - pl[b].y) }));
  m.laneIdx = new Map(); m.lanes.forEach((l, j) => m.laneIdx.set(l.a * 4096 + l.b, j));
  m.laneOf = (a, b) => { const j = m.laneIdx.get(Math.min(a, b) * 4096 + Math.max(a, b)); return j == null ? -1 : j; };
  m.adj = pl.map(() => []); for (const l of m.lanes) { m.adj[l.a].push([l.b, l.len]); m.adj[l.b].push([l.a, l.len]); }
  m.between = betweenness(NP, m.adj);
  { // a chokepoint: a planet that many shortest paths run through (top fifth of the map); fortresses there are the "咽喉要塞"
    const srt = Array.from(m.between).sort((a, b) => b - a), cut = srt[Math.max(0, Math.floor(NP * 0.2) - 1)] || 0;
    m.choke = pl.map((q, i) => m.between[i] > 0 && m.between[i] >= cut);
  }
  m.prodScore = rules.prod_score != null ? rules.prod_score : 20;
  // ---- planet state per time k (after k turns)
  const owner = new Int8Array((T + 1) * NP).fill(-1), ships = new Int32Array((T + 1) * NP);
  for (const [i, o, s] of h.initial || []) { owner[i] = o; ships[i] = s; }
  const byTurn = new Array(T + 1).fill(null);
  for (const t of turns) if (t.turn >= 1 && t.turn <= T) byTurn[t.turn] = t;
  for (let k = 1; k <= T; k++) {
    owner.copyWithin(k * NP, (k - 1) * NP, k * NP); ships.copyWithin(k * NP, (k - 1) * NP, k * NP);
    const t = byTurn[k]; if (!t) { warnings.push('缺少第 ' + k + ' 回合的记录'); continue; }
    for (const [i, o, s] of t.changes || []) { owner[k * NP + i] = o; ships[k * NP + i] = s; }
  }
  m.owner = owner; m.ships = ships; m.byTurn = byTurn;
  // ---- fleets
  const fleets = [], fmap = new Map(), launchOut = new Int32Array((T + 1) * NP);
  for (let k = 1; k <= T; k++) {
    const t = byTurn[k]; if (!t) continue;
    for (const L of t.launched || []) {
      const [id, p, n, src, dst, arr] = L;
      const a = pl[src] || { x: 0, y: 0 }, b = pl[dst] || { x: 0, y: 0 };
      if (m.laneOf(src, dst) < 0) { if (!m._offLane) warnings.push('有舰队不是沿航道飞的（第 ' + k + ' 回合，#' + src + ' → #' + dst + '）'); m._offLane = true; }
      const f = { id, p, n0: n, src, dst, lane: m.laneOf(src, dst), t0: k - 1, t1: arr, x0: a.x, y0: a.y, x1: b.x, y1: b.y, end: arr, endKind: 'land', deadTurn: arr, hist: [[k - 1, n, k - 1]] };
      fleets.push(f); fmap.set(id, f); launchOut[k * NP + src] += n;
    }
  }
  m.fleets = fleets; m.fleetById = fmap; m.launchOut = launchOut;
  // ---- battles and landings
  const battles = [], landings = [];
  for (let k = 1; k <= T; k++) {
    const t = byTurn[k]; if (!t) continue;
    for (const b of t.battles || []) {
      const [x, y, a, bb, na, nb, s, la, lb, at] = b, fa = fmap.get(a), fb = fmap.get(bb), d = Math.min(na, nb), tau = k - 1 + clamp(s == null ? 0.5 : s, 0, 1);
      battles.push({ k, tau, x, y, a, b: bb, pa: fa ? fa.p : -1, pb: fb ? fb.p : -1, na, nb, d, la: la != null ? la : fa ? fa.src : -1, lb: lb != null ? lb : fa ? fa.dst : -1, at: at != null ? at : 0.5, fa, fb });
      for (const [f, nn] of [[fa, na], [fb, nb]]) if (f) {
        f.hist.push([tau, nn - d, k]);
        if (nn - d <= 0) { f.end = tau; f.endKind = 'battle'; f.deadTurn = k; }
      }
    }
    for (const L of t.landings || []) {
      const pid = L[0], sides = L.slice(1, -2), win = L[L.length - 2], after = L[L.length - 1];
      const prev = owner[(k - 1) * NP + pid];
      landings.push({ k, planet: pid, sides, winner: win, after, prevOwner: prev, captured: win !== prev, contested: sides.length > 1 || (sides.length === 1 && sides[0][0] !== prev) });
    }
  }
  m.battles = battles; m.landings = landings;
  // ---- over-cap decay (engine 2.1.0): ships lost each turn on planets stacked above decay_limit x cap
  const decay = [], decayByTurn = new Array(T + 1).fill(null), decayCum = new Float64Array((T + 1) * P), decayTurn = new Float64Array(T + 1);
  for (let k = 1; k <= T; k++) {
    decayCum.copyWithin(k * P, (k - 1) * P, k * P);
    const t = byTurn[k]; if (!t || !t.decay || !t.decay.length) continue;
    const arr = [];
    for (const [pid, n] of t.decay) {
      if (!(n > 0) || !pl[pid]) continue;
      const o = owner[k * NP + pid] >= 0 ? owner[k * NP + pid] : owner[(k - 1) * NP + pid];
      const d = { k, planet: pid, n, p: o, after: ships[k * NP + pid] };
      decay.push(d); arr.push(d); if (o >= 0) decayCum[k * P + o] += n; decayTurn[k] += n;
    }
    if (arr.length) decayByTurn[k] = arr;
  }
  m.decay = decay; m.decayByTurn = decayByTurn; m.decayCum = decayCum; m.decayTurn = decayTurn; m.hasDecay = decay.length > 0 || rules.decay_rate != null;
  m.decayLimit = rules.decay_limit != null ? rules.decay_limit : 1; m.decayRate = rules.decay_rate != null ? rules.decay_rate : 0;
  // ---- per-player stats, scores, time bank
  const st = new Float64Array((T + 1) * P * 3), score = new Float64Array((T + 1) * P), bank = new Float64Array((T + 1) * P).fill(-1);
  const prodOf = i => pl[i].prod || 0;
  { // time 0 from the initial state
    for (let i = 0; i < NP; i++) { const o = owner[i]; if (o >= 0) { st[o * 3] += 1; st[o * 3 + 1] += ships[i]; st[o * 3 + 2] += prodOf(i); } }
    for (let p = 0; p < P; p++) { score[p] = st[p * 3 + 1] + m.prodScore * st[p * 3 + 2]; bank[p] = rules.time_bank_ms != null ? rules.time_bank_ms : -1; }
  }
  // ships in flight per time k (for the consistency check)
  const flying = new Float64Array((T + 1) * P);
  for (const f of fleets) for (let k = f.t0 + 1; k < Math.min(T + 1, f.deadTurn); k++) { let n = f.n0; for (const hh of f.hist) if (hh[2] <= k) n = hh[1]; flying[k * P + f.p] += n; }
  let mism = 0;
  for (let k = 1; k <= T; k++) {
    const t = byTurn[k];
    const cs = new Float64Array(P * 3);
    for (let i = 0; i < NP; i++) { const o = owner[k * NP + i]; if (o >= 0) { cs[o * 3] += 1; cs[o * 3 + 1] += ships[k * NP + i]; cs[o * 3 + 2] += prodOf(i); } }
    for (let p = 0; p < P; p++) cs[p * 3 + 1] += flying[k * P + p];
    for (let p = 0; p < P; p++) {
      const s = t && t.stats && t.stats[p];
      for (let j = 0; j < 3; j++) st[(k * P + p) * 3 + j] = s ? s[j] : cs[p * 3 + j];
      if (s && (s[0] !== cs[p * 3] || Math.abs(s[1] - cs[p * 3 + 1]) > 0.5 || Math.abs(s[2] - cs[p * 3 + 2]) > 1e-6)) mism++;
      score[k * P + p] = t && t.scores ? t.scores[p] : st[(k * P + p) * 3 + 1] + m.prodScore * st[(k * P + p) * 3 + 2];
      bank[k * P + p] = t && t.bank_ms ? t.bank_ms[p] : bank[(k - 1) * P + p];
    }
  }
  if (mism) warnings.push('有 ' + mism + ' 处玩家统计和回放里的行星、舰队对不上（以文件里的 stats 为准）');
  m.st = st; m.score = score; m.bank = bank; m.flying = flying;
  m.statAt = (k, p, j) => st[(k * P + p) * 3 + j];
  // ---- elimination, status
  m.eliminatedAt = new Array(P).fill(null);
  for (let k = 1; k <= T; k++) { const t = byTurn[k]; if (t && t.eliminated) for (const p of t.eliminated) if (m.eliminatedAt[p] == null) m.eliminatedAt[p] = k; }
  // ---- events (for commentary, chart marks and sounds)
  const ev = [];
  let leader = null;
  for (let k = 1; k <= T; k++) {
    const s = []; for (let p = 0; p < P; p++) s.push([score[k * P + p], p]); s.sort((a, b) => b[0] - a[0]);
    if (k >= 5 && s.length > 1 && s[0][0] >= 1.06 * s[1][0] && s[0][0] > 0) {
      if (leader != null && s[0][1] !== leader) ev.push({ turn: k, kind: 'lead', p: s[0][1], q: leader });
      leader = s[0][1];
    }
    for (let p = 0; p < P; p++) if (m.eliminatedAt[p] === k) ev.push({ turn: k, kind: 'elim', p });
    const t = byTurn[k];
    if (t && t.status) for (let p = 0; p < P; p++) { const x = t.status[p]; if (x === 'timeout' || x === 'malformed' || x === 'crashed') { if (!ev.some(e => e.kind === x && e.p === p)) ev.push({ turn: k, kind: x, p }); } }
  }
  for (const L of landings) {
    if (!L.captured) continue;
    const pid = L.planet, q = pl[pid];
    if (q.home_of >= 0 && L.prevOwner === q.home_of && L.winner >= 0) ev.push({ turn: L.k, kind: 'home', p: L.winner, q: L.prevOwner, planet: pid });
    else if (L.prevOwner >= 0 && L.winner >= 0) ev.push({ turn: L.k, kind: 'take', p: L.winner, q: L.prevOwner, planet: pid, att: L.sides.reduce((a, s) => s[0] === L.winner ? a + s[1] : a, 0) });
  }
  for (const b of battles) ev.push({ turn: b.k, kind: 'battle', p: b.pa, q: b.pb, n: b.d, b });
  ev.sort((a, b) => a.turn - b.turn);
  m.events = ev;
  // ---- fighting between players per turn: ships lost in lane battles plus ships lost landing on another player's planet.
  // A stretch of 20+ turns after first contact with no turn of 60+ such losses is a standoff ("对峙").
  const fightLoss = new Float64Array(T + 1);
  for (const b of battles) fightLoss[b.k] += 2 * b.d;
  for (const L of landings) if (L.prevOwner >= 0 && L.sides.some(([p]) => p !== L.prevOwner)) fightLoss[L.k] += Math.max(0, L.sides.reduce((a, s) => a + s[1], 0) - L.after);
  m.fightLoss = fightLoss;
  m.frontAt = k => { const out = []; for (let j = 0; j < m.lanes.length; j++) { const l = m.lanes[j], oa = owner[k * NP + l.a], ob = owner[k * NP + l.b]; if (oa >= 0 && ob >= 0 && oa !== ob) out.push(j); } return out; };
  let contact = null; for (let k = 1; k <= T && contact == null; k++) if (m.frontAt(k).length) contact = k;
  m.contact = contact; m.quiet = [];
  { const st0 = contact != null ? contact : Math.min(T, 30); let s = null;
    for (let k = st0 + 1; k <= T + 1; k++) {
      const q = k <= T && fightLoss[k] < 60;
      if (q && s == null) s = k; if (!q && s != null) { if (k - s >= 20) m.quiet.push([s, k - 1]); s = null; }
    } }
  m.quietAt = k => { for (const q of m.quiet) if (k >= q[0] && k <= q[1]) return q; return null; };

  // ---- end
  m.end = computeEnd(m, R, byTurn);
  return m;
};
/** shortest-path betweenness with lane length as distance (Brandes), the same idea the map maker uses to place fortresses */
function betweenness(n, adj) {
  const cb = new Float64Array(n);
  for (let s = 0; s < n; s++) {
    const S = [], Pr = Array.from({ length: n }, () => []), sig = new Float64Array(n), dist = new Float64Array(n).fill(Infinity);
    sig[s] = 1; dist[s] = 0; const done = new Uint8Array(n);
    for (;;) { // dijkstra, small n
      let v = -1, bd = Infinity; for (let i = 0; i < n; i++) if (!done[i] && dist[i] < bd) { bd = dist[i]; v = i; }
      if (v < 0) break; done[v] = 1; S.push(v);
      for (const [w, len] of adj[v]) { const nd = dist[v] + len;
        if (nd < dist[w] - 1e-9) { dist[w] = nd; sig[w] = sig[v]; Pr[w] = [v]; }
        else if (Math.abs(nd - dist[w]) <= 1e-9) { sig[w] += sig[v]; Pr[w].push(v); } }
    }
    const dl = new Float64Array(n);
    while (S.length) { const w = S.pop(); for (const v of Pr[w]) dl[v] += sig[v] / sig[w] * (1 + dl[w]); if (w !== s) cb[w] += dl[w]; }
  }
  return cb;
}
function fleetShipsAt(f, tau) { let n = f.n0; for (const [t, v] of f.hist) if (t <= tau + 1e-9) n = v; else break; return n; }
SF.fleetShipsAt = fleetShipsAt;

function computeEnd(m, R, byTurn) {
  const T = m.T, P = m.P, last = byTurn[T];
  const scores = R && R.scores ? R.scores : Array.from({ length: P }, (_, p) => m.score[T * P + p]);
  let ranks = R && R.ranks;
  if (!ranks) { const ord = [...Array(P).keys()].sort((a, b) => scores[b] - scores[a]); ranks = new Array(P); ord.forEach((p, i) => { ranks[p] = i > 0 && scores[p] === scores[ord[i - 1]] ? ranks[ord[i - 1]] : i + 1; }); }
  let kind = R && R.end;
  if (!kind) kind = last && last.knockout != null ? 'knockout' : m.eliminatedAt.some(x => x != null) ? 'elimination' : 'turn_limit';
  const winner = R ? R.winner : (ranks.filter(r => r === 1).length === 1 ? ranks.indexOf(1) : null);
  const draw = R ? !!R.draw : winner == null;
  let reason;
  if (draw) reason = '平局';
  else if (kind === 'knockout') reason = '碾压判胜（总兵力是对手的 ' + (m.rules.ko_ratio || 20) + ' 倍以上）';
  else if (kind === 'elimination') reason = P === 2 ? '对手全军覆没' : '其余玩家全部出局';
  else reason = '打满 ' + T + ' 回合，按得分定胜负';
  return { kind: kind === 'knockout' ? 'ko' : kind, winner, draw, ranks, scores, reason, turn: T };
}

/* ------------------------------------------------------------------ geometry */
/* planets do not move in the lane version */
SF.planetXY = function (q) { return [q.x, q.y]; };
SF.fleetXY = function (f, tau) { const u = clamp((tau - f.t0) / Math.max(1e-9, f.t1 - f.t0), 0, 1); return [f.x0 + (f.x1 - f.x0) * u, f.y0 + (f.y1 - f.y0) * u]; };

/* ------------------------------------------------------------------ record timeline */
/** Video pacing: about 45 seconds of play for a typical game. Returns {total, tps, at(t) -> {tau, endTime, intro, introT}}. */
SF.defaultTps = function (m) { return m.P <= 2 ? clamp(Math.round(m.T / 45), 3, 6) : clamp(Math.round(m.T / 40), 4, 7); };
SF.recordTimeline = function (model, opt) {
  opt = opt || {};
  const tps = opt.tps || SF.defaultTps(model);
  const I = opt.intro != null ? opt.intro : 3.2, O = opt.outro != null ? opt.outro : 6.5, lead = 0.6;
  const play = model.T / tps, total = I + lead + play + O;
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

root.SF = SF;
if (typeof module !== 'undefined' && module.exports) module.exports = SF;
})(typeof window !== 'undefined' ? window : globalThis);
