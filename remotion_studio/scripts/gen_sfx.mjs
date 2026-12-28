import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const outDir = path.resolve(__dirname, "..", "public", "sfx");
fs.mkdirSync(outDir, { recursive: true });
const SR = 44100;

function writeWav(filePath, samples) {
  const pcm = Buffer.alloc(samples.length * 2);
  for (let i = 0; i < samples.length; i++) {
    const v = Math.max(-1, Math.min(1, samples[i]));
    pcm.writeInt16LE(Math.round(v * 32767), i * 2);
  }
  const header = Buffer.alloc(44);
  header.write("RIFF", 0);
  header.writeUInt32LE(36 + pcm.length, 4);
  header.write("WAVE", 8);
  header.write("fmt ", 12);
  header.writeUInt32LE(16, 16);
  header.writeUInt16LE(1, 20);
  header.writeUInt16LE(1, 22);
  header.writeUInt32LE(SR, 24);
  header.writeUInt32LE(SR * 2, 28);
  header.writeUInt16LE(2, 32);
  header.writeUInt16LE(16, 34);
  header.write("data", 36);
  header.writeUInt32LE(pcm.length, 40);
  fs.writeFileSync(filePath, Buffer.concat([header, pcm]));
}

// 1. Pop SFX
{
  const dur = 0.14;
  const n = Math.floor(SR * dur);
  const s = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const t = i / SR;
    const freq = 320 + 520 * Math.exp(-t * 35);
    const env = Math.sin(Math.PI * Math.min(1, t / 0.015)) * Math.exp(-t * 28);
    s[i] = Math.sin(2 * Math.PI * freq * t) * env * 0.65;
  }
  writeWav(path.join(outDir, "pop.wav"), s);
}

// 2. Whoosh SFX
{
  const dur = 0.34;
  const n = Math.floor(SR * dur);
  const s = new Float32Array(n);
  let lp = 0;
  let seed = 1337;
  for (let i = 0; i < n; i++) {
    const t = i / SR;
    const u = t / dur;
    const env = Math.sin(Math.PI * u) * Math.sin(Math.PI * u);
    const cutoff = 0.02 + 0.18 * Math.sin(Math.PI * u);
    seed = (seed * 1664525 + 1013904223) >>> 0;
    const noise = (seed / 0xffffffff) * 2 - 1;
    lp += cutoff * (noise - lp);
    s[i] = lp * env * 0.7;
  }
  writeWav(path.join(outDir, "whoosh.wav"), s);
}

// 3. Tick SFX
{
  const dur = 0.045;
  const n = Math.floor(SR * dur);
  const s = new Float32Array(n);
  let seed = 4242;
  for (let i = 0; i < n; i++) {
    const t = i / SR;
    const env = Math.exp(-t * 115);
    seed = (seed * 1664525 + 1013904223) >>> 0;
    const noise = (seed / 0xffffffff) * 2 - 1;
    s[i] = (Math.sin(2 * Math.PI * 1650 * t) * 0.55 + noise * 0.22) * env * 0.5;
  }
  writeWav(path.join(outDir, "tick.wav"), s);
}

// 4. Chime SFX
{
  const dur = 0.45;
  const n = Math.floor(SR * dur);
  const s = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const t = i / SR;
    const env1 = Math.exp(-t * 10);
    const env2 = t > 0.09 ? Math.exp(-(t - 0.09) * 9) : 0;
    s[i] = Math.sin(2 * Math.PI * 880 * t) * env1 * 0.38 + Math.sin(2 * Math.PI * 1318.5 * t) * env2 * 0.44;
  }
  writeWav(path.join(outDir, "chime.wav"), s);
}

// 5. Bass Hit SFX
{
  const dur = 0.36;
  const n = Math.floor(SR * dur);
  const s = new Float32Array(n);
  let seed = 9001;
  for (let i = 0; i < n; i++) {
    const t = i / SR;
    const freq = 48 + 115 * Math.exp(-t * 24);
    const env = Math.min(1, t / 0.004) * Math.exp(-t * 9.5);
    seed = (seed * 1664525 + 1013904223) >>> 0;
    const noise = (seed / 0xffffffff) * 2 - 1;
    const transient = noise * Math.exp(-t * 90) * 0.22;
    s[i] = (Math.sin(2 * Math.PI * freq * t) * 0.85 + transient) * env * 0.78;
  }
  writeWav(path.join(outDir, "bass_hit.wav"), s);
}

console.log("Generated deterministic SFX kit in", outDir);
