// Bitnet odası: tam ekran 3B sahne. Arayüz metni yok; veri NetBox'tan, doğrulama sonucu tarayıcı konsoluna yazılır.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { loadHall, loadDevices, validate, powerDraw, utilization, energyParams } from './netbox.js';
import { buildLayout, RACK, COOLER, ROOM, SITEBOX, frontDirY } from './layout.js';
import { buildFacility, ROOMDATA } from './room.js';
import { buildMonitor } from './monitor.js';
import { buildAirflow } from './airflow.js';
import * as TX from './textures.js';
import { createTV } from './tv.js';
import { wheelZoom } from './wheelzoom.js';
import { createRackPanel } from './panel.js';
import { loadThermalState } from './thermal.js';

const params = new URLSearchParams(location.search);
const SITE = params.get('site') || 'idt-bitnet';
const LOCATION = params.get('location') || 'Bitnet odası';

const U = 0.04445;                  // 1U (m)
const BASE = 0.06;                  // kaide üstü: U1'in alt kenarı
const TOPBAND = 0.06;               // üst kapak bandı
const FRONT_Z = RACK.d / 2 - 0.07;  // cihaz ön yüzü (kapının 7 cm gerisi)
const DEV_W = 0.482;                // 19" panel genişliği
const DOOR_OPEN = THREE.MathUtils.degToRad(95);
const DEVICE_TINT = 0x6a7077;       // tüm cihazlar aynı (rol renklendirmesi yok)
const OFF_TINT = 0x3a3d40;          // kapalı/planlı cihaz
const LED_ON = new THREE.Color(0x2bff5e), LED_OFF = new THREE.Color(0x6a7075), LED_FAULT = new THREE.Color(0xff2626), HALO_OFF = new THREE.Color(0x000000);
const SYNC_MS = 15000;              // NetBox durum senkronizasyonu
const TAG_PX = 11, TAG_NEAR = 4, TAG_MIN_PX = 6; // etiket yazısı: 4 m'ye kadar 11 px, uzaklıkla orantılı küçülür, 6 px altında gizlenir

const stage = document.getElementById('stage');
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// NetBox (x doğu, y kuzey, z yukarı) → three.js (x, y yukarı, z = −kuzey)
const V = (x, y, z) => new THREE.Vector3(x, z, -y);
// NetBox durumu → sahnedeki hal: 'on' (yeşil), 'off' (gri), 'fault' (out of service, kırmızı: NetBox 'failed')
const OFF_STATES = ['offline', 'decommissioning', 'planned', 'staged', 'inventory'];
const FAULT_STATES = ['failed'];
function devState(d) {
  const v = d.status && d.status.value;
  return FAULT_STATES.includes(v) ? 'fault' : OFF_STATES.includes(v) ? 'off' : 'on';
}

/* ---------- Renderer, sahne, kamera ---------- */
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
} catch (e) {
  fail('WebGL açılamadı.');
  throw e;
}
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
stage.appendChild(renderer.domElement);
// Masa üstü etiketleri (laptop, FPGA) için HTML katmanı; tıklamaları sahneye geçirir
const labelRenderer = new CSS2DRenderer();
labelRenderer.domElement.className = 'labels';
stage.appendChild(labelRenderer.domElement);
TX.setAniso(renderer.capabilities.getMaxAnisotropy());

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0d1215);
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(renderer), 0.04).texture;

const camera = new THREE.PerspectiveCamera(45, 1, 0.05, 300);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.maxPolarAngle = Math.PI * 0.495;
controls.minDistance = 0.4;
controls.maxDistance = 60;
controls.screenSpacePanning = true;
const zoom = wheelZoom(controls, renderer.domElement);

scene.add(new THREE.HemisphereLight(0xf4f7ff, 0x30343a, 0.55));

/* ---------- Malzemeler ---------- */
const MAT = {
  cabinet: new THREE.MeshStandardMaterial({ color: 0x17191c, roughness: 0.55, metalness: 0.55, envMapIntensity: 0.6 }),
  door: new THREE.MeshStandardMaterial({
    color: 0x1a1d21, roughness: 0.45, metalness: 0.6, envMapIntensity: 0.6,
    alphaMap: TX.perforation(), transparent: true, depthWrite: false, side: THREE.DoubleSide,
  }),
  handle: new THREE.MeshStandardMaterial({ color: 0x9aa0a6, roughness: 0.3, metalness: 0.9 }),
  devSide: new THREE.MeshStandardMaterial({ color: 0x4a5056, roughness: 0.5, metalness: 0.6, envMapIntensity: 0.5 }),
  coolerSide: new THREE.MeshStandardMaterial({ color: 0x1d2024, roughness: 0.55, metalness: 0.5 }),
};
MAT.door.alphaMap.repeat.set(0.56 / 0.016, (RACK.h - BASE - TOPBAND) / 0.016);

/* ---------- Durum ---------- */
const world = new THREE.Group();
scene.add(world);
const pickables = [];
const devRecs = new Map();     // InstancedMesh → kayıt dizisi
let shellMesh, shellOwner = [], coolerMesh, doorMesh, handleMesh, coolersData = [], rackRecs = [];
let facility = null, airflow = null, monitor = null;
const tags = [];   // masa üstü etiketleri (CSS2DObject)
// Etiket, kamerayla arasında opak bir nesne (kabin, cihaz, duvar) varsa gizlenir. Duvarlar tek yüzlü: dışarıdan
// bakınca görünmedikleri gibi ışını da kesmezler. Etiketin kendi nesnesine çarpmayı saymamak için 0,2 m pay bırakılır.
const tagRay = new THREE.Raycaster(), tagDir = new THREE.Vector3();
let tagOccluders = null;
function tagHidden(o, d) {
  if (!tagOccluders) {
    if (!facility) return false;
    const opaqueWalls = facility.walls.filter((m) => m.isMesh && m.geometry.type === 'PlaneGeometry' && !m.material.transparent);
    tagOccluders = [...pickables, ...opaqueWalls];
  }
  tagDir.subVectors(o.position, camera.position).normalize();
  tagRay.set(camera.position, tagDir); tagRay.far = d - 0.2;
  return tagRay.intersectObjects(tagOccluders, false).length > 0;
}
let devItems = [], faultItems = [], statusLeds = null, statusHalo = null, netData = null;
let lastSync = null;

/* ---------- Kontrol odası ekranı (üst %15) ---------- */
const tv = createTV(document.getElementById('tv'));
function devInfo(it) {
  const d = it.dev, t = netData.typeById.get(d.device_type.id) || {};
  const mf = (t.manufacturer && t.manufacturer.name) || (d.device_type.manufacturer && d.device_type.manufacturer.name) || '';
  return {
    name: d.name,
    model: `${mf && !/belirtilmemi/i.test(mf) ? mf + ' ' : ''}${d.device_type.model}`,
    location: `${netData.loc.name} / ${d.rack ? d.rack.name : '—'} / U${d.position}`,
    // Arıza nedeni: NetBox cihaz açıklaması (ör. iDRAC olay kodu + kısa açıklama)
    reason: (d.description || '').trim(),
  };
}
/** Cihaz modalının verisi: yalnızca NetBox'ta dolu olan alanlar (boş alan satır olarak gösterilmez).
 *  Kimlik cihaz kaydından, donanım cihaz tipinin alanlarından, güç NetBox power_draw_w / utilization_pct / maximum_draw'dan gelir. */
function deviceDetail(key) {
  const it = devItems[key];
  if (!it) return null;
  const d = it.dev, t = netData.typeById.get(d.device_type.id) || {}, tc = t.custom_fields || {};
  const mf = (t.manufacturer && t.manufacturer.name) || (d.device_type.manufacturer && d.device_type.manufacturer.name) || '';
  const has = (v) => v != null && v !== '';
  const gpu = has(tc.gpu_model) ? `${has(tc.gpu_count) ? tc.gpu_count + '× ' : ''}${tc.gpu_model}` : null;
  const rated = netData.ratedById.get(d.id) || null;
  return {
    id: d.id, name: d.name, state: it.state, statusLabel: d.status ? d.status.label : '', role: (d.role && d.role.slug) || '',
    reason: (d.description || '').trim(),
    identity: [
      ['Role', d.role && d.role.name],
      ['Manufacturer', mf && !/belirtilmemi/i.test(mf) ? mf : null],
      ['Model', d.device_type.model],
      ['Rack', d.rack && d.rack.name],
      ['Position', d.position != null ? `U${Math.round(d.position)}${it.du > 1 ? '–U' + (Math.round(d.position) + it.du - 1) : ''} · ${it.du} U` : null],
      ['Face', d.face && d.face.label],
      ['Airflow', (d.airflow && d.airflow.label) || (t.airflow && t.airflow.label)],
      ['Location', d.location && d.location.name],
      ['Serial', d.serial], ['Asset tag', d.asset_tag],
    ].filter(([, v]) => has(v)),
    hardware: [
      ['CPU', tc.cpu_model], ['CPU cores', tc.cpu_cores], ['Memory', has(tc.memory_gb) ? `${tc.memory_gb} GB` : null],
      ['Storage', tc.storage], ['Network', tc.network], ['GPU', gpu], ['Accelerator', tc.accelerator],
    ].filter(([, v]) => has(v)),
    power: {
      drawW: powerDraw(d), util: utilization(d), ratedW: rated,
      idleW: has(tc.idle_power_w) ? tc.idle_power_w : null, psuW: has(tc.psu_rating_w) ? tc.psu_rating_w : null,
    },
  };
}
// Açık filtreler, açılış sırasıyla; üst ekran en son açılanı gösterir
const activeFilters = [];
const byName = (a, b) => a.name.localeCompare(b.name);
/** Odanın tek özeti: üst bant ve ofis monitörü aynı sayıları buradan alır. */
function roomSummary() {
  const ratedOf = (x) => netData.ratedById.get(x.dev.id) || 0;
  // Power: yalnızca açık ve verisi olan cihazlar (kapalı / arızalı / verisiz olanlar hesaba girmez)
  const shown = devItems.filter((x) => x.power);
  // Kapasite: güç verisi olan TÜM kurulu cihazların maximum_draw toplamı (yalnızca açıkların değil);
  // yük: yalnızca açık cihazların çekişi. İkisinin kapsamı ayrı ayrı sayıyla yazılır.
  const installed = devItems.filter((x) => ratedOf(x));
  const sumW = (list) => list.reduce((a, x) => a + (x.power ? x.power.w : 0), 0);
  const sumRated = (list) => list.reduce((a, x) => a + ratedOf(x), 0);
  const out = {
    total: devItems.length,
    faults: devItems.filter((x) => x.state === 'fault').map(devInfo).sort(byName),
    offs: devItems.filter((x) => x.state === 'off').map(devInfo).sort(byName),
    online: devItems.filter((x) => x.state === 'on').length,
    shown,
    watts: sumW(shown), loadN: shown.length,
    rated: sumRated(installed), ratedN: installed.length,
    high: shown.filter((x) => x.power.pct >= POWER_HIGH).length,
    elevated: shown.filter((x) => x.power.pct >= POWER_ELEVATED && x.power.pct < POWER_HIGH).length,
    normal: shown.filter((x) => x.power.pct < POWER_ELEVATED).length,
    elevatedAt: POWER_ELEVATED, highAt: POWER_HIGH,
    // Oda enerjisi: PUE, tesis gücü ve CO₂ (NetBox lokasyon alanları + canlı IT load); alanlar yoksa null
    energy: energyOf(sumW(shown)),
    // Utilization: yalnızca açık ve verisi olan cihazlar (Power ile aynı kapsam kuralı)
    util: devItems.filter((x) => x.util != null),
    // Rack başına: yerleşim (U konumu, durum) ve yük; rack toplamları oda toplamına eşittir
    racks: rackRecs.map((rec, index) => {
      const used = new Set();
      rec.mounted.forEach((it) => { for (let u = 0; u < it.du; u++) used.add(Math.round(it.dev.position) + u); });
      return {
        index, name: rec.p.name, uh: rec.p.uh, usedU: used.size,
        w: sumW(rec.mounted), rated: sumRated(rec.mounted),
        loadN: rec.mounted.filter((x) => x.power).length, ratedN: rec.mounted.filter((x) => ratedOf(x)).length,
        on: rec.mounted.filter((x) => x.state === 'on').length,
        off: rec.mounted.filter((x) => x.state === 'off').length,
        fault: rec.mounted.filter((x) => x.state === 'fault').length,
        devices: rec.mounted.map((it) => ({ pos: it.dev.position, du: it.du, state: it.state })),
        // Kabin paneli listesi: üstten alta (U büyükten küçüğe)
        rows: rec.mounted.map((it) => ({ key: it.key, id: it.dev.id, u: it.dev.position, du: it.du, name: it.dev.name, model: it.dev.device_type.model, state: it.state }))
          .sort((a, b) => b.u - a.u),
      };
    }),
    syncedAt: lastSync,
  };
  // Rack kW değerleri (0,1 kW) toplamı oda toplamının yuvarlanmışına eşit olacak şekilde yuvarlanır; monitör ve panel aynısını gösterir
  const kwW = splitKw(out.racks.map((r) => r.w)), kwR = splitKw(out.racks.map((r) => r.rated));
  out.racks.forEach((r, i) => { r.kwW = kwW[i]; r.kwRated = kwR[i]; });
  return out;
}
/** Parçaları 0,1 kW'a yuvarlar; en büyük kalan yöntemiyle parçaların toplamı yuvarlanmış toplama eşit olur. */
function splitKw(parts) {
  const tenths = parts.map((w) => w / 100), total = Math.round(tenths.reduce((a, v) => a + v, 0));
  const out = tenths.map(Math.floor);
  let rest = total - out.reduce((a, v) => a + v, 0);
  tenths.map((v, i) => [v - Math.floor(v), i]).sort((a, b) => b[0] - a[0]).forEach(([, i]) => { if (rest > 0) { out[i]++; rest--; } });
  return out.map((t) => (t / 10).toFixed(1));
}
function renderTV() {
  if (!netData) return;
  const s = roomSummary();
  if (monitor) monitor.update(s);
  if (panel.open) panel.update(s.racks[panel.rackIndex]);
  const top = activeFilters[activeFilters.length - 1];
  if (!top) {
    tv.idle({ racks: netData.racks.length, coolers: coolersData.length, faults: s.faults.length, offs: s.offs.length, online: s.online, total: s.total, syncedAt: lastSync });
    return;
  }
  if (top === 'status') {
    tv.status({ faults: s.faults, offs: s.offs, online: s.online, total: s.total, syncedAt: lastSync });
    return;
  }
  if (top === 'utilization') {
    const list = s.util;
    tv.utilization({
      mean: list.length ? list.reduce((a, x) => a + x.util, 0) / list.length : 0,
      n: list.length, dataN: devItems.filter((x) => utilization(x.dev) != null).length,
      high: list.filter((x) => x.util >= UTIL_HIGH).length,
      active: list.filter((x) => x.util > 0 && x.util < UTIL_HIGH).length,
      idle: list.filter((x) => x.util === 0).length,
      top: [...list].sort((a, b) => b.util - a.util || byName(a.dev, b.dev)).slice(0, 6)
        .map((x) => ({ ...devInfo(x), pct: x.util, band: x.util >= UTIL_HIGH ? 'high' : x.util > 0 ? 'active' : 'idle', color: `#${utilColor(x.util, new THREE.Color()).getHexString()}` })),
      stops: UTIL_STOPS, highAt: UTIL_HIGH,
    });
    return;
  }
  if (top === 'temperature') {
    // Canlı sıcaklık modeli (results_exporter/thermal.py); kapsam Power ile aynı: açık ve güç verisi olan cihazlar
    const list = devItems.filter((x) => x.temp);
    tv.temperature(thermal.err && !list.length ? null : {
      n: list.length, ratedN: s.ratedN, limit: TEMP_REC, allow: TEMP_ALLOW,
      maxIn: list.length ? Math.max(...list.map((x) => x.temp.inlet)) : null,
      ok: list.filter((x) => x.temp.inlet <= TEMP_REC).length,
      warn: list.filter((x) => x.temp.inlet > TEMP_REC && x.temp.inlet <= TEMP_ALLOW).length,
      crit: list.filter((x) => x.temp.inlet > TEMP_ALLOW).length,
      top: [...list].sort((a, b) => b.temp.inlet - a.temp.inlet || b.temp.exhaust - a.temp.exhaust || byName(a.dev, b.dev)).slice(0, 6)
        .map((x) => ({ ...devInfo(x), ...x.temp, band: tempBand(x.temp.inlet), color: `#${tempColor(x.temp.inlet, new THREE.Color()).getHexString()}` })),
      stops: TEMP_STOPS, lo: TEMP_LO, hi: TEMP_HI, loading: !thermal.at,
    });
    return;
  }
  if (top === 'carbon') {
    // Oda toplamı Power'daki IT load'dan (aynı watt toplamı, aynı kapsam) ve NetBox lokasyon alanlarından hesaplanır
    const en = s.energy;
    const devKgh = (x) => (x.power.w / 1000) * en.pue * en.co2;
    tv.carbon(en && {
      ...en, loadN: s.loadN, ratedN: s.ratedN,
      top: [...s.shown].sort((a, b) => b.power.w - a.power.w || byName(a.dev, b.dev)).slice(0, 6)
        .map((x) => ({ ...devInfo(x), kgh: devKgh(x), color: `#${carbonColor(devKgh(x), new THREE.Color()).getHexString()}` })),
      stops: CARBON_STOPS, max: CARBON_MAX,
    });
    return;
  }
  tv.power({
    pue: s.energy ? s.energy.pue : null,
    watts: s.watts, loadN: s.loadN, rated: s.rated, ratedN: s.ratedN,
    high: s.high, elevated: s.elevated, normal: s.normal,
    top: [...s.shown].sort((a, b) => b.power.pct - a.power.pct || b.power.w - a.power.w).slice(0, 6)
      .map((x) => ({ ...devInfo(x), ...x.power, band: powerBand(x.power.pct), color: `#${powerColor(x.power.pct, new THREE.Color()).getHexString()}` })),
    stops: POWER_STOPS, elevatedAt: POWER_ELEVATED, highAt: POWER_HIGH,
    syncedAt: lastSync,
  });
}
let home = null, anim = null;

/* ---------- Başlat ---------- */
loadHall({ site: SITE, location: LOCATION })
  .then(build)
  .catch((err) => {
    console.error(err);
    fail(`NetBox verisi alınamadı: <code>${esc(err.message || err)}</code>`);
  });

function build(data) {
  netData = data;
  const layout = buildLayout(data.racks);
  const zf = layout.bounds.z;

  buildRoom(layout, zf);
  buildRacks(layout, data);
  buildCoolers(layout);
  airflow = buildAirflow(scene, { row: layout.rows[0], racks: layout.placed, coolers: layout.coolers, zf, depth: RACK.d, room: ROOM });

  // Doğrulama: ekranda metin yok, sonuç konsola yazılır
  const checks = validate(data, layout);
  const kria = findKria(data);
  checks.push({ ok: !!kria, label: 'FPGA (AMD Kria KV260)', detail: kria ? `NetBox: ${kria.dev ? kria.dev.name : '—'} · ${kria.type.model}` : 'yok' });
  console.groupCollapsed(`NetBox doğrulama (${LOCATION}): ${checks.every((c) => c.ok) ? 'geçti' : 'uyarı var'}`);
  console.table(checks.map((c) => ({ durum: c.ok ? (c.warn ? 'not' : 'ok') : 'HATA', kontrol: c.label, ayrinti: c.detail })));
  console.groupEnd();

  // Kamera: güneydoğu-doğudan; Symmetra PX ile akü kabini yan yana, rack önleri, FPGA masası ve dışarıdaki chiller görünür
  const B = SITEBOX, cx = (B.x0 + B.x1) / 2, cy = (B.y0 + B.y1) / 2;
  const span = Math.max(B.x1 - B.x0, B.y1 - B.y0);
  home = { target: V(cx + 0.3, cy - 0.3, 0.6), pos: V(B.x1 + span * 0.85, B.y0 - span * 0.2, span * 0.95) };
  // ?cam=x,y,z,hx,hy,hz (NetBox çerçevesi, m): kamera konumu ve bakılan nokta; bir görünüme doğrudan bağlantı için
  const cam = (params.get('cam') || '').split(',').map(Number);
  const start = cam.length === 6 && cam.every(Number.isFinite) ? { pos: V(cam[0], cam[1], cam[2]), target: V(cam[3], cam[4], cam[5]) } : home;
  camera.position.copy(start.pos); controls.target.copy(start.target); controls.update();
  document.getElementById('loader').hidden = true;
  lastSync = new Date();
  renderTV();
  setInterval(syncStatus, SYNC_MS);
  window.addEventListener('focus', syncStatus);
}

/* ---------- Oda ---------- */
function buildRoom(layout, zf) {
  facility = buildFacility(scene);
  facility.pick.forEach((m) => pickables.push(m));

  // Ofis monitörü: doğu duvarında, batı duvarındaki Bitnet logosunun tam karşısında (masa hizası)
  const [da, db] = ROOMDATA.desk;
  monitor = buildMonitor(scene, { wallX: ROOMDATA.inner.x1, y: (da[1] + db[1]) / 2, z: 1.6 });
  // Çift tıklayınca kamera ekranın önüne gelir (face: nesneden izleyiciye yön, NetBox çerçevesi)
  const monInfo = { root: monitor.group, face: [-1, 0, 0.12], dist: 1.75 };
  monitor.pick.forEach((m) => { m.userData.info = monInfo; pickables.push(m); });

  // Masa üstü etiketleri (kullanıcının istediği metinler). Laptop etiketi sola, FPGA etiketi sağa açılır; üst üste binmezler.
  const tag = (text, side, [x, y, z]) => {
    const el = document.createElement('div');
    el.className = `scene-tag ${side}`;
    el.lang = 'en';
    el.innerHTML = `<span>${esc(text)}</span>`;
    const o = new CSS2DObject(el);
    o.center.set(side === 'left' ? 1 : 0, 1);     // çapa: etiketin alt köşesindeki çizginin ucu
    o.position.copy(V(x, y, z));
    scene.add(o); tags.push(o);
  };
  const [la, lb] = ROOMDATA.laptop, [qa, qb] = ROOMDATA.fpga;
  tag('Laptop (Core 7 240H & RTX5060)', 'left', [(la[0] + lb[0]) / 2, lb[1] - 0.03, la[2] + 0.25]);
  tag('FPGA (KV260)', 'right', [(qa[0] + qb[0]) / 2, (qa[1] + qb[1]) / 2, qb[2] + 0.02]);

  // Soğuk koridor delikli karoları: sıranın ön yüzünün önünde bir karo şeridi
  const pt = TX.floorTile(true);
  layout.rows.forEach((row) => {
    const xs = [...row.racks.map((r) => r.x0), ...layout.coolers.filter((c) => c.row === row).map((c) => c.x0)];
    const xe = [...row.racks.map((r) => r.x1), ...layout.coolers.filter((c) => c.row === row).map((c) => c.x1)];
    const x0 = Math.min(...xs), x1 = Math.max(...xe), len = x1 - x0;
    const yc = row.y + frontDirY(row.yaw) * (RACK.d / 2 + 0.3);
    const t = pt.clone(); t.needsUpdate = true; t.repeat.set(len / 0.6, 1);
    const m = new THREE.Mesh(new THREE.PlaneGeometry(len, 0.6), new THREE.MeshStandardMaterial({ map: t, roughness: 0.7, metalness: 0.15 }));
    m.rotation.x = -Math.PI / 2; m.position.copy(V(x0 + len / 2, yc, zf + 0.002)); m.receiveShadow = true;
    scene.add(m);
  });

  // Ana ışık: binanın üstünden, gölge veren
  const B = SITEBOX, cx = (B.x0 + B.x1) / 2, cy = (B.y0 + B.y1) / 2;
  const sun = new THREE.DirectionalLight(0xffffff, 1.4);
  sun.position.copy(V(cx + 2, cy - 3, 12));
  sun.target.position.copy(V(cx, cy, 0));
  sun.castShadow = true;
  const sh = Math.max(B.x1 - B.x0, B.y1 - B.y0) / 2 + 1.5;
  Object.assign(sun.shadow.camera, { left: -sh, right: sh, top: sh, bottom: -sh, near: 1, far: 40 });
  sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02;
  scene.add(sun, sun.target);

  // Koridor dolgu ışıkları (oda içi)
  const ys = layout.rows.map((r) => r.y);
  const aisles = [(ROOM.y0 + ys[0] - RACK.d / 2) / 2, (ys[ys.length - 1] + RACK.d / 2 + ROOM.y1) / 2];
  const ceil = zf + ROOM.h;
  aisles.forEach((ay) => [0.3, 3.0].forEach((x) => {
    const p = new THREE.PointLight(0xf2f6ff, 3, 6, 1.6);
    p.position.copy(V(x, ay, ceil - 0.3)); scene.add(p);
  }));
}

/* ---------- Rack'ler ve cihazlar ---------- */
function rackMatrix(p) {
  return new THREE.Matrix4().compose(V(p.cx, p.cy, p.z),
    new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), (p.yaw * Math.PI) / 180), new THREE.Vector3(1, 1, 1));
}
const tmp = new THREE.Matrix4(), tq = new THREE.Quaternion(), ts = new THREE.Vector3(), tp = new THREE.Vector3();
function local(x, y, z, sx, sy, sz, rotY = 0) {
  tq.setFromAxisAngle(new THREE.Vector3(0, 1, 0), rotY);
  return new THREE.Matrix4().compose(tp.set(x, y, z), tq, ts.set(sx, sy, sz));
}

function buildRacks(layout, data) {
  const P = layout.placed;
  const unit = new THREE.BoxGeometry(1, 1, 1);
  const H = RACK.h, D = RACK.d, Wd = RACK.w;

  // Kabin gövdesi: 2 yan panel + üst bant + kaide
  const parts = [
    local(-Wd / 2 + 0.01, H / 2, 0, 0.02, H, D),
    local(Wd / 2 - 0.01, H / 2, 0, 0.02, H, D),
    local(0, H - TOPBAND / 2, 0, Wd, TOPBAND, D),
    local(0, BASE / 2, 0, Wd, BASE, D),
  ];
  shellMesh = new THREE.InstancedMesh(unit, MAT.cabinet, P.length * parts.length);
  doorMesh = new THREE.InstancedMesh(unit, MAT.door, P.length * 2);
  handleMesh = new THREE.InstancedMesh(unit, MAT.handle, P.length);
  let si = 0;
  P.forEach((p, ri) => {
    const R = rackMatrix(p);
    p.matrix = R;
    parts.forEach((L) => { shellMesh.setMatrixAt(si, tmp.multiplyMatrices(R, L)); shellOwner[si++] = ri; });
    // İsim plakası (kabinin üzerindeki fiziksel etiket)
    const plate = new THREE.Mesh(new THREE.PlaneGeometry(0.22, 0.045), new THREE.MeshBasicMaterial({ map: TX.namePlate(p.name), toneMapped: false }));
    plate.applyMatrix4(tmp.multiplyMatrices(R, local(0, H - TOPBAND / 2, D / 2 + 0.001, 1, 1, 1)));
    world.add(plate);
  });
  shellMesh.castShadow = shellMesh.receiveShadow = true;
  handleMesh.castShadow = true;
  doorMesh.renderOrder = 2;
  doorMesh.frustumCulled = handleMesh.frustumCulled = false;
  world.add(shellMesh, doorMesh, handleMesh);
  pickables.push(shellMesh);

  // Cihazlar: (U yüksekliği, tür) başına bir InstancedMesh
  const byRack = new Map();
  data.devices.forEach((d) => {
    if (!d.rack) return;
    if (!byRack.has(d.rack.id)) byRack.set(d.rack.id, []);
    byRack.get(d.rack.id).push(d);
  });
  const groups = new Map();
  rackRecs = P.map((p) => {
    const rec = { p, mounted: [] };
    (byRack.get(p.rack.id) || []).forEach((d) => {
      const t = data.typeById.get(d.device_type.id) || {};
      if (d.position == null || !t.u_height) return;
      const du = t.u_height;
      const rn = ((d.role && d.role.name) || '').toLowerCase();
      const kind = rn.includes('network') || rn.includes('switch') ? 'switch' : 'server';
      const key = `${du}|${kind}`;
      if (!groups.has(key)) groups.set(key, { du, kind, list: [] });
      const rear = d.face && d.face.value === 'rear';
      const depth = t.is_full_depth === false ? 0.45 : 0.74;
      const y = BASE + (d.position - 1) * U + (du * U) / 2;
      const z = rear ? -(FRONT_Z - depth / 2) : FRONT_Z - depth / 2;
      const devM = new THREE.Matrix4().multiplyMatrices(p.matrix, local(0, y, z, 1, 1, 1, rear ? Math.PI : 0));
      const item = {
        dev: d, rack: rec, du, depth, state: devState(d), baseM: devM,
      };
      setDevicePose(item, 0);
      groups.get(key).list.push(item);
      rec.mounted.push(item);
    });
    return rec;
  });
  setDoors(DOOR_OPEN);

  const tint = new THREE.Color(DEVICE_TINT), offTint = new THREE.Color(OFF_TINT);
  groups.forEach((g) => {
    const tx = TX.deviceFront(g.du, g.kind);
    const front = new THREE.MeshStandardMaterial({
      map: tx.map, emissiveMap: tx.emissive, emissive: 0xffffff, emissiveIntensity: 1.4,
      roughness: 0.55, metalness: 0.35, envMapIntensity: 0.5,
    });
    // Kutu yüzleri: +x, −x, +y, −y, +z (ön), −z (arka)
    // Kapalı cihazın panel LED'leri söner: ışıma örnek başına instLed (1 açık, 0 kapalı) ile çarpılır
    front.onBeforeCompile = (sh) => {
      sh.vertexShader = sh.vertexShader
        .replace('#include <common>', '#include <common>\nattribute float instLed;\nvarying float vLed;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvLed = instLed;');
      sh.fragmentShader = sh.fragmentShader
        .replace('#include <common>', '#include <common>\nvarying float vLed;')
        .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance *= vLed;');
    };
    const geo = new THREE.BoxGeometry(DEV_W, g.du * U - 0.0015, 1);
    geo.setAttribute('instLed', new THREE.InstancedBufferAttribute(new Float32Array(g.list.length), 1));
    const mesh = new THREE.InstancedMesh(geo, [MAT.devSide, MAT.devSide, MAT.devSide, MAT.devSide, front, MAT.devSide], g.list.length);
    g.list.forEach((it, i) => { it.mesh = mesh; it.idx = i; it.key = devItems.length; mesh.setMatrixAt(i, it.matrix); devItems.push(it); });
    mesh.receiveShadow = true;
    devRecs.set(mesh, g.list);
    pickables.push(mesh);
    world.add(mesh);
  });
  buildStatusLeds();
  buildPowerPlates();
  devItems.forEach(applyState);
  flushState();
  updatePower();
}

/* ---------- Status: cihaz başına açık/kapalı LED'i ---------- */
function buildStatusLeds() {
  const n = devItems.length;
  statusLeds = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial({ toneMapped: false }), n);
  const pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
  const v = new THREE.Vector3();
  devItems.forEach((it, i) => {
    it.ledIdx = i;
    statusLeds.setMatrixAt(i, it.ledMatrix);
    v.setFromMatrixPosition(it.ledMatrix);
    pos[i * 3] = v.x; pos[i * 3 + 1] = v.y; pos[i * 3 + 2] = v.z;
  });
  statusLeds.setColorAt(0, LED_ON);
  // Işık halesi: açık LED'ler uzaktan da seçilsin (kapalıda siyah = görünmez)
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  statusHalo = new THREE.Points(geo, new THREE.PointsMaterial({
    size: 0.14, map: glowTexture(), vertexColors: true, transparent: true, depthWrite: false,
    blending: THREE.AdditiveBlending, sizeAttenuation: true,
  }));
  statusHalo.renderOrder = 6;
  statusLeds.visible = statusHalo.visible = false;
  world.add(statusLeds, statusHalo);
}
function glowTexture() {
  const S = 64, c = document.createElement('canvas'); c.width = c.height = S;
  const g = c.getContext('2d'), grd = g.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2);
  grd.addColorStop(0, 'rgba(255,255,255,1)'); grd.addColorStop(0.25, 'rgba(255,255,255,0.6)'); grd.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grd; g.fillRect(0, 0, S, S);
  return new THREE.CanvasTexture(c);
}
const tintOn = new THREE.Color(DEVICE_TINT), tintOff = new THREE.Color(OFF_TINT);
/** Bir cihazın açık/kapalı görünümünü uygular (gövde tonu, panel LED'leri, durum LED'i ve halesi). */
function applyState(it) {
  const s = it.state;
  // Kapalı: koyu gövde; out of service: gövde normal (enerjili) ama disk/panel LED'leri sönük
  it.mesh.setColorAt(it.idx, s === 'off' ? tintOff : tintOn);
  it.mesh.geometry.attributes.instLed.array[it.idx] = s === 'on' ? 1 : 0;
  statusLeds.setColorAt(it.ledIdx, s === 'on' ? LED_ON : s === 'fault' ? LED_FAULT : LED_OFF);
  (s === 'on' ? LED_ON : s === 'fault' ? LED_FAULT : HALO_OFF).toArray(statusHalo.geometry.attributes.color.array, it.ledIdx * 3);
  faultItems = devItems.filter((x) => x.state === 'fault');
  placeDevice(it);
}
function flushState() {
  devRecs.forEach((_, mesh) => { mesh.instanceColor.needsUpdate = true; mesh.geometry.attributes.instLed.needsUpdate = true; });
  statusLeds.instanceColor.needsUpdate = true;
  statusHalo.geometry.attributes.color.needsUpdate = true;
}
/** NetBox'taki durumu okuyup değişen cihazları günceller. */
let syncing = false;
async function syncStatus() {
  if (syncing || !netData) return;
  syncing = true;
  try {
    const devs = await loadDevices(netData.loc, netData.racks);
    const byId = new Map(devs.map((d) => [d.id, d]));
    let changed = 0;
    devItems.forEach((it) => {
      const d = byId.get(it.dev.id);
      if (!d) return;
      const st = devState(d);
      it.dev = d;
      if (st !== it.state) { it.state = st; applyState(it); changed++; }
    });
    if (changed) { flushState(); console.info(`NetBox durum senkronizasyonu: ${changed} cihaz değişti`); }
    updatePower();
    lastSync = new Date();
    renderTV();
  } catch (err) {
    console.warn('NetBox durum senkronizasyonu başarısız:', err.message || err);
  } finally {
    syncing = false;
  }
}
/* ---------- Power: cihaz başına güç yüzdesi (anlık çekiş / anma gücü) ---------- */
// Renk skalası: yeşil → sarı → turuncu → kırmızı (ColorBrewer RdYlGn), eşikler sektör pratiğinden:
// %70 üstü dikkat, %80 üstü yüksek (Device42 infeed çubukları, Grafana varsayılan eşiği). Sarı ile kırmızı
// açıklıkta da ayrışır; renk körlüğünde de sıra okunur.
const POWER_ELEVATED = 0.7, POWER_HIGH = 0.8;
const POWER_STOPS = [[0, '#1a9850'], [0.5, '#66bd63'], [0.7, '#fee08b'], [0.8, '#fdae61'], [0.9, '#f46d43'], [1, '#d73027']];
// Cihaz gücü: NetBox power_draw_w (kaynağı: simulations/netbox_tools/seed_power_demo.py). Arayüzde "demo" yazılmaz.
const powerStops = POWER_STOPS.map(([t, c]) => [t, new THREE.Color(c)]);
const powerBand = (p) => (p >= POWER_HIGH ? 'high' : p >= POWER_ELEVATED ? 'elevated' : 'normal');
function powerColor(p, out) {
  const t = Math.min(1, Math.max(0, p));
  for (let i = 1; i < powerStops.length; i++) {
    const [t1, c1] = powerStops[i];
    if (t <= t1) { const [t0, c0] = powerStops[i - 1]; return out.copy(c0).lerp(c1, (t - t0) / (t1 - t0)); }
  }
  return out.copy(powerStops[powerStops.length - 1][1]);
}
let powerPlates = null;
const ZERO = new THREE.Matrix4().makeScale(0, 0, 0);
/** Her cihazın ön ve arka yüzünde, yüzün biraz önünde ince renkli panel (yalnızca Power açıkken görünür). */
/* Out of service cihaz kızağından ön yüzü yönünde dışarı çekilmiş durur (arka yüze takılıysa arka koridora) */
const FAULT_PULL = 0.28; // m
/** Cihazın gövde ve durum LED'i matrislerini, kızaktan çekilme miktarına (m) göre hesaplar. */
function setDevicePose(it, pull) {
  it.pull = pull;
  it.devM = it.baseM.clone().multiply(local(0, 0, pull, 1, 1, 1));
  it.matrix = it.devM.clone().multiply(local(0, 0, 0, 1, 1, it.depth));
  // Durum LED'i: ön panelin sol kulağında, U yüksekliğinin ortasında
  it.ledMatrix = it.devM.clone().multiply(local(-DEV_W / 2 + 0.03, 0, it.depth / 2 + 0.002, 0.018, 0.011, 0.004));
}
const ledPos = new THREE.Vector3();
/** Durum değişince cihazı yerine iter / dışarı çeker; sahnedeki örnekleri günceller. */
function placeDevice(it) {
  const pull = it.state === 'fault' ? FAULT_PULL : 0;
  if (pull === it.pull) return;
  setDevicePose(it, pull);
  it.mesh.setMatrixAt(it.idx, it.matrix);
  it.mesh.instanceMatrix.needsUpdate = true;
  it.mesh.computeBoundingSphere();
  statusLeds.setMatrixAt(it.ledIdx, it.ledMatrix);
  statusLeds.instanceMatrix.needsUpdate = true;
  ledPos.setFromMatrixPosition(it.ledMatrix).toArray(statusHalo.geometry.attributes.position.array, it.ledIdx * 3);
  statusHalo.geometry.attributes.position.needsUpdate = true;
}

function buildPowerPlates() {
  powerPlates = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1),
    new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.93, toneMapped: false, depthWrite: false }), devItems.length * 2);
  powerPlates.renderOrder = 3;
  powerPlates.frustumCulled = false;
  powerPlates.visible = false;
  powerPlates.setColorAt(0, new THREE.Color());
  devItems.forEach((it, i) => {
    it.plateIdx = i * 2;
    const w = DEV_W - 0.006, h = it.du * U - 0.004, z = it.depth / 2 + 0.0012;
    it.plateM = [
      it.baseM.clone().multiply(local(0, 0, z, w, h, 1)),
      it.baseM.clone().multiply(local(0, 0, -z, w, h, 1, Math.PI)),
    ];
  });
  world.add(powerPlates);
}
const pc = new THREE.Color();
/* ---------- Utilization: cihaz başına meşguliyet oranı (NetBox utilization_pct) ---------- */
// Renk skalası: açık sarı → yeşil → mavi (ColorBrewer YlGnBu, sıralı). Power'ın yeşil-kırmızısından ayrı olsun diye
// başka bir skala; %80 üstü "yüksek" eşiği Power ile aynı.
const UTIL_HIGH = 0.8;
const UTIL_STOPS = [[0, '#ffffcc'], [0.25, '#a1dab4'], [0.5, '#41b6c4'], [0.75, '#2c7fb8'], [1, '#253494']];
const utilStops = UTIL_STOPS.map(([t, c]) => [t, new THREE.Color(c)]);
function utilColor(p, out) {
  const t = Math.min(1, Math.max(0, p));
  for (let i = 1; i < utilStops.length; i++) {
    const [t1, c1] = utilStops[i];
    if (t <= t1) { const [t0, c0] = utilStops[i - 1]; return out.copy(c0).lerp(c1, (t - t0) / (t1 - t0)); }
  }
  return out.copy(utilStops[utilStops.length - 1][1]);
}
/** Paneller Power ve Utilization için ortak: en son açılan filtre hangisiyse ona göre boyanır. */
const PLATE_FILTERS = ['power', 'utilization', 'carbon', 'temperature'];
const plateMode = () => [...activeFilters].reverse().find((k) => PLATE_FILTERS.includes(k)) || null;

/* ---------- Carbon: odanın toplam elektriğinden (PUE dahil) saatlik CO₂ ---------- */
// Girdiler NetBox lokasyon alanlarında (simulations/netbox_tools/seed_pue.py); IT load canlı (açık cihazların power_draw_w):
//   tesis gücü = IT + IT/COP (soğutma) + IT·(1/η − 1) (UPS kaybı) + sabit tüketim;  PUE = tesis / IT
//   CO₂ (kg/h) = tesis gücü (kW) × katsayı (Türkiye 0,469). Cihaz payı: kendi watt'ı × PUE × katsayı (toplamları odaya eşit).
function energyOf(itW) {
  const p = energyParams(netData.loc);
  if (!p || !(itW > 0)) return null;
  const it = itW / 1000, cooling = it / p.cop, ups = it * (1 / p.ups - 1);
  const facility = it + cooling + ups + p.fixedKw;
  return { ...p, it, cooling, ups, facility, pue: facility / it, kgh: facility * p.co2 };
}
// Renk skalası: cihaz başına kg/saat, 0 → 0,6 (cihazların ~%98i 0,6 altında; iki 4-sunuculu kasa 0,66 ve 0,88 en koyu renkte). ColorBrewer BuPu,
// Power (yeşil-kırmızı) ve Utilization (sarı-mavi) ile karışmasın diye mor.
const CARBON_MAX = 0.6;
const CARBON_STOPS = [[0, '#edf8fb'], [0.25, '#b3cde3'], [0.5, '#8c96c6'], [0.75, '#8856a7'], [1, '#810f7c']];
const carbonStops = CARBON_STOPS.map(([t, c]) => [t, new THREE.Color(c)]);
function carbonColor(kgh, out) {
  const t = Math.min(1, Math.max(0, kgh / CARBON_MAX));
  for (let i = 1; i < carbonStops.length; i++) {
    const [t1, c1] = carbonStops[i];
    if (t <= t1) { const [t0, c0] = carbonStops[i - 1]; return out.copy(c0).lerp(c1, (t - t0) / (t1 - t0)); }
  }
  return out.copy(carbonStops[carbonStops.length - 1][1]);
}

/* ---------- Temperature: cihaz giriş (ön yüz) ve çıkış (arka yüz) hava sıcaklığı, canlı model ---------- */
// Kaynak: results_exporter/thermal.py (CFD kabin önü profili + soğutucu üfleme + fan hava akışı); 15 s'de bir okunur.
// Sınırlar ASHRAE TC 9.9: önerilen giriş en çok 27 °C, izin verilen (A1) 32 °C. Kural giriş havası içindir.
// Renk skalası 15–40 °C, ColorBrewer RdYlBu (ters): soğuk mavi, 27 °C sarı, sıcak kırmızı. Çıkış havası da aynı skalada.
const TEMP_REC = 27, TEMP_ALLOW = 32, TEMP_LO = 15, TEMP_HI = 40;
const tT = (c) => (c - TEMP_LO) / (TEMP_HI - TEMP_LO);
const TEMP_STOPS = [[0, '#4575b4'], [tT(21), '#91bfdb'], [tT(TEMP_REC), '#fee090'], [tT(TEMP_ALLOW), '#fc8d59'], [1, '#d73027']];
const tempStops = TEMP_STOPS.map(([t, c]) => [t, new THREE.Color(c)]);
const tempBand = (c) => (c > TEMP_ALLOW ? 'crit' : c > TEMP_REC ? 'warn' : 'ok');
function tempColor(c, out) {
  const t = Math.min(1, Math.max(0, tT(c)));
  for (let i = 1; i < tempStops.length; i++) {
    const [t1, c1] = tempStops[i];
    if (t <= t1) { const [t0, c0] = tempStops[i - 1]; return out.copy(c0).lerp(c1, (t - t0) / (t1 - t0)); }
  }
  return out.copy(tempStops[tempStops.length - 1][1]);
}
const THERMAL_MS = 15000;
const thermal = { data: null, at: 0, err: null, timer: null };
async function pollThermal() {
  try {
    thermal.data = await loadThermalState(); thermal.at = Date.now(); thermal.err = null;
  } catch (err) {
    thermal.err = err; console.warn('Sıcaklık verisi alınamadı:', err.message || err);
  }
  updatePower(); renderTV();
}
function setThermalPolling(on) {
  clearInterval(thermal.timer); thermal.timer = null;
  if (on) { pollThermal(); thermal.timer = setInterval(pollThermal, THERMAL_MS); }
}

/** Cihazların güç ve meşguliyet verisini NetBox kaydından hesaplar ve panelleri günceller.
 *  Kapalı/arızalı/verisiz cihazda panel yok. */
function updatePower() {
  if (!powerPlates) return;
  const mode = plateMode();
  devItems.forEach((it) => {
    const w = powerDraw(it.dev), rated = netData.ratedById.get(it.dev.id);
    it.power = it.state === 'on' && w != null && rated ? { w, rated, pct: w / rated } : null;
  });
  // Carbon renkleri için oda PUE'su (IT load değiştikçe yeniden hesaplanır)
  const en = mode === 'carbon' ? energyOf(devItems.reduce((a, x) => a + (x.power ? x.power.w : 0), 0)) : null;
  // Sıcaklık: yalnızca açık ve güç verisi olan cihazlar (model de yalnızca onlar için değer üretir); veri 60 s'den eskiyse gösterilmez
  const td = thermal.data && Date.now() - thermal.at < 60000 ? thermal.data.devices : null;
  devItems.forEach((it) => {
    const u = utilization(it.dev);
    it.util = it.state === 'on' && u != null ? u : null;
    const tv0 = td && it.power ? td[String(it.dev.id)] : null;
    it.temp = tv0 ? { inlet: tv0.inlet, exhaust: tv0.exhaust } : null;
    const show = mode === 'utilization' ? it.util != null : mode === 'carbon' ? !!en && it.power != null
      : mode === 'temperature' ? !!it.temp : it.power != null;
    for (let k = 0; k < 2; k++) {
      if (show) {
        powerPlates.setMatrixAt(it.plateIdx + k, it.plateM[k]);
        powerPlates.setColorAt(it.plateIdx + k, mode === 'utilization' ? utilColor(it.util, pc)
          : mode === 'carbon' ? carbonColor((it.power.w / 1000) * en.pue * en.co2, pc)
          : mode === 'temperature' ? tempColor(k === 0 ? it.temp.inlet : it.temp.exhaust, pc) : powerColor(it.power.pct, pc));
      } else {
        powerPlates.setMatrixAt(it.plateIdx + k, ZERO);
      }
    }
  });
  powerPlates.instanceMatrix.needsUpdate = true;
  powerPlates.instanceColor.needsUpdate = true;
  powerPlates.visible = !!mode;
}

/* ---------- Filtreler (sol menü): Status, Power, Utilization, Carbon, Temperature ---------- */
const FILTERS = {
  status: (on) => { if (statusLeds) statusLeds.visible = statusHalo.visible = on; },
  power: () => updatePower(),
  utilization: () => updatePower(),
  carbon: () => updatePower(),
  temperature: (on) => { setThermalPolling(on); updatePower(); },
};
Object.keys(FILTERS).forEach((key) => {
  const b = document.getElementById(`${key}-btn`);
  b.addEventListener('click', () => {
    const on = b.getAttribute('aria-pressed') !== 'true';
    b.setAttribute('aria-pressed', String(on));
    const i = activeFilters.indexOf(key);
    if (i >= 0) activeFilters.splice(i, 1);
    if (on) activeFilters.push(key);
    FILTERS[key](on);
    renderTV();
    if (on) syncStatus();
  });
});

/* Kabin kapıları açık: ön kapı sol menteşeden soğuk koridora, arka kapı sağ menteşeden sıcak koridora */
function setDoors(a) {
  const D = RACK.d, Wd = RACK.w, doorH = RACK.h - BASE - TOPBAND, dw = Wd - 0.04, yc = BASE + doorH / 2;
  rackRecs.forEach((rec, ri) => {
    const F = rec.p.matrix.clone().multiply(local(-Wd / 2 + 0.02, 0, D / 2 - 0.008, 1, 1, 1, -a));
    doorMesh.setMatrixAt(ri * 2, tmp.multiplyMatrices(F, local(dw / 2, yc, 0, dw, doorH, 0.012)));
    handleMesh.setMatrixAt(ri, tmp.multiplyMatrices(F, local(dw - 0.04, BASE + doorH * 0.55, 0.016, 0.02, 0.16, 0.02)));
    const Bk = rec.p.matrix.clone().multiply(local(Wd / 2 - 0.02, 0, -D / 2 + 0.008, 1, 1, 1, -a));
    doorMesh.setMatrixAt(ri * 2 + 1, tmp.multiplyMatrices(Bk, local(-dw / 2, yc, 0, dw, doorH, 0.012)));
  });
  doorMesh.instanceMatrix.needsUpdate = true;
  handleMesh.instanceMatrix.needsUpdate = true;
}

function buildCoolers(layout) {
  coolersData = layout.coolers;
  const tx = TX.coolerFront();
  const front = new THREE.MeshStandardMaterial({ map: tx.map, emissiveMap: tx.emissive, emissive: 0xffffff, emissiveIntensity: 1.2, roughness: 0.6, metalness: 0.2 });
  const geo = new THREE.BoxGeometry(COOLER.w - 0.004, COOLER.h, COOLER.d);
  coolerMesh = new THREE.InstancedMesh(geo, [MAT.coolerSide, MAT.coolerSide, MAT.coolerSide, MAT.coolerSide, front, front], coolersData.length);
  coolersData.forEach((c, i) => {
    coolerMesh.setMatrixAt(i, tmp.multiplyMatrices(rackMatrix({ cx: c.cx, cy: c.cy, z: c.z, yaw: c.yaw }), local(0, COOLER.h / 2, 0, 1, 1, 1)));
  });
  coolerMesh.castShadow = coolerMesh.receiveShadow = true;
  world.add(coolerMesh);
  pickables.push(coolerMesh);
}

function findKria(data) {
  for (const d of data.devices) {
    const t = data.typeById.get(d.device_type.id);
    if (t && /kria/i.test(t.model)) return { dev: d, type: t };
  }
  for (const t of data.typeById.values()) if (/kria/i.test(t.model)) return { dev: null, type: t };
  return null;
}

/* ---------- Gezinme: çift tıkla nesneye odaklan, Esc/Home ile genel görünüm ---------- */
const ray = new THREE.Raycaster();
const ndc = new THREE.Vector2();
function pickPoint(e) {
  const r = renderer.domElement.getBoundingClientRect();
  ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ndc, camera);
  const hit = ray.intersectObjects(pickables, false)[0];
  if (!hit) return null;
  if (devRecs.has(hit.object)) {
    const it = devRecs.get(hit.object)[hit.instanceId];
    return { c: new THREE.Vector3().setFromMatrixPosition(it.matrix), d: 1.4, yaw: it.rack.p.yaw };
  }
  if (hit.object === shellMesh) {
    const p = rackRecs[shellOwner[hit.instanceId]].p;
    return { c: new THREE.Vector3().setFromMatrixPosition(p.matrix).add(new THREE.Vector3(0, 1.1, 0)), d: 3.0, yaw: p.yaw };
  }
  if (hit.object === coolerMesh) {
    const c = coolersData[hit.instanceId];
    return { c: V(c.cx, c.cy, c.z + 1.0), d: 2.6, yaw: c.yaw };
  }
  const info = hit.object.userData.info;
  const box = new THREE.Box3().setFromObject(info ? info.root : hit.object);
  return { c: box.getCenter(new THREE.Vector3()), d: info && info.dist || Math.max(1.0, box.getSize(new THREE.Vector3()).length() * 1.4), yaw: null, face: info && info.face };
}
renderer.domElement.addEventListener('dblclick', (e) => {
  const p = pickPoint(e);
  if (!p) return;
  const dir = p.face ? V(...p.face).normalize() : p.yaw == null ? camera.position.clone().sub(controls.target).normalize() : V(0.35, frontDirY(p.yaw), 0.25).normalize();
  animateTo(p.c, p.c.clone().add(dir.multiplyScalar(p.d)));
});
window.addEventListener('keydown', (e) => {
  // Esc önce modalı, sonra kabin panelini kapatır; ikisi de kapalıysa genel görünüme döner
  if (e.key === 'Escape' && panel.escape()) return;
  if ((e.key === 'Escape' || e.key === 'Home') && home) animateTo(home.target.clone(), home.pos.clone());
});

/* ---------- Kabin paneli: tek tıkla kabin açılır; parlama yalnızca paneldeki listede gezinirken, cihazın ön yüzünde ---------- */
const HL = 0x5ee0cf;
// Ön yüz parlaması: ön panelin hemen önünde ince bir plaka + kenar çizgisi (gövde/arka yüz boyanmaz, derinlik testi açık)
const hoverMat = new THREE.MeshBasicMaterial({ color: HL, transparent: true, opacity: 0.4, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false, polygonOffset: true, polygonOffsetFactor: -2 });
const hoverFace = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), hoverMat);
hoverFace.add(new THREE.LineSegments(new THREE.EdgesGeometry(hoverFace.geometry), new THREE.LineBasicMaterial({ color: HL, toneMapped: false })));
const rackOutline = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(1, 1, 1)), new THREE.LineBasicMaterial({ color: HL, transparent: true, opacity: 0.9, toneMapped: false }));
[hoverFace, rackOutline].forEach((o) => { o.matrixAutoUpdate = false; o.visible = false; o.renderOrder = 8; scene.add(o); });
hoverFace.children[0].renderOrder = 8;
function setHover(k) {
  const it = k == null ? null : devItems[k];
  hoverFace.visible = !!it;
  // devM cihazın ön yüzü +z yönünde olacak şekilde döndürülmüş (arka yüze takılı cihazda da); Power plakasının (+1,2 mm) önünde
  if (it) hoverFace.matrix.copy(it.devM).multiply(local(0, 0, it.depth / 2 + 0.004, DEV_W + 0.006, it.du * U + 0.002, 1));
}
const panel = createRackPanel(stage, {
  onHover: setHover,
  getDetail: deviceDetail,
  onClose: () => { rackOutline.visible = false; setHover(null); },
});
function openRack(rec) {
  const s = roomSummary();
  panel.show(s.racks[rackRecs.indexOf(rec)]);
  rackOutline.matrix.copy(rec.p.matrix).multiply(local(0, RACK.h / 2, 0, RACK.w + 0.03, RACK.h + 0.03, RACK.d + 0.03));
  rackOutline.visible = true;
}
/** Fare altındaki tıklanabilir nesne: { rack } (kabin gövdesi veya içindeki cihaz; cihaz tek başına seçilmez)
 *  ya da { card } (InRow, UPS, akü kabini, chiller: yalnızca ad); yoksa null. */
function sceneHit(e) {
  const r = renderer.domElement.getBoundingClientRect();
  ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ndc, camera);
  const hit = ray.intersectObjects(pickables, false)[0];
  if (!hit) return null;
  if (devRecs.has(hit.object)) return { rack: devRecs.get(hit.object)[hit.instanceId].rack };
  if (hit.object === shellMesh) return { rack: rackRecs[shellOwner[hit.instanceId]] };
  if (hit.object === coolerMesh) return { card: `InRow cooler ${coolersData[hit.instanceId].name}` };
  const info = hit.object.userData.info;
  return info && info.card ? { card: info.card } : null;
}
// NetBox'ta kaydı olmayan oda ekipmanı: kartta yalnızca ad (Room Infrastructure sayfası 2026-12-03'te kaldırıldı, bağlantı da gitti)
function openCard(title) {
  rackOutline.visible = false; setHover(null);
  panel.showCard({ title });
}
// Tıklama ile sürükleme ayrımı: 5 px'ten az hareket ve kısa basış tıklamadır (OrbitControls sürüklemesi panel açmaz)
let down = null;
renderer.domElement.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY, t: performance.now() }; });
renderer.domElement.addEventListener('pointerup', (e) => {
  if (!down || e.button !== 0) { down = null; return; }
  const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y), dt = performance.now() - down.t;
  down = null;
  if (moved > 5 || dt > 500 || !netData) return;
  const h = sceneHit(e);
  if (h && h.rack) openRack(h.rack); else if (h) openCard(h.card); else panel.hide();
});
// 3B'de yalnızca el imleci (tıklanabilir kabin veya ekipman); parlama ve satır vurgusu yok
let moveEv = null;
renderer.domElement.addEventListener('pointermove', (e) => { if (!down) moveEv = e; });
renderer.domElement.addEventListener('pointerleave', () => { moveEv = null; renderer.domElement.style.cursor = ''; });
function hoverFrame() {
  if (!moveEv || !netData) return;
  renderer.domElement.style.cursor = sceneHit(moveEv) ? 'pointer' : '';
  moveEv = null;
}
function animateTo(target, pos) {
  anim = { t0: performance.now(), dur: 750, fromT: controls.target.clone(), fromP: camera.position.clone(), toT: target, toP: pos };
}

/* ---------- Döngü ---------- */
function resize() {
  const w = stage.clientWidth, h = stage.clientHeight;
  renderer.setSize(w, h, false);
  labelRenderer.setSize(w, h);
  camera.aspect = w / Math.max(1, h); camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(stage);
resize();

const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  const dt = Math.min(0.05, clock.getDelta());
  if (facility) facility.update(dt);
  if (airflow) airflow.update(dt);
  if (monitor) {
    // Duvar gibi: kamera doğu duvarının dışındayken monitör de (duvarla birlikte) gizlenir
    monitor.group.visible = camera.position.x < ROOMDATA.inner.x1;
    monitor.tick();
  }
  if (statusHalo && statusHalo.visible) {
    const now = performance.now();
    statusHalo.material.opacity = 0.75 + 0.25 * Math.sin(now / 380);
    if (faultItems.length) {
      // Out of service: kırmızı ışık yanıp söner (~1,2 Hz)
      const k = 0.15 + 0.85 * (0.5 + 0.5 * Math.sin(now / 130));
      const arr = statusHalo.geometry.attributes.color.array;
      faultItems.forEach((it) => { arr[it.ledIdx * 3] = LED_FAULT.r * k; arr[it.ledIdx * 3 + 1] = LED_FAULT.g * k; arr[it.ledIdx * 3 + 2] = LED_FAULT.b * k; });
      statusHalo.geometry.attributes.color.needsUpdate = true;
    }
  }
  if (anim) {
    zoom.reset();
    const k = Math.min(1, (performance.now() - anim.t0) / anim.dur), e = ease(k);
    controls.target.lerpVectors(anim.fromT, anim.toT, e);
    camera.position.lerpVectors(anim.fromP, anim.toP, e);
    if (k >= 1) anim = null;
  }
  hoverFrame();
  if (hoverFace.visible) hoverMat.opacity = 0.3 + 0.15 * Math.sin(performance.now() / 260);
  zoom.tick();
  controls.update();
  renderer.render(scene, camera);
  // Etiket yazısı uzaklıkla küçülür (nesne gibi); okunamayacak kadar küçülünce gizlenir
  tags.forEach((o) => {
    const d = camera.position.distanceTo(o.position);
    const px = Math.min(TAG_PX, TAG_PX * TAG_NEAR / d);
    o.element.style.setProperty('--fs', `${px.toFixed(2)}px`);
    o.element.style.visibility = px < TAG_MIN_PX || tagHidden(o, d) ? 'hidden' : '';
  });
  labelRenderer.render(scene, camera);
});

function fail(html) {
  const m = document.getElementById('loader');
  m.hidden = false; m.classList.add('err'); m.innerHTML = `<div>${html}</div>`;
}
