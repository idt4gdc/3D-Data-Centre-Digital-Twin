// NetBox okuyucu ve doğrulama. Tarayıcı yalnızca netbox_server.py proxy'sine (../netbox/api/dcim/...) gider;
// token sunucuda kalır. Yollar sayfaya göre göreli: uygulama bir alt yolda yayınlansa da çalışır.
const PROXY = '../netbox';
const BASE = `${PROXY}/api/dcim/`;

// NetBox yeniden başlarken ara sıra 5xx dönebiliyor: salt okunur GET olduğu için kısa beklemeyle 2 kez daha dener.
async function fetchRetry(url, tries = 3) {
  for (let i = 1; ; i++) {
    try {
      const r = await fetch(url, { cache: 'no-store' });
      if (r.status < 500 || i >= tries) return r;
    } catch (err) { if (i >= tries) throw err; }
    await new Promise((res) => setTimeout(res, 600 * i));
  }
}

async function getAll(path) {
  let out = [];
  let url = BASE + path;
  while (url) {
    const r = await fetchRetry(url);
    let j = {};
    try { j = await r.json(); } catch (_) { /* gövde JSON değil */ }
    if (!r.ok) throw new Error(j.error || j.detail || `HTTP ${r.status} (${url})`);
    if (out.count == null) out.count = j.count;
    out = Object.assign(out.concat(j.results || []), { count: out.count });
    if (j.next) { const u = new URL(j.next); url = PROXY + u.pathname + u.search; } else url = null;
  }
  return out;
}

export const cf = (o, k) => (o && o.custom_fields ? o.custom_fields[k] : null);

/** Gerçek oda kabini mi (K1–K4): NetBox rack alanı provenance "Gerçek: …" ile başlar. */
export const isRealRack = (r) => String(cf(r, 'provenance') || '').startsWith('Gerçek');

/**
 * NetBox lokasyonunu (site "idt-bitnet", lokasyon "Bitnet odası") okur ve yalnızca gerçek odanın
 * kabinlerini (provenance "Gerçek") ve bu kabinlerdeki cihazları döndürür.
 */
export async function loadHall({ site, location }) {
  const locs = await getAll(`locations/?site=${encodeURIComponent(site)}&limit=200`);
  const loc = locs.find((l) => l.name === location);
  if (!loc) {
    throw new Error(`NetBox'ta site "${site}" altında "${location}" lokasyonu yok. Mevcut: ${locs.map((l) => l.name).join(', ') || '—'}`);
  }
  const [allRacks, types] = await Promise.all([
    getAll(`racks/?location_id=${loc.id}&limit=1000`),
    getAll('device-types/?limit=1000'),
  ]);
  const racks = allRacks.filter(isRealRack);
  if (!racks.length) throw new Error(`"${location}" içinde provenance "Gerçek" olan kabin yok.`);
  const [devices, ports] = await Promise.all([
    loadDevices(loc, racks),
    // Yalnızca gereken alanlar: tam güç portu kaydı (kablo yolu vb.) NetBox'ta ~25 kat yavaş, yük altında proxy zaman aşımına düşüyordu
    getAll(`power-ports/?${racks.map((r) => 'rack_id=' + r.id).join('&')}&fields=id,device,maximum_draw&limit=1000`),
  ]);
  const typeById = new Map(types.map((t) => [t.id, t]));
  // Cihazın anma gücü (W): güç portlarının en büyük maximum_draw değeri (yedekli PSU'lar toplanmaz)
  const ratedById = new Map();
  ports.forEach((p) => {
    if (p.device && p.maximum_draw) ratedById.set(p.device.id, Math.max(ratedById.get(p.device.id) || 0, p.maximum_draw));
  });
  return { loc, racks, allRacks, devices, typeById, ratedById };
}

/** Cihazın anlık güç çekişi (W), NetBox cihaz alanı power_draw_w; yoksa null. */
export const powerDraw = (d) => {
  const v = cf(d, 'power_draw_w');
  return Number.isFinite(v) && v >= 0 ? v : null;
};

/** Cihazın meşguliyet oranı (0–1), NetBox cihaz alanı utilization_pct (0–100); yoksa null.
 *  Kaynağı: simulations/netbox_tools/seed_utilization.py (power_draw_w'dan geri hesap). */
export const utilization = (d) => {
  const v = cf(d, 'utilization_pct');
  return Number.isFinite(v) && v >= 0 && v <= 100 ? v / 100 : null;
};

/** Lokasyonun enerji alanları (NetBox, seed_pue.py): CO₂ katsayısı, soğutma COP, UPS verimi, sabit tüketim (kW).
 *  Biri eksik ya da geçersizse null (o zaman PUE ve CO₂ gösterilmez, tahmin yapılmaz). */
export function energyParams(loc) {
  const n = (k) => { const v = Number(cf(loc, k)); return cf(loc, k) != null && Number.isFinite(v) ? v : null; };
  const p = { co2: n('co2_kg_per_kwh'), cop: n('cooling_cop'), ups: n('ups_efficiency'), fixedKw: n('fixed_overhead_kw') };
  return p.co2 > 0 && p.cop > 0 && p.ups > 0 && p.ups <= 1 && p.fixedKw >= 0 ? p : null;
}

/** Cihazın güç girişleri ve kablonun öbür ucu (PDU + priz). Yalnızca gereken alanlar istenir (tam kayıt yavaş).
 *  Her giriş: { port, maxW, pdu, outlet }; kablo yoksa pdu/outlet null. */
export async function loadPowerFeeds(deviceId) {
  const ports = await getAll(`power-ports/?device_id=${encodeURIComponent(deviceId)}&fields=name,maximum_draw,connected_endpoints&limit=50`);
  return ports.map((p) => {
    const e = (p.connected_endpoints || [])[0];
    return { port: p.name, maxW: p.maximum_draw || null, pdu: e && e.device ? e.device.name : null, outlet: e ? e.name : null };
  });
}

/** Oda kabinlerindeki cihazlar (durum senkronizasyonu için de kullanılır). */
export function loadDevices(loc, racks) {
  return getAll(`devices/?location_id=${loc.id}&${racks.map((r) => 'rack_id=' + r.id).join('&')}&limit=1000`);
}

export function validate({ loc, racks, allRacks, devices, typeById }, layout) {
  const checks = [];
  const add = (ok, label, detail, warn = false) => checks.push({ ok, warn, label, detail });
  const rackIds = new Set(racks.map((r) => r.id));

  add(true, 'Lokasyon', `${loc.name} · site ${loc.site.slug} · id ${loc.id}`);
  add(allRacks.length === loc.rack_count, 'Salon okundu', `${allRacks.length} / ${loc.rack_count} rack`);
  add(racks.length > 0, 'Oda kabinleri (provenance "Gerçek")', `${racks.map((r) => r.name).join(', ')} ${allRacks.length - racks.length ? ` · kalan ${allRacks.length - racks.length} rack çizilmedi` : ''}`);
  add(devices.length === devices.count, 'Cihaz sayısı', `${devices.length} yüklendi / NetBox ${devices.count}`);

  const wrongRackLoc = racks.filter((r) => !r.location || r.location.id !== loc.id);
  const wrongDevLoc = devices.filter((d) => !d.location || d.location.id !== loc.id || !d.rack || !rackIds.has(d.rack.id));
  add(!wrongRackLoc.length && !wrongDevLoc.length, 'Hepsi bu salondan',
    wrongRackLoc.length + wrongDevLoc.length ? `${wrongRackLoc.length} rack, ${wrongDevLoc.length} cihaz başka yerde` : 'rack ve cihazların lokasyonu eşleşiyor');

  const noPos = racks.filter((r) => cf(r, 'x_m') == null || cf(r, 'y_m') == null);
  add(!noPos.length, 'Rack konumu (x_m, y_m)', noPos.length ? `${noPos.length} rack konumsuz, yedek ızgaraya kondu` : 'hepsi NetBox alanlarından');

  // U çakışması ve tavan aşımı
  const occ = new Map(); let uClash = 0, uOver = 0;
  for (const d of devices) {
    if (d.position == null) continue;
    const t = typeById.get(d.device_type.id) || {};
    const du = t.u_height || 1;
    const rh = (racks.find((r) => r.id === d.rack.id) || {}).u_height || 42;
    if (d.position + du - 1 > rh) uOver++;
    for (let u = Math.floor(d.position); u < d.position + du; u++) {
      const k = `${d.rack.id}:${u}:${d.face ? d.face.value : 'front'}`;
      if (occ.has(k) && (t.is_full_depth !== false)) uClash++;
      occ.set(k, d.name);
    }
  }
  add(uClash === 0 && uOver === 0, 'U yerleşimi', `çakışma ${uClash}, rack dışına taşan ${uOver}`);

  const placed = devices.filter((d) => d.position != null).length;
  const child = devices.filter((d) => d.position == null && d.parent_device).length;
  const zeroU = devices.length - placed - child;
  add(true, 'Çizilen cihaz', `${placed} rack'e monte · ${child} blade (kasa içinde) · ${zeroU} 0U (PDU)`);

  add(layout.overlaps.length === 0, 'Fiziksel çakışma (rack/soğutucu)',
    layout.overlaps.length ? layout.overlaps.slice(0, 4).join(', ') : 'yok');
  add(true, 'InRow soğutucular', `${layout.coolers.length} adet (${layout.coolers.map((c) => c.name).join(', ')}), NetBox'ta yok: CFD düzeni C1 K1 K2 C2 K3 K4 C3`, true);
  return checks;
}
