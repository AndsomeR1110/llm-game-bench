/* Star Fleet replay viewer · sound effects (same synth approach as the Neon Hive viewer).
 * Every sound is synthesised here from plain maths (no audio files), so the page stays one file and the
 * offline renderer (tools/render.js) gets exactly the same sounds as the browser.
 *   SF.Sfx.make(type, amt)      -> Float32Array of samples at NH.Sfx.SR (mono)
 *   SF.Sfx.events(model)        -> [{tau, type, amt}] sorted by tau; a sound starts when playback crosses tau
 *   SF.Sfx.mixTrack(model, tl, fps, nFrames) -> Float32Array for a whole recorded video (offline render)
 * Types: tick (each turn), launch (a big fleet takes off), clash (space encounter, heavier when bigger),
 *        grab (a neutral planet taken), capture (an enemy planet taken), home (a home planet falls),
 *        lead (lead change), elim (a player is out), finish (game over on score), ko (knockout). */
(function (root) {
'use strict';
const SF = root.SF || (typeof require !== 'undefined' ? require('./core.js') : null);
const SR = 44100, TAU = Math.PI * 2;
const clamp = (x, a, b) => x < a ? a : x > b ? b : x;

function rng(seed) { let s = seed >>> 0 || 1; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296 * 2 - 1; }; }
function buf(sec) { return new Float32Array(Math.ceil(sec * SR)); }
/** one-pole low-pass in place */
function lp(a, hz) { const k = 1 - Math.exp(-TAU * hz / SR); let y = 0; for (let i = 0; i < a.length; i++) { y += (a[i] - y) * k; a[i] = y; } return a; }
function hp(a, hz) { const k = 1 - Math.exp(-TAU * hz / SR); let y = 0; for (let i = 0; i < a.length; i++) { y += (a[i] - y) * k; a[i] -= y; } return a; }
/** soft bell: a few sine partials with their own decays */
function bell(out, t0, f, amp, dec) {
  const P = [[1, 1, 1], [2.01, 0.32, 0.6], [3.02, 0.12, 0.4], [4.1, 0.05, 0.3]];
  const s0 = Math.floor(t0 * SR);
  for (let i = s0; i < out.length; i++) {
    const t = (i - s0) / SR, att = Math.min(1, t / 0.006);
    let v = 0; for (const [m, a, d] of P) v += a * Math.sin(TAU * f * m * t) * Math.exp(-t / (dec * d));
    out[i] += amp * att * v;
  }
}
/** pitched drum body: sine whose pitch falls from f0 to f1 */
function body(out, t0, f0, f1, amp, dec) {
  const s0 = Math.floor(t0 * SR); let ph = 0;
  for (let i = s0; i < out.length; i++) {
    const t = (i - s0) / SR, f = f1 + (f0 - f1) * Math.exp(-t / 0.045);
    ph += TAU * f / SR; out[i] += amp * Math.min(1, t / 0.003) * Math.exp(-t / dec) * Math.sin(ph);
  }
}
function noiseBurst(out, t0, amp, dec, hz, seed) {
  const r = rng(seed), n = buf(Math.min(out.length / SR - t0, dec * 6));
  for (let i = 0; i < n.length; i++) n[i] = r() * Math.exp(-i / SR / dec);
  lp(n, hz); lp(n, hz);
  const s0 = Math.floor(t0 * SR); for (let i = 0; i < n.length && s0 + i < out.length; i++) out[s0 + i] += amp * n[i];
}
function fadeTail(a, sec) { const n = Math.min(a.length, Math.floor(sec * SR)); for (let i = 0; i < n; i++) a[a.length - 1 - i] *= i / n; return a; }

const MAKERS = {
  // a soft wooden tick, barely there
  tick() {
    const o = buf(0.09);
    for (let i = 0; i < o.length; i++) { const t = i / SR, e = Math.exp(-t / 0.012); o[i] = 0.05 * e * (Math.sin(TAU * 1250 * t) + 0.5 * Math.sin(TAU * 2530 * t)); }
    noiseBurst(o, 0, 0.025, 0.004, 3000, 7);
    return fadeTail(o, 0.01);
  },
  // a deep thud, louder and longer for bigger battles
  clash(amt) {
    amt = clamp(amt, 0, 1);
    const o = buf(0.7 + 0.4 * amt);
    body(o, 0, 150, 46, 0.18 + 0.26 * amt, 0.16 + 0.16 * amt);
    noiseBurst(o, 0, 0.1 + 0.12 * amt, 0.03 + 0.03 * amt, 900, 11);
    body(o, 0.004, 320, 120, 0.05 * amt, 0.05);
    return fadeTail(o, 0.05);
  },
  // a big fleet takes off: a short airy whoosh rising in pitch
  launch(amt) {
    amt = clamp(amt, 0, 1);
    const len = 0.45 + 0.25 * amt, o = buf(len), r = rng(5); let y1 = 0, y2 = 0;
    for (let i = 0; i < o.length; i++) {
      const t = i / SR, u = t / len, hz = 500 + 2200 * u, k = 1 - Math.exp(-TAU * hz / SR);
      y1 += (r() - y1) * k; y2 += (y1 - y2) * k;
      o[i] = (0.05 + 0.06 * amt) * Math.sin(Math.PI * Math.pow(u, 0.7)) * (y1 - y2) * 3;
    }
    return fadeTail(o, 0.03);
  },
  // a neutral planet taken: a light wooden pop
  grab() {
    const o = buf(0.35);
    body(o, 0, 420, 260, 0.08, 0.05);
    bell(o, 0.01, 880, 0.035, 0.12);
    return fadeTail(o, 0.03);
  },
  // an enemy planet taken: a firm thud with a bright ping on top
  capture() {
    const o = buf(0.9);
    body(o, 0, 190, 70, 0.22, 0.14);
    noiseBurst(o, 0, 0.07, 0.02, 1400, 17);
    bell(o, 0.02, 784, 0.06, 0.35);
    return fadeTail(o, 0.05);
  },
  // a home planet falls: low hit and a falling two-note bell
  home() {
    const o = buf(2.0);
    body(o, 0, 140, 38, 0.42, 0.36);
    noiseBurst(o, 0, 0.18, 0.05, 900, 29);
    bell(o, 0.08, 392.0, 0.09, 0.7); bell(o, 0.24, 293.7, 0.1, 0.9);
    return fadeTail(o, 0.15);
  },
  // the lead changes hands: two bright notes going up
  lead() { const o = buf(1.4); bell(o, 0, 659.3, 0.12, 0.5); bell(o, 0.11, 987.8, 0.11, 0.6); return fadeTail(o, 0.1); },
  // a player is out: three notes going down over a soft thud
  elim() {
    const o = buf(1.8);
    body(o, 0, 120, 50, 0.25, 0.22);
    bell(o, 0.02, 523.3, 0.09, 0.5); bell(o, 0.16, 392.0, 0.09, 0.5); bell(o, 0.30, 261.6, 0.11, 0.8);
    return fadeTail(o, 0.15);
  },
  // game over on score: a warm major arpeggio
  finish() {
    const o = buf(3.2);
    body(o, 0, 110, 48, 0.25, 0.3);
    [[0, 261.6], [0.09, 329.6], [0.18, 392.0], [0.30, 523.3], [0.30, 659.3]].forEach(([t, f]) => bell(o, t, f, 0.085, 1.1));
    return fadeTail(o, 0.4);
  },
  // knockout: big hit, then the chord
  ko() {
    const o = buf(3.6);
    body(o, 0, 170, 40, 0.55, 0.42);
    noiseBurst(o, 0, 0.3, 0.06, 1200, 31);
    [[0.14, 196.0], [0.14, 392.0], [0.22, 493.9], [0.30, 587.3], [0.42, 784.0]].forEach(([t, f]) => bell(o, t, f, 0.085, 1.2));
    return fadeTail(o, 0.4);
  },
};

const cache = new Map();
function make(type, amt) {
  const sized = type === 'clash' || type === 'launch', q = Math.round(clamp(amt || 0, 0, 1) * 8);
  const key = sized ? type + ':' + q : type;
  if (!cache.has(key)) cache.set(key, MAKERS[type](sized ? q / 8 : amt));
  return cache.get(key);
}

/** When each sound plays, in turn units (tau). Turn k animates while tau goes from k-1 to k. */
function events(m) {
  const ev = [], T = m.T;
  for (let k = 1; k <= T; k++) ev.push({ tau: k - 1 + 0.02, type: 'tick', amt: 0 });
  // fighting: at most one sound per turn, the biggest one, louder for bigger clashes
  const best = new Map();
  // lane encounters, and fights on landing at another player's planet; the size is the ships lost
  for (const bt of m.battles || []) { const v = 2 * (bt.d || 0); const c = best.get(bt.k); if (!c || v > c.v) best.set(bt.k, { v, tau: bt.tau }); }
  for (const L of m.landings || []) {
    if (!(L.prevOwner >= 0 && L.sides.some(s => s[0] !== L.prevOwner))) continue;
    const v = Math.max(0, L.sides.reduce((a, s) => a + s[1], 0) - L.after); if (v < 30) continue;
    const c = best.get(L.k); if (!c || v > c.v) best.set(L.k, { v, tau: L.k - 1 + 0.84 });
  }
  const bv = [...best.values()].map(c => c.v).sort((a, b) => a - b), bmx = bv.length ? bv[bv.length - 1] : 1;
  for (const c of best.values()) ev.push({ tau: Math.max(0.01, c.tau), type: 'clash', amt: clamp(Math.sqrt(c.v / Math.max(12, bmx)), 0.2, 1) });
  // landings that take a planet: one sound per turn, the most important one
  const take = new Map(), rankOf = { grab: 1, capture: 2, home: 3 };
  for (const L of m.landings || []) {
    if (!L.captured || L.winner < 0) continue;
    const q = m.planets[L.planet];
    const type = L.prevOwner < 0 ? 'grab' : (q && q.home_of >= 0 && q.home_of === L.prevOwner ? 'home' : 'capture');
    const c = take.get(L.k); if (!c || rankOf[type] > rankOf[c]) take.set(L.k, type);
  }
  for (const [k, type] of take) if (!(type !== 'grab' && m.end && m.end.kind === 'ko' && k >= T)) ev.push({ tau: Math.max(0.01, k - 1 + 0.86), type, amt: 0 });
  // big launches: the top few percent of fleet sizes, one per turn
  const sizes = (m.fleets || []).map(f => f.n0).sort((a, b) => a - b);
  if (sizes.length) {
    const thr = Math.max(12, sizes[Math.floor(sizes.length * 0.9)]), mx = sizes[sizes.length - 1], seen = new Set();
    for (const f of m.fleets) if (f.n0 >= thr && !seen.has(f.t0)) { seen.add(f.t0); ev.push({ tau: f.t0 + 0.04, type: 'launch', amt: clamp((f.n0 - thr) / Math.max(1, mx - thr), 0, 1) }); }
  }
  for (const e of m.events || []) {
    if (e.kind === 'lead') ev.push({ tau: Math.max(0.01, e.turn - 1 + 0.45), type: 'lead', amt: 0 });
    if (e.kind === 'elim' && !(m.end && m.end.kind === 'ko' && e.turn >= T)) ev.push({ tau: Math.max(0.01, e.turn - 1 + 0.55), type: 'elim', amt: 0 });
  }
  ev.push({ tau: T - 0.001, type: m.end && m.end.kind === 'ko' ? 'ko' : 'finish', amt: 0 });
  ev.sort((a, b) => a.tau - b.tau);
  return ev;
}

/** Mix the whole sound track of a recorded video (same timeline as the frames). */
function mixTrack(m, tl, fps, nFrames, gain) {
  gain = gain == null ? 0.9 : gain;
  const ev = events(m), out = new Float32Array(Math.ceil(nFrames / fps * SR) + SR);
  let prev = -1, j = 0, lastTick = -1;
  for (let f = 0; f < nFrames; f++) {
    const s = tl.at(f / fps), tau = s.intro > 0 && s.tau === 0 ? -1 : s.tau;
    while (j < ev.length && ev[j].tau <= tau) {
      if (ev[j].tau > prev) {
        const e = ev[j], t = f / fps;
        if (!(e.type === 'tick' && t - lastTick < 0.12)) {
          if (e.type === 'tick') lastTick = t;
          const b = make(e.type, e.amt), s0 = Math.floor(t * SR);
          for (let i = 0; i < b.length && s0 + i < out.length; i++) out[s0 + i] += b[i];
        }
      }
      j++;
    }
    prev = tau;
  }
  for (let i = 0; i < out.length; i++) out[i] = Math.tanh(out[i] * gain * 1.2) / 1.2;
  return out;
}
function wav(samples) {
  const n = samples.length, b = new ArrayBuffer(44 + n * 2), v = new DataView(b);
  const w = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
  w(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); w(8, 'WAVE'); w(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, SR, true); v.setUint32(28, SR * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, n * 2, true);
  for (let i = 0; i < n; i++) v.setInt16(44 + i * 2, clamp(Math.round(samples[i] * 32767), -32768, 32767), true);
  return new Uint8Array(b);
}

SF.Sfx = { SR, make, events, mixTrack, wav, types: Object.keys(MAKERS) };
})(typeof window !== 'undefined' ? window : globalThis);
