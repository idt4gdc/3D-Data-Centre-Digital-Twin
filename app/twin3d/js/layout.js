// Salon yerleşimi: NetBox rack alanlarından fiziksel kutular.
// Çerçeve (cooling_cfd/make_bitnet_case2.py ile aynı): x doğu, y kuzey, z yukarı, metre.
// x_m kabinin batı (sol) kenarıdır: CFD'de K1 = x 0.3..0.9, K2 = 0.9..1.5. y_m sıranın orta çizgisi, z_m döşeme kotu.
import { cf } from './netbox.js';

// Ölçüler cooling_cfd/make_bitnet_case2.py'den: sıra derinliği 1.1..2.3 (1,2 m), birim yüksekliği 2,0 m.
export const RACK = { w: 0.6, d: 1.2, h: 2.0 };
export const COOLER = { w: 0.3, d: 1.2, h: 1.99 };
// Yükseltilmiş döşemeli oda (iDT4GDC oda verisi): x −1,6..4,6, y 0..3,27, döşemeden tavana 2,6 m
export const ROOM = { x0: -1.6, x1: 4.6, y0: 0, y1: 3.27, h: 2.6 };
// Bina (ofis ve dışarıdaki chiller dahil) kamera için
export const SITEBOX = { x0: -1.72, x1: 4.72, y0: -2.92, y1: 4.9 };
const EPS = 0.002;

export function buildLayout(racks) {
  const placed = racks.map((r, i) => {
    let x = cf(r, 'x_m'), y = cf(r, 'y_m');
    const fallback = x == null || y == null;
    if (fallback) { x = 10 + (i % 8) * 0.6; y = Math.floor(i / 8) * 2.4; }
    return {
      rack: r, name: r.name, fallback,
      x0: x, x1: x + RACK.w, cx: x + RACK.w / 2, cy: y,
      z: cf(r, 'z_m') ?? 0, yaw: cf(r, 'yaw_deg') ?? 0, uh: r.u_height || 42,
    };
  });

  // Sıralar: aynı y_m ve yöndeki rack'ler
  const rowMap = new Map();
  for (const p of placed) {
    const k = `${p.cy.toFixed(3)}|${p.yaw}`;
    if (!rowMap.has(k)) rowMap.set(k, { y: p.cy, yaw: p.yaw, z: p.z, racks: [] });
    rowMap.get(k).racks.push(p);
  }
  const rows = [...rowMap.values()].sort((a, b) => a.y - b.y);
  rows.forEach((row) => row.racks.sort((a, b) => a.x0 - b.x0));

  // InRow soğutucular: sıra başı, sıra sonu ve sıra içindeki ~0,3 m boşluklar (CFD: C1 K1 K2 C2 K3 K4 C3)
  const coolers = [];
  rows.forEach((row) => {
    const rs = row.racks;
    if (!rs.length) return;
    const add = (x0) => coolers.push({ x0, x1: x0 + COOLER.w, cx: x0 + COOLER.w / 2, cy: row.y, z: row.z, yaw: row.yaw, row });
    add(rs[0].x0 - COOLER.w);
    for (let i = 0; i + 1 < rs.length; i++) {
      const gap = rs[i + 1].x0 - rs[i].x1;
      if (gap >= COOLER.w - 0.01 && gap < 2 * COOLER.w - 0.01) add(rs[i].x1);
    }
    add(rs[rs.length - 1].x1);
  });
  coolers.forEach((c, i) => { c.name = `IRC-C${i + 1}`; });

  // Çakışma kontrolü (eksenle hizalı ayak izleri; yaw 0/180 için tam)
  const boxes = [
    ...placed.map((p) => ({ n: p.name, ...foot(p.cx, p.cy, RACK.w, RACK.d, p.yaw) })),
    ...coolers.map((c) => ({ n: c.name, ...foot(c.cx, c.cy, COOLER.w, COOLER.d, c.yaw) })),
  ];
  const overlaps = [];
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], b = boxes[j];
      if (a.x0 < b.x1 - EPS && b.x0 < a.x1 - EPS && a.y0 < b.y1 - EPS && b.y0 < a.y1 - EPS) overlaps.push(`${a.n}↔${b.n}`);
    }
  }

  const all = boxes;
  const bounds = {
    x0: Math.min(...all.map((b) => b.x0)), x1: Math.max(...all.map((b) => b.x1)),
    y0: Math.min(...all.map((b) => b.y0)), y1: Math.max(...all.map((b) => b.y1)),
    z: median(placed.map((p) => p.z)),
  };
  return { placed, rows, coolers, overlaps, bounds };
}

function foot(cx, cy, w, d, yaw) {
  const a = (yaw * Math.PI) / 180, c = Math.abs(Math.cos(a)), s = Math.abs(Math.sin(a));
  const hw = (w * c + d * s) / 2, hd = (w * s + d * c) / 2;
  return { x0: cx - hw, x1: cx + hw, y0: cy - hd, y1: cy + hd };
}
function median(a) { const s = [...a].sort((x, y) => x - y); return s.length ? s[s.length >> 1] : 0; }

/** Rack önü hangi yöne bakıyor (NetBox y ekseninde): yaw 0 → güney (−y). */
export function frontDirY(yaw) { return -Math.cos((yaw * Math.PI) / 180); }
