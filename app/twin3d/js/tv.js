// Kontrol odası ekranı (üst %15). Seçilen komuta göre NetBox'tan gelen bilgiyi gösterir.
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// Saat her zaman Türkiye saatiyle gösterilir (sunucu/izleyici hangi saat diliminde olursa olsun)
const hhmmss = (d) => d.toLocaleTimeString('en-GB', { hour12: false, timeZone: 'Europe/Istanbul' });
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

export function createTV(root) {
  root.innerHTML = `
    <div class="tv-bezel"><div class="tv-screen">
      <img class="tv-logo" src="public/logo/idt4gdc.png" alt="iDT4GDC">
      <div class="tv-content" id="tv-content"></div>
      <div class="tv-meta"><div class="tv-clock" id="tv-clock"></div><div class="tv-tz">TR time · UTC+3</div></div>
    </div></div>`;
  const content = root.querySelector('#tv-content');
  const clock = root.querySelector('#tv-clock');
  const tick = () => { clock.textContent = hhmmss(new Date()); };
  tick(); setInterval(tick, 1000);

  let pager = null;
  const stopPager = () => { if (pager) { clearInterval(pager); pager = null; } };

  return {
    /** Filtre seçilmemiş: oda özeti (oda adı, kapsam ve canlı durum sayaçları). */
    idle({ racks, coolers, faults, offs, online, total, syncedAt }) {
      stopPager();
      const sync = syncedAt ? ` · synced ${hhmmss(syncedAt)}` : '';
      content.innerHTML = `
        <div class="tv-col">
          <div class="tv-head">Bitnet Room</div>
          <div class="tv-line dim">${plural(racks, 'rack', 'racks')} · ${plural(coolers, 'InRow cooler', 'InRow coolers')}</div>
        </div>
        <div class="tv-col">
          <div class="tv-counters">
            <span class="c ok"><b>${online}</b>ONLINE <i>/ ${total}</i></span>
            <span class="c off"><b>${offs}</b>OFFLINE</span>
            <span class="c fault"><b>${faults}</b>OUT OF SERVICE</span>
          </div>
          <div class="tv-line dim">${plural(total, 'device', 'devices')} · source NetBox${sync}</div>
        </div>`;
    },

    /** Status komutu: arızalı (out of service), kapalı ve açık sunucular. */
    status({ faults, offs, online, total }) {
      stopPager();
      const head = faults.length
        ? `<div class="tv-head fault">${faults.length === 1 ? 'One server is' : `${faults.length} servers are`} out of service</div>`
        : offs.length
          ? `<div class="tv-head off">${plural(offs.length, 'server is', 'servers are')} offline</div>`
          : '<div class="tv-head ok">All servers online</div>';
      const counters = `
        <div class="tv-counters">
          <span class="c fault"><b>${faults.length}</b>OUT OF SERVICE</span>
          <span class="c off"><b>${offs.length}</b>OFFLINE</span>
          <span class="c ok"><b>${online}</b>ONLINE <i>/ ${total}</i></span>
        </div>`;
      const rows = [...faults.map((d) => ({ ...d, cls: 'fault', st: 'OUT OF SERVICE' })), ...offs.map((d) => ({ ...d, cls: 'off', st: 'OFFLINE' }))];
      // Arıza nedeni varsa konum sütunu yerine yazılır (konum zaten adda: K4-U22)
      const rowHtml = (r) => r.cls === 'fault' && r.reason ? `
        <div class="tv-row fault has-why"><span class="dot"></span><b>${esc(r.name)}</b>
          <span class="m">${esc(r.model)}</span><span class="st wide">${r.st} <i class="why">[${esc(r.reason)}]</i></span></div>` : `
        <div class="tv-row ${r.cls}"><span class="dot"></span><b>${esc(r.name)}</b>
          <span class="m">${esc(r.model)}</span><span class="loc">${esc(r.location)}</span><span class="st">${r.st}</span></div>`;
      content.innerHTML = `<div class="tv-col">${head}${counters}</div><div class="tv-col tv-list" id="tv-list"></div>`;
      const list = content.querySelector('#tv-list');
      if (!rows.length) { list.innerHTML = `<div class="tv-line ok">${online} of ${total} devices reporting active in NetBox</div>`; return; }
      // Sığmayan satırlar sayfa sayfa döner
      const per = 3;
      let page = 0;
      const show = () => {
        list.innerHTML = rows.slice(page * per, page * per + per).map(rowHtml).join('') +
          (rows.length > per ? `<div class="tv-page">${page + 1}/${Math.ceil(rows.length / per)}</div>` : '');
      };
      show();
      if (rows.length > per) pager = setInterval(() => { page = (page + 1) % Math.ceil(rows.length / per); show(); }, 4000);
    },

    /** Power komutu: oda IT yükü, eşik bantlarına göre cihaz sayıları, en yüklü cihazlar ve renk skalası. */
    power({ pue, watts, loadN, rated, ratedN, high, elevated, normal, top, stops, elevatedAt, highAt }) {
      stopPager();
      const pct = (p) => `${Math.round(p * 100)}%`;
      const grad = stops.map(([t, c]) => `${c} ${t * 100}%`).join(', ');
      const kw = (w) => (w / 1000).toFixed(1);
      // Başlık ve kapsam ayrı satırlarda: hiçbir ekran genişliğinde değer kesilmesin
      // PUE (NetBox lokasyon alanlarından, canlı): başlığın yanında küçük; alan yoksa hiç yazılmaz
      const head = `<div class="tv-head">IT load ${kw(watts)} kW${pue ? ` <span class="tv-sub">· PUE ${pue.toFixed(2)}</span>` : ''}</div>
        <div class="tv-line dim">${loadN} of ${ratedN} devices on · max draw ${kw(rated)} kW</div>`;
      // Sayaçlar: cihaz sayısı + bant adı; eşik, gri küçük yazıyla bandın yanında
      const counters = `
        <div class="tv-counters" aria-label="Devices by load, share of rated power">
          <span class="c p-high"><b>${high}</b>HIGH <i>&ge;${pct(highAt)}</i></span>
          <span class="c p-elev"><b>${elevated}</b>ELEVATED <i>${pct(elevatedAt)}–${pct(highAt)}</i></span>
          <span class="c p-norm"><b>${normal}</b>NORMAL <i>&lt;${pct(elevatedAt)}</i></span>
        </div>`;
      const legend = `
        <div class="tv-legend" aria-label="Color scale: share of rated power">
          <div class="tv-ramp" style="background: linear-gradient(90deg, ${grad})"></div>
          <div class="tv-ticks"><span style="left:0">0</span><span style="left:${elevatedAt * 100}%">${pct(elevatedAt)}</span><span style="left:${highAt * 100}%">${pct(highAt)}</span><span style="left:100%">100%</span></div>
        </div>`;
      content.innerHTML = `<div class="tv-col">${head}${counters}${legend}</div><div class="tv-col tv-list" id="tv-list"></div>`;
      const list = content.querySelector('#tv-list');
      const rowHtml = (r) => `
        <div class="tv-row power ${r.band}"><span class="dot" style="background:${esc(r.color)}"></span><b>${esc(r.name)}</b>
          <span class="m">${esc(r.model)}</span><span class="loc">${esc(r.location)}</span><span class="st">${Math.round(r.w)} W · ${pct(r.pct)}</span></div>`;
      const per = 3, pages = Math.max(1, Math.ceil(top.length / per));
      let page = 0;
      const show = () => {
        // Sayfa numarası başlığın yanında: son satırın üstüne binmesin
        list.innerHTML = `<div class="tv-cap">Highest load${pages > 1 ? ` · ${page + 1}/${pages}` : ''}</div>` +
          top.slice(page * per, page * per + per).map(rowHtml).join('');
      };
      show();
      if (pages > 1) pager = setInterval(() => { page = (page + 1) % pages; show(); }, 4000);
    },

    /** Utilization komutu: açık cihazların ortalama meşguliyeti, bantlara göre sayılar, en meşgul cihazlar ve renk skalası. */
    utilization({ mean, n, dataN, high, active, idle, top, stops, highAt }) {
      stopPager();
      const pct = (p) => `${Math.round(p * 100)}%`;
      const grad = stops.map(([t, c]) => `${c} ${t * 100}%`).join(', ');
      // Başlık ve kapsam ayrı satırlarda: hiçbir ekran genişliğinde değer kesilmesin
      const head = `<div class="tv-head">Avg utilization ${pct(mean)}</div>
        <div class="tv-line dim">mean of ${n} of ${dataN} devices on</div>`;
      const counters = `
        <div class="tv-counters" aria-label="Devices by utilization">
          <span class="c u-high"><b>${high}</b>HIGH <i>&ge;${pct(highAt)}</i></span>
          <span class="c u-act"><b>${active}</b>ACTIVE <i>1–${Math.round(highAt * 100) - 1}%</i></span>
          <span class="c u-idle"><b>${idle}</b>IDLE <i>0%</i></span>
        </div>`;
      const legend = `
        <div class="tv-legend" aria-label="Color scale: utilization">
          <div class="tv-ramp" style="background: linear-gradient(90deg, ${grad})"></div>
          <div class="tv-ticks"><span style="left:0">0</span><span style="left:50%">50%</span><span style="left:${highAt * 100}%">${pct(highAt)}</span><span style="left:100%">100%</span></div>
        </div>`;
      content.innerHTML = `<div class="tv-col">${head}${counters}${legend}</div><div class="tv-col tv-list" id="tv-list"></div>`;
      const list = content.querySelector('#tv-list');
      const rowHtml = (r) => `
        <div class="tv-row power util ${r.band}"><span class="dot" style="background:${esc(r.color)}"></span><b>${esc(r.name)}</b>
          <span class="m">${esc(r.model)}</span><span class="loc">${esc(r.location)}</span><span class="st">${pct(r.pct)}</span></div>`;
      const per = 3, pages = Math.max(1, Math.ceil(top.length / per));
      let page = 0;
      const show = () => {
        list.innerHTML = `<div class="tv-cap">Highest utilization${pages > 1 ? ` · ${page + 1}/${pages}` : ''}</div>` +
          top.slice(page * per, page * per + per).map(rowHtml).join('');
      };
      show();
      if (pages > 1) pager = setInterval(() => { page = (page + 1) % pages; show(); }, 4000);
    },

    /** Carbon komutu: odanın toplam elektriğinden (IT × PUE) CO₂: saatlik, günlük, yıllık; PUE; en çok payı olan cihazlar.
     *  d null ise (NetBox'ta enerji alanları yok) sayı uydurulmaz, eksik olduğu yazılır. */
    carbon(d) {
      stopPager();
      if (!d) {
        content.innerHTML = `<div class="tv-col"><div class="tv-head">CO₂ unavailable</div>
          <div class="tv-line dim">energy fields missing on the NetBox location</div></div>`;
        return;
      }
      const { kgh, it, facility, pue, co2, loadN, ratedN, top, stops, max } = d;
      const grad = stops.map(([t, c]) => `${c} ${t * 100}%`).join(', ');
      // Başlık ve kapsam ayrı satırlarda: hiçbir ekran genişliğinde değer kesilmesin
      const head = `<div class="tv-head">CO₂ ${kgh.toFixed(1)} kg/h</div>
        <div class="tv-line dim">${facility.toFixed(1)} kW × ${co2} kg/kWh · ${loadN} of ${ratedN} on</div>`;
      // Günlük ve yıllık: şu anki yük sabit kalırsa (kg/h × 24, × 8760). Skala: cihaz başına kg/h (PUE payı dahil)
      const counters = `
        <div class="tv-counters" aria-label="CO2 at current load">
          <span class="c c-pue"><b>${pue.toFixed(2)}</b>PUE</span>
          <span class="c c-day"><b>${Math.round(kgh * 24)}</b>kg/DAY</span>
          <span class="c c-year"><b>${Math.round(kgh * 8760 / 1000)}</b>t/YEAR</span>
        </div>`;
      const legend = `
        <div class="tv-legend" aria-label="Color scale: CO2 per device incl. PUE, kg per hour">
          <div class="tv-ramp" style="background: linear-gradient(90deg, ${grad})"></div>
          <div class="tv-ticks"><span style="left:0">0</span><span style="left:50%">${(max / 2).toFixed(1)}</span><span style="left:100%">&ge;${max.toFixed(1)}</span></div>
        </div>`;
      content.innerHTML = `<div class="tv-col">${head}${counters}${legend}</div><div class="tv-col tv-list" id="tv-list"></div>`;
      const list = content.querySelector('#tv-list');
      const rowHtml = (r) => `
        <div class="tv-row power carbon"><span class="dot" style="background:${esc(r.color)}"></span><b>${esc(r.name)}</b>
          <span class="m">${esc(r.model)}</span><span class="loc">${esc(r.location)}</span><span class="st">${r.kgh.toFixed(2)} kg/h</span></div>`;
      const per = 3, pages = Math.max(1, Math.ceil(top.length / per));
      let page = 0;
      const show = () => {
        list.innerHTML = `<div class="tv-cap">Highest CO₂${pages > 1 ? ` · ${page + 1}/${pages}` : ''}</div>` +
          top.slice(page * per, page * per + per).map(rowHtml).join('');
      };
      show();
      if (pages > 1) pager = setInterval(() => { page = (page + 1) % pages; show(); }, 4000);
    },

    /** Temperature komutu: en sıcak giriş, ASHRAE sınırına göre cihaz sayıları, en sıcak girişler ve skala.
     *  d null ise (sıcaklık servisine ulaşılamıyor) sayı uydurulmaz. */
    temperature(d) {
      stopPager();
      if (!d || (!d.n && !d.loading)) {
        content.innerHTML = `<div class="tv-col"><div class="tv-head">Temperature unavailable</div>
          <div class="tv-line dim">the room thermal model did not respond</div></div>`;
        return;
      }
      if (!d.n) {
        content.innerHTML = `<div class="tv-col"><div class="tv-head">Temperature</div><div class="tv-line dim">reading…</div></div>`;
        return;
      }
      const { n, ratedN, limit, allow, maxIn, ok, warn, crit, top, stops, lo, hi } = d;
      const grad = stops.map(([t, c]) => `${c} ${t * 100}%`).join(', ');
      const at = (c) => ((c - lo) / (hi - lo)) * 100;
      // Başlık ve kapsam ayrı satırlarda: hiçbir ekran genişliğinde değer kesilmesin
      const head = `<div class="tv-head">Max inlet ${maxIn.toFixed(1)} °C</div>
        <div class="tv-line dim">inlet limit ${limit} °C · ${n} of ${ratedN} devices on</div>`;
      const counters = `
        <div class="tv-counters" aria-label="Devices by inlet temperature (ASHRAE)">
          <span class="c t-ok"><b>${ok}</b>OK <i>&le;${limit}°</i></span>
          <span class="c t-warn"><b>${warn}</b>WARN <i>${limit}–${allow}°</i></span>
          <span class="c t-crit"><b>${crit}</b>CRIT <i>&gt;${allow}°</i></span>
        </div>`;
      const legend = `
        <div class="tv-legend" aria-label="Color scale: air temperature, front = inlet, rear = exhaust">
          <div class="tv-ramp" style="background: linear-gradient(90deg, ${grad})"></div>
          <div class="tv-ticks"><span style="left:0">${lo}</span><span style="left:${at(limit)}%">${limit}</span><span style="left:${at(allow)}%">${allow}</span><span style="left:100%">${hi}</span></div>
        </div>`;
      content.innerHTML = `<div class="tv-col">${head}${counters}${legend}</div><div class="tv-col tv-list" id="tv-list"></div>`;
      const list = content.querySelector('#tv-list');
      const rowHtml = (r) => `
        <div class="tv-row power temp ${r.band}"><span class="dot" style="background:${esc(r.color)}"></span><b>${esc(r.name)}</b>
          <span class="m">${esc(r.model)}</span><span class="loc">${esc(r.location)}</span><span class="st">${r.inlet.toFixed(1)} → ${r.exhaust.toFixed(1)} °C</span></div>`;
      const per = 3, pages = Math.max(1, Math.ceil(top.length / per));
      let page = 0;
      const show = () => {
        list.innerHTML = `<div class="tv-cap">Hottest inlet${pages > 1 ? ` · ${page + 1}/${pages}` : ''}</div>` +
          top.slice(page * per, page * per + per).map(rowHtml).join('');
      };
      show();
      if (pages > 1) pager = setInterval(() => { page = (page + 1) % pages; show(); }, 4000);
    },
  };
}
