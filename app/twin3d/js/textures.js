// Prosedürel dokular (canvas). Harici görsel yok.
import * as THREE from 'three';

const PX = 2000; // piksel / metre (ön paneller)
let maxAniso = 4;
export function setAniso(n) { maxAniso = n; }

function cnv(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }
function tex(c, color = true) {
  const t = new THREE.CanvasTexture(c);
  if (color) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = maxAniso;
  return t;
}
// Tekrarlanabilir rastgele
function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

/** Sunucu/anahtar ön paneli: renk (açık gri, rol rengiyle çarpılır) + LED ışıma haritası. */
export function deviceFront(du, kind) {
  const W = 964, H = Math.max(40, Math.round(du * 0.04445 * PX));
  const c = cnv(W, H), g = c.getContext('2d');
  const l = cnv(W, H), e = l.getContext('2d');
  const r = rng(du * 97 + kind.length * 13);
  e.fillStyle = '#000'; e.fillRect(0, 0, W, H);

  g.fillStyle = '#c7ccd1'; g.fillRect(0, 0, W, H);
  // Montaj kulakları
  g.fillStyle = '#8f969d'; g.fillRect(0, 0, 44, H); g.fillRect(W - 44, 0, 44, H);
  g.fillStyle = '#6d747b';
  for (const x of [14, W - 30]) { g.beginPath(); g.arc(x + 8, H / 2, 6, 0, 7); g.fill(); }
  // Üst/alt kenar gölgesi
  g.fillStyle = 'rgba(0,0,0,0.25)'; g.fillRect(0, 0, W, 3); g.fillRect(0, H - 3, W, 3);

  const x0 = 60, x1 = W - 60;
  if (kind === 'switch') {
    const rowsN = du >= 2 ? 4 : 2, cols = 24;
    const pw = (x1 - x0 - 140) / cols, ph = Math.min(26, (H - 16) / rowsN - 6);
    for (let rr = 0; rr < rowsN; rr++) {
      for (let k = 0; k < cols; k++) {
        const px = x0 + k * pw + Math.floor(k / 6) * 4, py = 8 + rr * ((H - 16) / rowsN) + 4;
        g.fillStyle = '#23272b'; g.fillRect(px, py, pw - 5, ph);
        g.fillStyle = '#0e1012'; g.fillRect(px + 3, py + 3, pw - 11, ph - 8);
        if (r() < 0.7) { e.fillStyle = r() < 0.85 ? '#35ff6a' : '#ffb020'; e.fillRect(px + 2, py - 3, 5, 3); }
      }
    }
    // Uplink portları
    g.fillStyle = '#23272b';
    for (let k = 0; k < 4; k++) g.fillRect(x1 - 130 + (k % 2) * 62, 10 + Math.floor(k / 2) * (H / 2), 54, H / 2 - 18);
  } else {
    // Disk yuvaları
    const rowsN = du === 1 ? 1 : Math.min(du, 3);
    const cols = du === 1 ? 10 : 12;
    const bayW = (x1 - x0 - 150) / cols, bayH = (H - 14) / rowsN - 6;
    for (let rr = 0; rr < rowsN; rr++) {
      for (let k = 0; k < cols; k++) {
        const bx = x0 + k * bayW, by = 8 + rr * (bayH + 6);
        g.fillStyle = '#353b41'; g.fillRect(bx, by, bayW - 4, bayH);
        g.fillStyle = '#4b535a'; g.fillRect(bx + 3, by + 3, bayW - 10, Math.max(4, bayH * 0.18));
        g.fillStyle = '#2a2f34';
        for (let v = by + bayH * 0.35; v < by + bayH - 4; v += 6) g.fillRect(bx + 4, v, bayW - 12, 2);
        if (r() < 0.92) { e.fillStyle = r() < 0.9 ? '#2bff62' : '#ffb020'; e.fillRect(bx + bayW - 14, by + bayH - 9, 6, 4); }
      }
    }
    // Havalandırma ızgarası
    g.fillStyle = '#2b3035';
    for (let vx = x1 - 140; vx < x1 - 30; vx += 9) for (let vy = 10; vy < H - 10; vy += 9) g.fillRect(vx, vy, 5, 5);
  }
  // Güç düğmesi ve durum LED'i
  e.fillStyle = '#4aa8ff'; e.beginPath(); e.arc(W - 22, H - 12, 4, 0, 7); e.fill();
  e.fillStyle = '#35ff6a'; e.beginPath(); e.arc(22, H - 12, 3.5, 0, 7); e.fill();
  return { map: tex(c), emissive: tex(l) };
}

/** InRow soğutucu ön ızgarası ve ekranı. */
export function coolerFront() {
  const W = 300, H = 1990, c = cnv(W, H), g = c.getContext('2d');
  const l = cnv(W, H), e = l.getContext('2d');
  e.fillStyle = '#000'; e.fillRect(0, 0, W, H);
  g.fillStyle = '#2c3135'; g.fillRect(0, 0, W, H);
  g.fillStyle = '#15181b';
  for (let y = 40; y < H - 40; y += 8) for (let x = 20; x < W - 20; x += 8) g.fillRect(x, y, 5, 5);
  g.fillStyle = '#1b1f23'; g.fillRect(70, 380, 160, 110);
  e.fillStyle = '#58c8ff'; e.fillRect(80, 392, 140, 70);
  g.fillStyle = '#1e2226'; g.fillRect(0, 0, W, 30); g.fillRect(0, H - 60, W, 60);
  return { map: tex(c), emissive: tex(l) };
}

/** Delikli kapı alfa haritası: beyaz = sac, siyah = delik. Tekrarlanır. */
export function perforation() {
  const S = 64, c = cnv(S, S), g = c.getContext('2d');
  g.fillStyle = '#fff'; g.fillRect(0, 0, S, S);
  g.fillStyle = '#000';
  for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) {
    g.beginPath(); g.arc(x * 16 + 8 + (y % 2) * 8, y * 16 + 8, 6.2, 0, 7); g.fill();
  }
  const t = tex(c, false); t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}

/** Yükseltilmiş döşeme karosu (0,6 m). perforated: soğuk koridor delikli karosu. */
export function floorTile(perforated) {
  const S = 256, c = cnv(S, S), g = c.getContext('2d');
  const r = rng(perforated ? 7 : 3);
  g.fillStyle = perforated ? '#a9afb3' : '#c3c7c9'; g.fillRect(0, 0, S, S);
  for (let i = 0; i < 1600; i++) { g.fillStyle = `rgba(0,0,0,${r() * 0.05})`; g.fillRect(r() * S, r() * S, 2, 2); }
  if (perforated) {
    g.fillStyle = '#4a5054';
    for (let y = 22; y < S - 16; y += 12) for (let x = 22; x < S - 16; x += 12) g.fillRect(x, y, 6, 6);
  }
  g.strokeStyle = '#8b9195'; g.lineWidth = 3; g.strokeRect(1.5, 1.5, S - 3, S - 3);
  const t = tex(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}

/** Tavan karosu. */
export function ceilingTile() {
  const S = 128, c = cnv(S, S), g = c.getContext('2d');
  g.fillStyle = '#e4e6e6'; g.fillRect(0, 0, S, S);
  g.strokeStyle = '#b5b9ba'; g.lineWidth = 2; g.strokeRect(1, 1, S - 2, S - 2);
  const t = tex(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}

/** Rack isim plakası. */
export function namePlate(text) {
  const c = cnv(256, 64), g = c.getContext('2d');
  g.fillStyle = '#f2f3f1'; g.fillRect(0, 0, 256, 64);
  g.fillStyle = '#111'; g.font = '600 40px "IBM Plex Mono", Consolas, monospace';
  g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(text, 128, 34);
  return tex(c);
}

/* ---------- Altyapı ve masa nesneleri ---------- */

/** APC Symmetra PX ön yüzü (0,8 × 1,9 m): üstte ekran, ortada güç modülleri, altta pil/zekâ modülleri. */
export function upsFront() {
  const W = 800, H = 1900, c = cnv(W, H), g = c.getContext('2d');
  const l = cnv(W, H), e = l.getContext('2d');
  e.fillStyle = '#000'; e.fillRect(0, 0, W, H);
  g.fillStyle = '#16181b'; g.fillRect(0, 0, W, H);
  g.fillStyle = '#202327'; g.fillRect(30, 30, W - 60, H - 60);
  // Ekran ve logo bandı
  g.fillStyle = '#0b0c0e'; g.fillRect(250, 90, 300, 150);
  e.fillStyle = '#3fb5ff'; e.fillRect(265, 105, 270, 95);
  e.fillStyle = '#2bff62'; for (let i = 0; i < 3; i++) { e.beginPath(); e.arc(290 + i * 40, 222, 7, 0, 7); e.fill(); }
  g.fillStyle = '#c8102e'; g.fillRect(60, 110, 120, 34);
  g.fillStyle = '#e9ecef'; g.font = '600 26px "IBM Plex Sans", sans-serif'; g.fillText('Symmetra PX', 590, 140);
  // Güç modülleri: 4 adet, 3 etkin + 1 yedek
  for (let i = 0; i < 4; i++) {
    const y = 320 + i * 190;
    g.fillStyle = '#2c3035'; g.fillRect(60, y, W - 120, 170);
    g.fillStyle = '#1a1c1f';
    for (let vx = 90; vx < W - 220; vx += 14) g.fillRect(vx, y + 20, 8, 130);
    g.fillStyle = '#9aa0a6'; g.fillRect(W - 200, y + 60, 110, 22);
    e.fillStyle = i < 3 ? '#2bff62' : '#ffb020'; e.beginPath(); e.arc(W - 110, y + 125, 9, 0, 7); e.fill();
  }
  // Pil ve zekâ modülleri
  for (let r = 0; r < 4; r++) for (let k = 0; k < 2; k++) {
    const x = 60 + k * ((W - 120) / 2), y = 1110 + r * 170;
    g.fillStyle = '#25282c'; g.fillRect(x + 6, y, (W - 120) / 2 - 12, 150);
    g.fillStyle = '#3a3f45'; g.fillRect(x + 40, y + 60, (W - 120) / 2 - 92, 26);
    e.fillStyle = '#2bff62'; e.fillRect(x + 20, y + 20, 10, 10);
  }
  return { map: tex(c), emissive: tex(l) };
}

/** Akü kabini ön yüzü (0,8 × 1,9 m): çekmeceli pil modülleri. */
export function batteryFront() {
  const W = 800, H = 1900, c = cnv(W, H), g = c.getContext('2d');
  const l = cnv(W, H), e = l.getContext('2d');
  e.fillStyle = '#000'; e.fillRect(0, 0, W, H);
  g.fillStyle = '#16181b'; g.fillRect(0, 0, W, H);
  g.fillStyle = '#c8102e'; g.fillRect(60, 60, 120, 34);
  for (let r = 0; r < 10; r++) for (let k = 0; k < 4; k++) {
    const x = 50 + k * 175, y = 140 + r * 168;
    g.fillStyle = '#272b30'; g.fillRect(x, y, 160, 150);
    g.fillStyle = '#3c4248'; g.fillRect(x + 30, y + 110, 100, 18);
    g.fillStyle = '#1d2024'; for (let v = y + 15; v < y + 95; v += 10) g.fillRect(x + 12, v, 136, 5);
    e.fillStyle = '#2bff62'; e.fillRect(x + 140, y + 10, 8, 8);
  }
  return { map: tex(c), emissive: tex(l) };
}

/** Hava soğutmalı chiller yan yüzü: kondenser serpantin ızgarası. */
export function chillerSide() {
  const W = 512, H = 512, c = cnv(W, H), g = c.getContext('2d');
  g.fillStyle = '#d5dad8'; g.fillRect(0, 0, W, H);
  g.fillStyle = '#9aa29f'; g.fillRect(30, 40, W - 60, H - 140);
  g.fillStyle = '#7d8582'; for (let x = 34; x < W - 30; x += 6) g.fillRect(x, 44, 2, H - 148);
  g.fillStyle = '#b9bfbc'; g.fillRect(0, H - 90, W, 90);
  g.strokeStyle = '#8b9390'; g.lineWidth = 4; g.strokeRect(30, 40, W - 60, H - 140);
  return tex(c);
}

/** Chiller üst fan ızgarası. */
export function fanTop() {
  const S = 256, c = cnv(S, S), g = c.getContext('2d');
  g.fillStyle = '#c9cecc'; g.fillRect(0, 0, S, S);
  g.fillStyle = '#1b1e21'; g.beginPath(); g.arc(S / 2, S / 2, 118, 0, 7); g.fill();
  g.fillStyle = '#3a3f43';
  for (let i = 0; i < 5; i++) {
    g.save(); g.translate(S / 2, S / 2); g.rotate((i * 2 * Math.PI) / 5);
    g.beginPath(); g.ellipse(0, -55, 18, 50, 0.35, 0, 7); g.fill(); g.restore();
  }
  g.strokeStyle = '#6b7270'; g.lineWidth = 3;
  for (let r = 20; r < 118; r += 14) { g.beginPath(); g.arc(S / 2, S / 2, r, 0, 7); g.stroke(); }
  g.fillStyle = '#555c60'; g.beginPath(); g.arc(S / 2, S / 2, 16, 0, 7); g.fill();
  return tex(c);
}

/** Dizüstü ekranı: FPGA geliştirme görünümü (ışıyan doku). */
export function laptopScreen() {
  const W = 640, H = 420, c = cnv(W, H), g = c.getContext('2d');
  g.fillStyle = '#10161c'; g.fillRect(0, 0, W, H);
  g.fillStyle = '#1d2a36'; g.fillRect(0, 0, W, 26);
  g.fillStyle = '#9fb3c8'; g.font = '14px Consolas, monospace'; g.fillText('kv260 · vitis — synthesis', 12, 18);
  g.fillStyle = '#16212b'; g.fillRect(0, 26, 250, H - 26);
  const blocks = [['Zynq MPSoC', '#2c6db5'], ['AXI DMA', '#3f9488'], ['DPU', '#c08a2e'], ['BRAM', '#66778a']];
  blocks.forEach(([n, col], i) => {
    g.fillStyle = col; g.fillRect(20 + (i % 2) * 115, 50 + Math.floor(i / 2) * 90, 100, 60);
    g.fillStyle = '#fff'; g.font = '12px Consolas, monospace'; g.fillText(n, 26 + (i % 2) * 115, 84 + Math.floor(i / 2) * 90);
  });
  const lines = ['$ make synth TARGET=kv260', 'INFO: synthesizing module top', 'INFO: LUT 41.2%  FF 28.7%  BRAM 63%', 'INFO: timing met (WNS 0.214 ns)', '$ xmutil loadapp bitnet-infer', 'Accelerator loaded to slot 0', '$ ./bench --batch 32', 'done'];
  g.font = '13px Consolas, monospace';
  lines.forEach((s, i) => { g.fillStyle = s.startsWith('$') ? '#5ee0cf' : '#c9d4dc'; g.fillText(s, 266, 52 + i * 22); });
  g.fillStyle = '#5ee0cf'; g.fillRect(266, 52 + lines.length * 22 - 10, 8, 14);
  return tex(c);
}

/** Klavye üst yüzü. */
export function keyboard() {
  const W = 512, H = 360, c = cnv(W, H), g = c.getContext('2d');
  g.fillStyle = '#2a2e33'; g.fillRect(0, 0, W, H);
  g.fillStyle = '#15181b';
  for (let rI = 0; rI < 5; rI++) for (let k = 0; k < 14; k++) g.fillRect(28 + k * 33, 24 + rI * 34, 28, 28);
  g.fillRect(140, 196, 230, 28);
  g.fillStyle = '#33383e'; g.fillRect(186, 250, 140, 90);
  return tex(c);
}

/** KV260 taşıyıcı kart üst yüzü (PCB). */
export function pcb() {
  const W = 512, H = 440, c = cnv(W, H), g = c.getContext('2d');
  const r = rng(5);
  g.fillStyle = '#123a26'; g.fillRect(0, 0, W, H);
  g.strokeStyle = '#1d5a3a'; g.lineWidth = 2;
  for (let i = 0; i < 60; i++) {
    const x = r() * W, y = r() * H;
    g.beginPath(); g.moveTo(x, y); g.lineTo(x + (r() - 0.5) * 160, y); g.lineTo(x + (r() - 0.5) * 160, y + (r() - 0.5) * 120); g.stroke();
  }
  const con = [[0, 40, 60, 70, '#b9bfc4'], [0, 130, 70, 60, '#b9bfc4'], [0, 210, 70, 60, '#b9bfc4'], [0, 300, 60, 46, '#2a2e33'], [440, 40, 72, 60, '#2a2e33'], [440, 360, 72, 50, '#e6e6e6']];
  con.forEach(([x, y, w, h, col]) => { g.fillStyle = col; g.fillRect(x, y, w, h); });
  g.fillStyle = '#d8c690'; for (let i = 0; i < 40; i++) g.fillRect(150 + i * 7, H - 20, 4, 14);
  g.fillStyle = '#f2f2f2'; g.font = '600 18px "IBM Plex Sans", sans-serif'; g.fillText('KV260', 380, 420);
  return tex(c);
}

/** Ofis halısı. */
export function carpet() {
  const S = 256, c = cnv(S, S), g = c.getContext('2d');
  const r = rng(21);
  g.fillStyle = '#3c4650'; g.fillRect(0, 0, S, S);
  for (let i = 0; i < 5000; i++) { g.fillStyle = r() < 0.5 ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.06)'; g.fillRect(r() * S, r() * S, 2, 2); }
  const t = tex(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}

/** Dış zemin. */
export function ground() {
  const S = 256, c = cnv(S, S), g = c.getContext('2d');
  const r = rng(31);
  g.fillStyle = '#3a3d3f'; g.fillRect(0, 0, S, S);
  for (let i = 0; i < 6000; i++) { g.fillStyle = r() < 0.5 ? 'rgba(255,255,255,0.07)' : 'rgba(0,0,0,0.08)'; g.fillRect(r() * S, r() * S, 2, 2); }
  const t = tex(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}
