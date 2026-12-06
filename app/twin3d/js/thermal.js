// Canlı sıcaklık modeli okuyucu (results_exporter/thermal.py, twin3d proxy'si üzerinden; yalnızca GET).
// Değerler her an o anki saatle hesaplanır; geçmiş de aynı modelden gelir (Prometheus'a bağlı değildir).
const BASE = '../thermal';

async function getJson(url) {
  const r = await fetch(url, { cache: 'no-store' });
  let j = null;
  try { j = await r.json(); } catch (_) { /* gövde JSON değil */ }
  if (!r.ok) throw new Error((j && j.error) || `HTTP ${r.status}`);
  return j;
}

/** Tüm açık cihazların şu anki giriş / çıkış sıcaklığı: { t, limit_c, allowable_c, coolers, devices: { [netboxId]: {inlet, exhaust} } } */
export const loadThermalState = () => getJson(`${BASE}/state`);

/** Bir cihazın son `hours` saati (5 dk aralıkla): { points: [[unixSec, inlet, exhaust], ...], limit_c } */
/** Bir sunucunun IPMI sensörleri (results_exporter/bmc.py): { t, sensors: [{group, name, value, unit, status}], events } */
export const loadBmc = (id) => getJson(`${BASE}/bmc?device=${encodeURIComponent(id)}`);

export const loadThermalHistory =(id, hours = 24) => getJson(`${BASE}/history?device=${encodeURIComponent(id)}&hours=${hours}`);
