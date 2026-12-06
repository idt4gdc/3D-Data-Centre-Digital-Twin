// Ofis duvar monitörü (75"): ofisin doğu duvarında, Bitnet logosunun tam karşısında, masaya bakar.
// Odanın genel durumunu gösterir: canlı oda durumu (rack yerleşimi), güç ve alarmlar.
// Sayılar üst bantla aynı özetten gelir (app.js roomSummary); burada hesap yapılmaz, yalnızca çizilir.
import * as THREE from 'three';

const V = (x, y, z) => new THREE.Vector3(x, z, -y);
const W = 1920, H = 1080;                 // ekran çözünürlüğü (16:9)
const FONT = '"IBM Plex Mono", ui-monospace, Consolas, monospace';
const C = {
  bg: '#0b1116', panel: '#121a21', rule: '#24313b', text: '#e6edf1', dim: '#8796a0', faint: '#566570',
  on: '#2fbf5b', off: '#5d6870', fault: '#ff3b30', faultDim: '#5a1a17', track: '#1c2730', fill: '#4aa3df',
  high: '#f46d43', elev: '#fdc56b', norm: '#66bd63',
};
const hhmmss = (d) => d.toLocaleTimeString('en-GB', { hour12: false, timeZone: 'Europe/Istanbul' });
const kw = (w) => (w / 1000).toFixed(1);

/**
 * Monitörü sahneye ekler. pos: ekran merkezi (NetBox çerçevesi, m), duvar yüzeyi x = wallX, ekran batıya bakar.
 * Döner: { group, pick, update(summary), tick() }
 */
export function buildMonitor(scene, { wallX, y, z, screenW = 1.66 }) {
  const screenH = screenW * 9 / 16, bez = 0.014, depth = 0.045, gap = 0.012;
  const group = new THREE.Group();
  group.position.copy(V(wallX - gap - depth / 2, y, z));
  group.rotation.y = -Math.PI / 2;           // ön yüz −x (batı, ofisin içi)
  scene.add(group);

  const body = new THREE.Mesh(new THREE.BoxGeometry(screenW + 2 * bez, screenH + 2 * bez, depth),
    new THREE.MeshStandardMaterial({ color: 0x111316, roughness: 0.35, metalness: 0.5 }));
  body.castShadow = true;
  group.add(body);

  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  const g = canvas.getContext('2d');
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(screenW, screenH),
    new THREE.MeshBasicMaterial({ map: tex, toneMapped: false }));
  screen.position.z = depth / 2 + 0.0008;
  group.add(screen);
  // Ekranın duvara ve halıya hafif yansıması
  const glow = new THREE.PointLight(0x9cc8ff, 0.35, 2.2, 2);
  glow.position.set(0, 0, 0.5); group.add(glow);

  let data = null, page = 0, pageAt = 0;
  const pick = [body, screen];

  /* ---------- Çizim yardımcıları ---------- */
  const font = (px, wt = 500) => { g.font = `${wt} ${px}px ${FONT}`; };
  /** Metni verilen genişliğe sığana kadar küçültür (kesmez, üç nokta koymaz). */
  function fit(text, x, yb, maxW, px, wt = 500, color = C.text, align = 'left') {
    let s = px;
    font(s, wt);
    while (s > 10 && g.measureText(text).width > maxW) { s -= 1; font(s, wt); }
    g.fillStyle = color; g.textAlign = align; g.fillText(text, x, yb); g.textAlign = 'left';
    return s;
  }
  const cap = (text, x, yb, maxW) => fit(text, x, yb, maxW, 24, 600, C.dim);
  const rect = (x, yy, w, h, color) => { g.fillStyle = color; g.fillRect(x, yy, w, h); };

  function draw(now) {
    rect(0, 0, W, H, C.bg);
    const blink = Math.floor(now / 550) % 2 === 0;

    /* Başlık */
    fit('BITNET ROOM', 56, 92, 700, 50, 600);
    const t = new Date();
    fit(hhmmss(t), W - 56, 92, 300, 50, 600, C.text, 'right');
    fit('TR · UTC+3', W - 380, 92, 200, 22, 500, C.dim, 'right');
    if (data && data.syncedAt) fit(`NetBox sync ${hhmmss(data.syncedAt)}`, W - 610, 92, 300, 22, 500, C.dim, 'right');
    rect(56, 128, W - 112, 2, C.rule);
    if (!data) { fit('Connecting to NetBox', W / 2, H / 2, 900, 40, 500, C.dim, 'center'); return; }

    const top = 168, bottom = 1032;
    const cols = [{ x: 56, w: 640 }, { x: 760, w: 560 }, { x: 1384, w: 480 }];
    cols.forEach((c, i) => { if (i) rect(c.x - 32, top, 2, bottom - top, C.rule); });

    drawStatus(cols[0], top, bottom, blink);
    drawPower(cols[1], top, bottom);
    drawAlarms(cols[2], top, bottom, blink, now);
  }

  /* ---------- 1. Oda durumu: sayaçlar + K1–K4 yerleşimi ---------- */
  function drawStatus({ x, w }, top, bottom, blink) {
    const d = data;
    cap(`ROOM STATUS · ${d.total} devices`, x, top + 24, w);
    const cw = w / 3;
    const counter = (i, n, label, color, sub) => {
      const cx = x + i * cw;
      const s = fit(String(n), cx, top + 112, cw - 70, 72, 600, color);
      if (sub) { font(s, 600); const nw = g.measureText(String(n)).width; fit(sub, cx + nw + 8, top + 112, cw - nw - 16, 30, 500, C.dim); }
      fit(label, cx, top + 150, cw - 12, 24, 600, C.dim);
    };
    counter(0, d.online, 'ONLINE', C.on, `/ ${d.total}`);
    counter(1, d.offs.length, 'OFFLINE', d.offs.length ? '#aab4ba' : C.faint);
    counter(2, d.faults.length, 'OUT OF SERVICE', d.faults.length ? (blink ? C.fault : C.faultDim) : C.faint);

    // Rack yerleşimi: her rack bir sütun, cihazlar U konumunda durum rengiyle
    const n = d.racks.length, gapX = 26, rw = (w - gapX * (n - 1)) / n;
    const ry0 = top + 196, ry1 = bottom - 46;
    d.racks.forEach((r, i) => {
      const rx = x + i * (rw + gapX), uh = r.uh || 42, uPx = (ry1 - ry0) / uh;
      rect(rx, ry0, rw, ry1 - ry0, C.panel);
      g.strokeStyle = C.rule; g.lineWidth = 2; g.strokeRect(rx + 1, ry0 + 1, rw - 2, ry1 - ry0 - 2);
      r.devices.forEach((dv) => {
        const yb = ry1 - (dv.pos - 1) * uPx, h = dv.du * uPx;
        const col = dv.state === 'on' ? C.on : dv.state === 'off' ? C.off : (blink ? C.fault : C.faultDim);
        rect(rx + 8, yb - h + 1.5, rw - 16, h - 3, col);
      });
      fit(r.name, rx + rw / 2, bottom, rw, 30, 600, C.text, 'center');
    });
  }

  /* ---------- 2. Güç: IT yükü, kapsam, rack başına yük, yük bantları ---------- */
  function drawPower({ x, w }, top, bottom) {
    const d = data;
    cap('POWER', x, top + 24, w);
    fit('IT LOAD', x, top + 76, w, 22, 600, C.dim);
    fit(`${kw(d.watts)} kW`, x, top + 176, w, 104, 600);
    fit(`${d.loadN} of ${d.ratedN} devices on · max draw ${kw(d.rated)} kW`, x, top + 220, w, 24, 500, C.dim);
    // Yük / en yüksek çekiş çubuğu
    const share = d.rated ? d.watts / d.rated : 0;
    rect(x, top + 246, w, 22, C.track);
    rect(x, top + 246, w * Math.min(1, share), 22, C.fill);
    fit(`${Math.round(share * 100)}% of max draw`, x, top + 300, w, 22, 500, C.dim);
    // Tesis gücü ve PUE (soğutma, UPS kaybı ve sabit tüketim dahil); NetBox'ta enerji alanları yoksa yazılmaz
    if (d.energy) fit(`facility ${d.energy.facility.toFixed(1)} kW · PUE ${d.energy.pue.toFixed(2)}`, x, top + 350, w, 28, 600, C.text);

    // Rack başına: dolgu = açık cihazların yükü, iz = kurulu cihazların en yüksek çekişi
    let yy = top + 416;
    cap('LOAD BY RACK · kW', x, yy, w); yy += 28;
    const lw = 64, vw = 210, bw = w - lw - vw - 16;
    d.racks.forEach((r, i) => {
      fit(r.name, x, yy + 34, lw, 28, 600);
      rect(x + lw, yy + 12, bw, 26, C.track);
      rect(x + lw, yy + 12, bw * (r.rated ? Math.min(1, r.w / r.rated) : 0), 26, C.fill);
      fit(`${r.kwW} / ${r.kwRated}`, x + w, yy + 34, vw, 28, 500, C.text, 'right');
      yy += 58;
    });

    // Yük bantları: anma gücüne oran
    const pct = (p) => `${Math.round(p * 100)}%`;
    const by = bottom - 132;
    cap('DEVICES BY LOAD · share of rated power', x, by, w);
    const bands = [
      [d.high, 'HIGH', `≥${pct(d.highAt)}`, C.high],
      [d.elevated, 'ELEVATED', `${pct(d.elevatedAt)}–${pct(d.highAt)}`, C.elev],
      [d.normal, 'NORMAL', `<${pct(d.elevatedAt)}`, C.norm],
    ];
    const bw3 = w / 3;
    bands.forEach(([n, label, rng, color], i) => {
      const bx = x + i * bw3;
      fit(String(n), bx, by + 74, bw3 - 12, 64, 600, color);
      fit(label, bx, by + 106, bw3 - 12, 24, 600, C.dim);
      fit(rng, bx, by + 134, bw3 - 12, 24, 500, C.dim);
    });
  }

  /* ---------- 3. Alarmlar: arızalı (out of service) ve kapalı cihazlar ---------- */
  function drawAlarms({ x, w }, top, bottom, blink, now) {
    const d = data;
    const rows = [...d.faults.map((r) => ({ ...r, cls: 'fault' })), ...d.offs.map((r) => ({ ...r, cls: 'off' }))];
    cap(`ALARMS · ${rows.length}`, x, top + 24, w);
    if (!rows.length) {
      fit('0', x, top + 150, w, 96, 600, C.on);
      fit('NO ACTIVE ALARMS', x, top + 190, w, 24, 600, C.dim);
      return;
    }
    const rowH = 128, per = Math.max(1, Math.floor((bottom - top - 80) / rowH));
    const pages = Math.ceil(rows.length / per);
    if (pages > 1 && now - pageAt > 5000) { page = (page + 1) % pages; pageAt = now; }
    if (page >= pages) page = 0;
    let yy = top + 60;
    rows.slice(page * per, page * per + per).forEach((r) => {
      const fault = r.cls === 'fault';
      const col = fault ? (blink ? C.fault : C.faultDim) : C.off;
      g.fillStyle = col; g.beginPath(); g.arc(x + 12, yy + 30, 11, 0, Math.PI * 2); g.fill();
      fit(r.name, x + 38, yy + 42, w - 38, 36, 600, fault ? C.text : '#c4ccd1');
      fit(fault ? 'OUT OF SERVICE' : 'OFFLINE', x + 38, yy + 78, w - 38, 26, 600, fault ? C.fault : C.dim);
      if (fault && r.reason) fit(r.reason, x + 38, yy + 110, w - 38, 26, 500, '#e8a39d');
      yy += rowH;
    });
    if (pages > 1) fit(`${page + 1}/${pages}`, x + w, bottom, 120, 22, 500, C.dim, 'right');
  }

  /* ---------- Döngü: saat ve yanıp sönme için ~2 Hz yeniden çizim, yalnızca görünürken ---------- */
  let last = 0;
  function tick(now = performance.now()) {
    if (!group.visible || now - last < 500) return;
    last = now;
    draw(now);
    tex.needsUpdate = true;
  }
  // Yazı tipi yüklenince hemen yeniden çiz
  if (document.fonts) document.fonts.load(`600 40px "IBM Plex Mono"`).then(() => { last = 0; tick(); }).catch(() => {});
  draw(performance.now()); tex.needsUpdate = true;

  return {
    group, pick,
    update(summary) { data = summary; last = 0; tick(); },
    tick,
  };
}
