#!/usr/bin/env node
/* Render Star Fleet replay frames without a browser, using the same core.js / render.js as the web viewer.
 * Needs:  npm install @napi-rs/canvas   (in this folder or NODE_PATH)
 * Usage:
 *   node tools/render.js shot  <replay> <out.png> <tau> [endTime] [--intro a --introT t] [--tps 4] [--scale 1]
 *   node tools/render.js video <replay> <out.mp4> [--fps 60] [--tps 4] [--scale 1] [--sound 1|0]   (needs ffmpeg)
 *   node tools/render.js check <replay...>   (parse + model + stats consistency only)
 */
const fs = require('fs'), path = require('path');
const SF = require(path.join(__dirname, '..', 'src', 'core.js'));
require(path.join(__dirname, '..', 'src', 'render.js'));
try { require(path.join(__dirname, '..', 'src', 'sfx.js')); } catch (e) { /* sound optional */ }
let canvasLib;
function lib() {
  if (!canvasLib) {
    canvasLib = require('@napi-rs/canvas');
    for (const f of ['/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc']) if (fs.existsSync(f)) canvasLib.GlobalFonts.registerFromPath(f);
    for (const w of ['Light', 'Regular', 'Medium', 'SemiBold', 'Bold', 'ExtraBold', 'Black']) {
      const f = '/usr/share/fonts/opentype/inter/Inter-' + w + '.otf'; if (fs.existsSync(f)) canvasLib.GlobalFonts.registerFromPath(f);
    }
  }
  return canvasLib;
}
function args() {
  const a = process.argv.slice(2), o = { _: [] };
  for (let i = 0; i < a.length; i++) { if (a[i].startsWith('--')) o[a[i].slice(2)] = a[++i]; else o._.push(a[i]); }
  return o;
}
async function load(file, forceJS) {
  const u8 = new Uint8Array(fs.readFileSync(file)), t0 = Date.now();
  const { text, method } = await SF.bytesToText(u8, { forceJS });
  const m = SF.buildModel(SF.parseReplay(text));
  return { m, method, ms: Date.now() - t0 };
}
async function main() {
  const o = args(), cmd = o._[0];
  if (cmd === 'check') {
    for (const f of o._.slice(1)) {
      const { m, method, ms } = await load(f, !!o.js);
      console.log(path.basename(f), method, ms + 'ms', 'mode', m.mode, 'P', m.P, 'T', m.T, 'fleets', m.fleets.length, 'battles', m.battles.length, 'end', m.end.kind, m.end.winner, '|', m.end.reason, '| warnings', JSON.stringify(m.warnings));
    }
    return;
  }
  const { createCanvas } = lib();
  const file = o._[1], out = o._[2];
  const { m } = await load(file);
  const S = +(o.scale || 1);
  const r = new SF.Renderer(m, { makeCanvas: (w, h) => createCanvas(Math.max(1, w | 0), Math.max(1, h | 0)), scale: S });
  const cv = createCanvas(SF.W * S, SF.H * S), ctx = cv.getContext('2d');
  const tps = o.tps ? +o.tps : SF.defaultTps(m);
  const base = { reveal: true, recording: true, tps };
  if (cmd === 'shot') {
    const tau = +o._[3], endTime = o._[4] != null ? +o._[4] : -1;
    const t0 = Date.now();
    r.render(ctx, Object.assign({}, base, { tau, endTime, intro: o.intro != null ? +o.intro : 0, introT: +(o.introT || 2), reveal: o.reveal !== '0', recording: o.rec !== '0' }));
    const ms = Date.now() - t0;
    fs.writeFileSync(out, await cv.encode('png'));
    console.log('wrote', out, 'render ms', ms);
  } else if (cmd === 'video') {
    const fps = +(o.fps || 60);
    const tl = SF.recordTimeline(m, { tps });
    const n = Math.ceil(tl.total * fps);
    const { spawn } = require('child_process');
    const sound = o.sound !== '0' && SF.Sfx, vout = sound ? out.replace(/(\.\w+)?$/, '.noaudio$1') : out;
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${SF.W * S}x${SF.H * S}`, '-r', String(fps), '-i', '-',
      '-c:v', 'libx264', '-preset', o.preset || 'medium', '-crf', o.crf || '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', vout], { stdio: ['pipe', 'inherit', 'inherit'] });
    const t0 = Date.now();
    for (let f = 0; f < n; f++) {
      const st = tl.at(f / fps);
      r.render(ctx, Object.assign({}, base, st));
      const img = ctx.getImageData(0, 0, SF.W * S, SF.H * S);
      if (!ff.stdin.write(Buffer.from(img.data.buffer))) await new Promise(res => ff.stdin.once('drain', res));
      if (f % 600 === 0) console.error('frame', f, '/', n, ((Date.now() - t0) / 1000).toFixed(1) + 's');
    }
    ff.stdin.end();
    await new Promise(res => ff.on('close', res));
    if (sound) {
      const wavPath = out.replace(/(\.\w+)?$/, '.sfx.wav');
      fs.writeFileSync(wavPath, SF.Sfx.wav(SF.Sfx.mixTrack(m, tl, fps, n)));
      const mux = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-i', vout, '-i', wavPath, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out], { stdio: 'inherit' });
      const code = await new Promise(res => mux.on('close', res));
      if (code !== 0) throw new Error('ffmpeg mux failed');
      fs.unlinkSync(vout); fs.unlinkSync(wavPath);
    }
    console.log('wrote', out, n, 'frames', tl.total.toFixed(1) + 's', 'in', ((Date.now() - t0) / 1000).toFixed(1) + 's');
  }
}
main().catch(e => { console.error(e); process.exit(1); });
