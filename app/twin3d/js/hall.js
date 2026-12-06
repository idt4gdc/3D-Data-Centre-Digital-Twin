// UK salonu görünümü (hall.html?site=london|reading|edinburgh): kabinler kutu olarak, altında yükseltilmiş döşeme.
// Kutular canlı kabin gücüyle renklenir; kabine tıklanınca sağda ayrıntı paneli açılır.
// Çizim, twin-grafana-export/web/src/boxHall.ts'in düz JS karşılığıdır (three 0.160).
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { layoutOf, HALLS, RACKS_PER_CDU } from './halls.js';
import { wheelZoom } from './wheelzoom.js';

const RACK_W = 0.6, RACK_D = 1.07, RACK_H = 2.0;   // boxHall.ts / layout.ts ile aynı
const BOX_W = RACK_W * 0.96;                       // komşular arasında kıl payı aralık
const TILE = 0.6, MARGIN = 1.8, COLD = 1.8;
const NEUTRAL = new THREE.Color(0xaab4bb);          // veri gelene kadar (ve gelmeyen kabinler için)
// Kabin gücü: boşta gri → mavi → yeşil → amber → kırmızı (ortağın boxScale.ts'i ile aynı), 0 → en yüksek kabin gücü
// 5 kW'a yukarı yuvarlanmış (en az 5): açıklama yuvarlak sayılarla okunur, ölçek yalnızca bir basamak aşılınca oynar.
const RAMP = [[0, '#bdc4cf'], [0.15, '#73abf2'], [0.4, '#4cc780'], [0.7, '#fac233'], [1, '#e63d33']];
const STEP_KW = 5;
const FLOOR = { slab: 0x101725, grid: 0x223046, perforated: 0x1d5fa8 };

const stage = document.getElementById('stage');
const params = new URLSearchParams(location.search);
const id = params.get('site');
const layout = layoutOf(id);
const loader = document.getElementById('loader');
const fail = (html) => { loader.hidden = false; loader.classList.add('err'); loader.innerHTML = `<div>${html}</div>`; };

if (!layout) {
  fail(`Unknown room. Choose one of: ${Object.values(HALLS).map((h) => h.name).join(', ')}.`);
  throw new Error('bilinmeyen salon: ' + id);
}
document.title = `${layout.name} Room · 3D`;

/* ---------- Üst bant: canlı veri (twin_mqtt servisi, twin3d sunucusunun /twin/ yolundan), İngiltere saati ---------- */
const hhmmss = (d) => d.toLocaleTimeString('en-GB', { hour12: false, timeZone: 'Europe/London' });
const tz = () => (new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', timeZoneName: 'short' }).formatToParts(new Date()).find((p) => p.type === 'timeZoneName') || {}).value || 'UK';
const nRacks = layout.racks.length;
const STALE_S = 30;                                   // bu kadar süredir mesaj gelmediyse veri eski sayılır
const num = (v, d = 1) => (v == null || !Number.isFinite(v) ? '—' : v.toLocaleString('en-GB', { minimumFractionDigits: d, maximumFractionDigits: d }));
document.getElementById('tv').innerHTML = `
  <div class="tv-bezel"><div class="tv-screen">
    <img class="tv-logo" src="public/logo/idt4gdc.png" alt="iDT4GDC">
    <div class="tv-content">
      <div class="tv-col">
        <div class="tv-head">${layout.name} Room</div>
        <div class="tv-line dim">${layout.cdus} CDUs · ${nRacks} racks</div>
        <div class="tv-line dim" id="hall-status">connecting…</div>
      </div>
      <div class="tv-col" id="hall-live"></div>
    </div>
    <div class="tv-meta"><div class="tv-clock" id="tv-clock"></div><div class="tv-tz" id="tv-tz"></div></div>
  </div></div>`;
const clockEl = document.getElementById('tv-clock'), tzEl = document.getElementById('tv-tz');
const tick = () => { clockEl.textContent = hhmmss(new Date()); tzEl.textContent = `UK time · ${tz()}`; };
tick(); setInterval(tick, 1000);

/* ---------- Renderer, sahne, kamera ---------- */
let renderer;
try { renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' }); }
catch (e) { fail('WebGL could not be opened.'); throw e; }
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
stage.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0d1215);
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(renderer), 0.04).texture;
scene.add(new THREE.HemisphereLight(0xf4f7ff, 0x30343a, 0.55));
const sun = new THREE.DirectionalLight(0xffffff, 1.0);
sun.position.set(12, 30, 18);
scene.add(sun);

const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 500);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.maxPolarAngle = Math.PI * 0.495;
controls.minDistance = 1;
controls.maxDistance = 150;
controls.screenSpacePanning = true;
const zoom = wheelZoom(controls, renderer.domElement);

/* ---------- Kabin yüzleri (tuvale çizilir, açık renk: örnek rengi kutuyu boyar) ---------- */
function faceTexture(kind) {
  const w = kind === 'side' ? 256 : 128, h = kind === 'roof' ? 256 : 512;
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d');
  const sh = (v) => `rgb(${v},${v},${v})`;
  g.fillStyle = sh(236); g.fillRect(0, 0, w, h);
  if (kind === 'door') {
    g.fillStyle = sh(150); g.fillRect(0, 0, w, 10); g.fillRect(0, h - 14, w, 14); g.fillRect(0, 0, 7, h); g.fillRect(w - 7, 0, 7, h);
    g.fillStyle = sh(170);
    for (let y = 24; y < h - 22; y += 6) for (let x = 14 + ((y / 6) % 2) * 3; x < w - 12; x += 6) g.fillRect(x, y, 3, 3);
    g.fillStyle = sh(95); g.fillRect(w - 20, h * 0.42, 5, h * 0.14);
    g.fillStyle = sh(205); g.fillRect(16, 14, w * 0.45, 6);
  } else if (kind === 'side') {
    g.fillStyle = sh(196); g.fillRect(0, h / 2 - 2, w, 4); g.fillRect(0, 0, w, 4); g.fillRect(0, h - 4, w, 4); g.fillRect(0, 0, 4, h); g.fillRect(w - 4, 0, 4, h);
  } else {
    g.fillStyle = sh(165); g.fillRect(w * 0.2, h * 0.08, w * 0.6, h * 0.1); g.fillRect(w * 0.2, h * 0.82, w * 0.6, h * 0.1);
    g.fillStyle = sh(200); g.fillRect(0, 0, w, 4); g.fillRect(0, h - 4, w, 4);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

/* ---------- Kabinler: tek InstancedMesh ---------- */
// Yerleşim çerçevesi (x doğu, y kuzey) → three.js (x, y yukarı, z = −kuzey); yaw 0: ön yüz güneye = +z
const racks = layout.racks.map((r) => ({ x: r.x, z: -r.y, rot: (r.yaw * Math.PI) / 180 }));
const geo = new THREE.BoxGeometry(BOX_W, RACK_H, RACK_D);
geo.translate(0, RACK_H / 2, 0);
const face = (k) => new THREE.MeshStandardMaterial({ map: faceTexture(k), roughness: 0.6, metalness: 0.15 });
const side = face('side'), door = face('door'), roof = face('roof');
const mesh = new THREE.InstancedMesh(geo, [side, side, roof, side, door, door], racks.length);
const edgeGeo = new THREE.EdgesGeometry(geo);
const ePts = edgeGeo.getAttribute('position');
const edges = new Float32Array(racks.length * ePts.count * 3);
const m = new THREE.Matrix4(), pt = new THREE.Vector3();
racks.forEach((r, i) => {
  m.makeRotationY(r.rot).setPosition(r.x, 0, r.z);
  mesh.setMatrixAt(i, m);
  mesh.setColorAt(i, NEUTRAL);
  for (let p = 0; p < ePts.count; p++) pt.fromBufferAttribute(ePts, p).applyMatrix4(m).toArray(edges, (i * ePts.count + p) * 3);
});
mesh.computeBoundingSphere();
const edgeLines = new THREE.BufferGeometry();
edgeLines.setAttribute('position', new THREE.BufferAttribute(edges, 3));
scene.add(mesh, new THREE.LineSegments(edgeLines, new THREE.LineBasicMaterial({ color: 0x5d6670, transparent: true, opacity: 0.55 })));

/* ---------- Yükseltilmiş döşeme: levha, karo çizgileri, soğuk koridorda delikli karolar ---------- */
const half = Math.max(RACK_W, RACK_D) / 2;
const xs = racks.map((r) => r.x), zs = racks.map((r) => r.z);
const minX = Math.min(...xs) - half - MARGIN, maxX = Math.max(...xs) + half + MARGIN;
const minZ = Math.min(...zs) - half - MARGIN, maxZ = Math.max(...zs) + half + MARGIN;
const slab = new THREE.Mesh(new THREE.PlaneGeometry(maxX - minX, maxZ - minZ), new THREE.MeshStandardMaterial({ color: FLOOR.slab, roughness: 0.9 }));
slab.rotation.x = -Math.PI / 2;
slab.position.set((minX + maxX) / 2, 0.002, (minZ + maxZ) / 2);
const pts = [];
const x0 = Math.min(...xs) - RACK_W / 2;
for (let x = x0 - Math.floor((x0 - minX) / TILE) * TILE; x <= maxX + 1e-6; x += TILE) pts.push(x, 0.004, minZ, x, 0.004, maxZ);
for (let z = minZ; z <= maxZ + 1e-6; z += TILE) pts.push(minX, 0.004, z, maxX, 0.004, z);
const gridGeo = new THREE.BufferGeometry();
gridGeo.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
const grid = new THREE.LineSegments(gridGeo, new THREE.LineBasicMaterial({ color: FLOOR.grid }));
// Soğuk koridor: her sıranın önü (ön yüz ±z), onu gören iki sıra paylaşır
const aisles = new Map();
racks.forEach((r) => {
  const front = Math.cos(r.rot);
  const z = r.z + Math.sign(front) * (RACK_D / 2 + COLD / 2);
  const k = z.toFixed(1);
  const a = aisles.get(k) || { z, a: Infinity, b: -Infinity };
  a.a = Math.min(a.a, r.x - RACK_W / 2); a.b = Math.max(a.b, r.x + RACK_W / 2);
  aisles.set(k, a);
});
const strips = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 2 * TILE),
  new THREE.MeshBasicMaterial({ color: FLOOR.perforated, transparent: true, opacity: 0.6, depthWrite: false }), aisles.size);
const turn = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), -Math.PI / 2);
[...aisles.values()].forEach((a, i) => {
  strips.setMatrixAt(i, m.compose(new THREE.Vector3((a.a + a.b) / 2, 0.006, a.z), turn, new THREE.Vector3(a.b - a.a, 1, 1)));
});
scene.add(slab, grid, strips);

/* ---------- Kamera: salonun güneyinden, yukarıdan ---------- */
const cx = (minX + maxX) / 2, cz = (minZ + maxZ) / 2;
const span = Math.max(maxX - minX, maxZ - minZ);
camera.position.set(cx + span * 0.25, span * 0.7, maxZ + span * 0.55);
controls.target.set(cx, 0, cz);
controls.update();
loader.hidden = true;

/* ---------- Döngü ---------- */
function resize() {
  const w = stage.clientWidth, h = stage.clientHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / Math.max(1, h); camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(stage);
resize();
renderer.setAnimationLoop(() => { zoom.tick(); controls.update(); renderer.render(scene, camera); });

/* ---------- Canlı veri: 5 sn'de bir okunur ---------- */
const POLL_MS = 5000;
const rampCss = `linear-gradient(90deg, ${RAMP.map(([t, c]) => `${c} ${t * 100}%`).join(', ')})`;
const stops = RAMP.map(([t, c]) => [t, new THREE.Color(c)]);
function rampColor(t, out) {
  t = Math.max(0, Math.min(1, t));
  let i = 0;
  while (i < stops.length - 2 && t > stops[i + 1][0]) i++;
  const [t0, c0] = stops[i], [t1, c1] = stops[i + 1];
  return out.copy(c0).lerp(c1, (t - t0) / (t1 - t0));
}
const statusEl = document.getElementById('hall-status'), liveEl = document.getElementById('hall-live');
const setStatus = (text, cls) => { statusEl.textContent = text; statusEl.className = `tv-line ${cls}`; };
const col = new THREE.Color();

function show(d) {
  const age = d.last_message ? Math.max(0, d.now - d.last_message) : null;
  if (d.status !== 'ok') setStatus(`not connected${d.error ? ' · ' + d.error : ''}`, 'dim');
  else if (age === null) setStatus('connected · waiting for data', 'dim');
  else if (age > STALE_S) setStatus(`no data for ${Math.round(age)} s`, 'dim');
  else setStatus(`live · updated ${hhmmss(new Date(d.last_message * 1000))}`, 'ok');

  // Kabin sayısı planımızla uyuşmuyorsa renklendirmeyiz: kabinleri tahminle eşleştirmek yanlış sayı olur
  matched = d.rack_count === nRacks;
  if (d.rack_count && d.rack_count !== nRacks) {
    if (selected != null) closeRack();
    liveEl.innerHTML = `<div class="tv-line dim">The twin reports ${d.rack_count} racks, the drawing has ${nRacks}</div>`;
    return;
  }
  if (!d.rack_count) { liveEl.innerHTML = ''; return; }
  const k = d.kpis, powers = d.racks.map((r) => r.power_kw).filter((v) => v != null);
  const top = powers.length ? Math.max(...powers) : 0;
  const max = Math.max(STEP_KW, Math.ceil(top / STEP_KW) * STEP_KW);
  d.racks.forEach((r) => mesh.setColorAt(r.i, r.power_kw == null ? NEUTRAL : rampColor(r.power_kw / max, col)));
  mesh.instanceColor.needsUpdate = true;
  liveEl.innerHTML = `
    <div class="tv-counters">
      <span class="c ok"><b>${num(k.it_power_kw)}</b>kW IT POWER</span>
      <span class="c off"><b>${num(k.supply_temp_c)}</b>°C SUPPLY</span>
      <span class="c off"><b>${num(k.max_return_temp_c)}</b>°C RETURN</span>
      <span class="c off"><b>${num(k.jobs_running, 0)}</b>JOBS RUNNING</span>
    </div>
    <div class="tv-line dim">all ${d.rack_count} racks · CPU ${num(k.cpu_nodes_running, 0)} / ${num(k.cpu_nodes_total, 0)} · GPU ${num(k.gpu_nodes_running, 0)} / ${num(k.gpu_nodes_total, 0)} nodes busy</div>
    <div class="tv-legend" aria-label="Color scale: rack power">
      <div class="tv-ramp" style="background:${rampCss}"></div>
      <div class="tv-line dim">rack power 0 – ${num(max, 0)} kW</div>
    </div>`;
}

async function poll() {
  try {
    const r = await fetch(`../twin/locations/${encodeURIComponent(layout.id)}/state`, { cache: 'no-store' });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    show(await r.json());
  } catch (e) {
    setStatus('live data service unreachable', 'dim');
  }
  if (selected != null) loadRack(selected);
}

/* ---------- Kabin paneli: kabine tıklanınca sağda açılır (Bitnet odasının paneliyle aynı görünüm) ----------
   İçerik twin_mqtt'nin /locations/<id>/racks/<n> ucundan: ad, CDU, tür, güç (ortağın kabin konusu, boştaki sunucular
   dahil), işteki düğümler (ortağın kılavuzu 2.4: işteki düğüm %100'de). Ortak sunucu listesi göndermiyor: üç salonda da
   liste çizilmez (2026-12-03'e kadar London'da kendi Data Hall A dosyamızdan liste vardı, kullanıcının isteğiyle kaldırıldı). */
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const uLabel = (u) => `U${String(Math.round(u)).padStart(2, '0')}`;
const panel = document.createElement('aside');
panel.className = 'rack-panel'; panel.lang = 'en'; panel.hidden = true;
panel.setAttribute('aria-label', 'Rack');
stage.appendChild(panel);
let selected = null, matched = false;
// Seçili kabin: biraz büyük yarı saydam beyaz kılıf + koyu kenar çizgileri. Turkuaz kullanılmaz: güç renk skalasının
// mavi-yeşil tonlarına karışıyordu; beyaz her güç renginin üstünde seçilir.
const selBox = new THREE.Group();
const shell = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.6, depthWrite: false }));
shell.scale.set(1.08, 1.03, 1.04);
const outline = new THREE.LineSegments(edgeGeo, new THREE.LineBasicMaterial({ color: 0x0d1215, depthTest: false, transparent: true }));
outline.scale.copy(shell.scale); outline.renderOrder = 2;
selBox.add(shell, outline);
selBox.matrixAutoUpdate = false; selBox.visible = false;
scene.add(selBox);

function renderRack(r, err) {
  if (!r) {
    panel.classList.add('card');
    panel.innerHTML = `<header class="rp-head"><div><h2>Rack</h2><p>${esc(err || 'loading…')}</p></div>
      <button class="x" type="button" aria-label="Close panel">&times;</button></header>`;
    return;
  }
  const list = r.servers.length > 0;
  panel.classList.toggle('card', !list);
  const busy = r.servers.filter((x) => x.busy).length;
  const pct = r.nodes_total ? Math.min(100, (r.nodes_running / r.nodes_total) * 100) : null;
  const scroll = panel.querySelector('.rp-list')?.scrollTop || 0;
  panel.innerHTML = `
    <header class="rp-head">
      <div><h2>${esc(r.name)}</h2><p>CDU ${r.cdu} · ${r.gpu ? 'GPU rack' : 'Compute rack'}</p></div>
      <button class="x" type="button" aria-label="Close panel">&times;</button>
    </header>
    <div class="rp-stats">
      <div class="rp-stat">
        <span class="k">Power</span>
        <b>${num(r.power_kw)}<i> kW</i></b>
        <span class="s">idle servers included</span>
      </div>
      <div class="rp-stat">
        <span class="k">Nodes busy</span>
        <b>${r.nodes_running}${r.nodes_total ? `<i> / ${r.nodes_total}</i>` : ''}</b>
        ${pct != null ? `<div class="bar"><span style="width:${pct}%"></span></div>` : ''}
        <span class="s">busy nodes at 100 %</span>
      </div>
    </div>
    ${list ? `
    <div class="rp-status">
      <span class="on"><i></i>${busy} busy</span>
      <span class="off"><i></i>${r.servers.length - busy} idle</span>
    </div>
    <div class="rp-list" role="list">
      ${r.servers.map((x) => `
        <div class="rp-row static ${x.busy ? 'on' : 'off'}" role="listitem" title="${esc(x.name)}${x.job ? ' · job ' + esc(x.job) : ''}">
          <span class="u">${uLabel(x.u)}</span><span class="m">${esc(x.model)}</span><i class="dot" title="${x.busy ? 'Busy' : 'Idle'}"></i>
        </div>`).join('')}
    </div>` : '<div class="rp-pad"></div>'}`;
  const l = panel.querySelector('.rp-list');
  if (l) l.scrollTop = scroll;
}

async function loadRack(i) {
  try {
    const res = await fetch(`../twin/locations/${encodeURIComponent(layout.id)}/racks/${i}`, { cache: 'no-store' });
    if (selected !== i) return;            // bu arada başka kabin seçildi
    if (res.status === 404) return renderRack(null, 'no live data for this rack yet');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const r = await res.json();
    if (selected === i) renderRack(r);
  } catch (e) {
    if (selected === i && !panel.querySelector('.rp-stats')) renderRack(null, 'live data service unreachable');
  }
}

function openRack(i) {
  selected = i;
  mesh.getMatrixAt(i, selBox.matrix);
  selBox.matrixWorldNeedsUpdate = true;
  selBox.visible = true;
  renderRack(null);
  panel.hidden = false;
  loadRack(i);
}
function closeRack() { selected = null; selBox.visible = false; panel.hidden = true; }
panel.addEventListener('click', (e) => { if (e.target.closest('.x')) closeRack(); });
addEventListener('keydown', (e) => { if (e.key === 'Escape' && selected != null) closeRack(); });

// Sürükleme ile tıklama ayrımı (Bitnet odasıyla aynı): 5 px'ten az hareket ve 500 ms'den kısa basış tıklamadır
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
let down = null;
renderer.domElement.addEventListener('pointerdown', (e) => { if (e.button === 0) down = { x: e.clientX, y: e.clientY, t: performance.now() }; });
renderer.domElement.addEventListener('pointerup', (e) => {
  if (!down || e.button !== 0) return;
  const click = Math.hypot(e.clientX - down.x, e.clientY - down.y) < 5 && performance.now() - down.t < 500;
  down = null;
  if (!click) return;
  const b = renderer.domElement.getBoundingClientRect();
  ndc.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1);
  ray.setFromCamera(ndc, camera);
  const hit = ray.intersectObject(mesh)[0];
  // İkizin kabin sayısı çizimle uyuşmuyorsa kabinleri eşleştirmeyiz (yanlış kabinin verisi gösterilmez)
  if (hit && hit.instanceId != null && matched) openRack(hit.instanceId);
  else if (!hit && selected != null) closeRack();
});
poll();
setInterval(poll, POLL_MS);
