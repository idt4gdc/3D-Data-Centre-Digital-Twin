// Kabin paneli (sağda) ve cihaz modalı.
// Kabine veya sunucuya tıklanınca panel açılır: kısa özet (doluluk, güç, durum) + U sırasına göre cihaz listesi.
// Listede gezinirken 3B'de cihaz parlar (onHover); listeden cihaza tıklanınca modal açılır (içeriği sonraki aşamada).
import { loadPowerFeeds } from './netbox.js';
import { loadBmc, loadThermalHistory } from './thermal.js';
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const uLabel = (u) => `U${String(Math.round(u)).padStart(2, '0')}`;

const STATE_LABEL = { on: 'Online', off: 'Offline', fault: 'Out of service' };
const TABS = [['overview', 'Overview'], ['hardware', 'Hardware'], ['power', 'Power'], ['temperature', 'Temperature'], ['ipmi', 'IPMI']];
const BMC_POLL = 5000;          // IPMI sekmesi açıkken sensörler 5 s'de bir okunur
const trClock = (s) => new Date(s * 1000).toLocaleTimeString('en-GB', { hour12: false, timeZone: 'Europe/Istanbul' });
const TEMP_LIMIT = 27;          // ASHRAE TC 9.9 önerilen en yüksek giriş sıcaklığı (°C)
const HIST_TTL = 5 * 60 * 1000; // geçmiş 5 dk'da bir yenilenir (model 5 dk aralıkla nokta verir)
const trTime = (s) => new Date(s * 1000).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'Europe/Istanbul' });
const fmtW = (w) => `${Math.round(w).toLocaleString('en-US')} W`;
const kv = (rows) => `<dl class="dev-kv">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>`;

export function createRackPanel(stage, { onHover, onClose, getDetail }) {
  const el = document.createElement('aside');
  el.className = 'rack-panel'; el.lang = 'en'; el.hidden = true;
  el.setAttribute('aria-label', 'Rack');
  stage.appendChild(el);

  const modal = document.createElement('div');
  modal.className = 'dev-modal'; modal.lang = 'en'; modal.hidden = true;
  modal.innerHTML = `
    <div class="dev-dialog" role="dialog" aria-modal="true" aria-labelledby="dev-title">
      <header><div><h2 id="dev-title"></h2><p id="dev-sub"></p></div>
        <span class="dev-chip" id="dev-chip"></span>
        <button class="x" type="button" aria-label="Close">&times;</button></header>
      <div class="dev-main">
        <nav class="dev-rack" id="dev-rack" aria-label="Rack elevation"></nav>
        <section class="dev-data">
          <div class="dev-tabs" role="tablist">${TABS.map(([id, label]) => `<button type="button" role="tab" data-tab="${id}">${label}</button>`).join('')}</div>
          <div class="dev-body" role="tabpanel"></div>
        </section>
      </div>
    </div>`;
  stage.appendChild(modal);
  modal.addEventListener('click', (e) => {
    if (e.target === modal || e.target.closest('.x')) { closeModal(); return; }
    const tab = e.target.closest('[data-tab]');
    if (tab) { curTab = tab.dataset.tab; renderModal(); return; }
    const slot = e.target.closest('.slot');
    if (slot) openModal(rack.rows.find((d) => d.key === +slot.dataset.k), lastFocus, true);
  });
  modal.addEventListener('keydown', (e) => {
    const slot = e.target.closest && e.target.closest('.slot');
    if (slot && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); slot.dispatchEvent(new MouseEvent('click', { bubbles: true })); }
  });

  let rack = null, hot = null, sel = null, lastFocus = null;
  let curKey = null, curTab = 'overview';
  const feeds = new Map();   // cihaz id → güç girişleri (NetBox), 'err' ya da null (yükleniyor)
  const temps = new Map();   // cihaz id → { at, v } ; v: sıcaklık geçmişi, 'err', 'off' ya da null (yükleniyor)
  const bmc = new Map();     // cihaz id → IPMI okuması, 'err' ya da null (yükleniyor)
  let bmcTimer = null;

  function render() {
    const r = rack, pct = (a, b) => (b ? Math.min(100, (a / b) * 100) : 0);
    const scroll = el.querySelector('.rp-list')?.scrollTop || 0;
    el.innerHTML = `
      <header class="rp-head">
        <div><h2>${esc(r.name)}</h2><p>${r.rows.length} devices</p></div>
        <button class="x" type="button" aria-label="Close panel">&times;</button>
      </header>
      <div class="rp-stats">
        <div class="rp-stat">
          <span class="k">Occupancy</span>
          <b>${r.usedU}<i> / ${r.uh} U</i></b>
          <div class="bar"><span style="width:${pct(r.usedU, r.uh)}%"></span></div>
        </div>
        <div class="rp-stat">
          <span class="k">Power</span>
          <b>${r.kwW}<i> / ${r.kwRated} kW</i></b>
          <div class="bar pw"><span style="width:${pct(r.w, r.rated)}%"></span></div>
          <span class="s">${r.loadN} of ${r.ratedN} devices on</span>
        </div>
      </div>
      <div class="rp-status">
        <span class="on"><i></i>${r.on} online</span>
        <span class="off"><i></i>${r.off} offline</span>
        <span class="fault"><i></i>${r.fault} out of service</span>
      </div>
      <div class="rp-list" role="list">
        ${r.rows.map((d) => `
          <button class="rp-row ${d.state}" type="button" role="listitem" data-k="${d.key}">
            <span class="u">${uLabel(d.u)}</span><span class="m" title="${esc(d.model)}">${esc(d.model)}</span><i class="dot" title="${d.state === 'on' ? 'Online' : d.state === 'off' ? 'Offline' : 'Out of service'}"></i>
          </button>`).join('')}
      </div>`;
    const list = el.querySelector('.rp-list');
    list.scrollTop = scroll;
    mark(hot, false); select(sel, false);
  }

  /* Liste ↔ 3B: üzerine gelinen satır parlar; satırdan çıkınca parlama söner */
  el.addEventListener('pointerover', (e) => {
    const row = e.target.closest('.rp-row');
    if (row) setHot(+row.dataset.k);
  });
  el.addEventListener('pointerleave', () => setHot(null));
  el.addEventListener('focusin', (e) => { const row = e.target.closest('.rp-row'); if (row) setHot(+row.dataset.k); });
  el.addEventListener('click', (e) => {
    if (e.target.closest('.x')) { hide(); return; }
    const row = e.target.closest('.rp-row');
    if (row) openModal(rack.rows.find((d) => d.key === +row.dataset.k), row);
  });
  function setHot(k) { if (k === hot) return; mark(k, false); onHover(k); }

  /** Satırı vurgular (3B'de üzerine gelinen cihaz için de çağrılır). */
  function mark(k, scroll = true) {
    hot = k;
    el.querySelectorAll('.rp-row.hot').forEach((n) => n.classList.remove('hot'));
    if (k == null) return;
    const row = el.querySelector(`.rp-row[data-k="${k}"]`);
    if (row) { row.classList.add('hot'); if (scroll) row.scrollIntoView({ block: 'nearest' }); }
  }
  /** 3B'de tıklanan cihazın satırı seçili görünür. */
  function select(k, scroll = true) {
    sel = k;
    el.querySelectorAll('.rp-row.sel').forEach((n) => n.classList.remove('sel'));
    if (k == null) return;
    const row = el.querySelector(`.rp-row[data-k="${k}"]`);
    if (row) { row.classList.add('sel'); if (scroll) row.scrollIntoView({ block: 'nearest' }); }
  }

  function openModal(d, from, keepFocus = false) {
    if (!d) return;
    if (!keepFocus) lastFocus = from || null;
    curKey = d.key; if (!keepFocus) curTab = 'overview';
    select(d.key);
    feeds.delete(d.id);
    renderModal();
    modal.hidden = false;
    if (!keepFocus) modal.querySelector('.x').focus();
    else modal.querySelector(`.slot[data-k="${d.key}"]`)?.focus();
    loadFeeds(d.id);
  }
  function loadFeeds(id) {
    if (feeds.has(id)) return;
    feeds.set(id, null);
    loadPowerFeeds(id).then((v) => feeds.set(id, v)).catch(() => feeds.set(id, 'err'))
      .finally(() => { if (!modal.hidden && rack && rack.rows.some((r) => r.key === curKey && r.id === id)) renderModal(); });
  }
  function closeModal() {
    modal.hidden = true; curKey = null; stopBmc();
    if (lastFocus && document.contains(lastFocus)) lastFocus.focus();
  }

  /** Modalı çizer: başlık, kabin yan görünümü ve seçili sekme. Veri yalnızca NetBox'tan gelir. */
  function renderModal() {
    const row = rack && rack.rows.find((d) => d.key === curKey), d = row && getDetail(curKey);
    if (!row || !d) return;
    modal.querySelector('#dev-title').textContent = d.name;
    modal.querySelector('#dev-sub').textContent = `${row.model} · ${rack.name} · ${uLabel(row.u)}`;
    const chip = modal.querySelector('#dev-chip');
    chip.className = `dev-chip ${d.state}`; chip.textContent = STATE_LABEL[d.state];
    const server = /server/.test(d.role || '');
    if (curTab === 'ipmi' && !server) curTab = 'overview';   // IPMI yalnızca sunucularda (switch / cihazlarda BMC yok)
    modal.querySelectorAll('[data-tab]').forEach((b) => {
      const on = b.dataset.tab === curTab; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1;
      if (b.dataset.tab === 'ipmi') b.hidden = !server;
    });
    modal.querySelector('#dev-rack').innerHTML = rackSvg();
    const body = modal.querySelector('.dev-body');
    const keep = body.scrollTop;
    if (curTab === 'temperature') loadTemps(d);
    if (curTab === 'ipmi') startBmc(d.id); else stopBmc();
    body.innerHTML = curTab === 'hardware' ? hardwareHtml(d) : curTab === 'power' ? powerHtml(d, row)
      : curTab === 'temperature' ? tempHtml(d) : curTab === 'ipmi' ? ipmiHtml(d) : overviewHtml(d);
    body.scrollTop = keep;
  }
  /** Kabin yan görünümü (U 1 altta): tıklanan cihaz seçilir. */
  function rackSvg() {
    const H = 8, W = 100, top = 14, h = rack.uh * H + top + 4;
    const slots = rack.rows.map((r) => {
      const y = top + (rack.uh - (Math.round(r.u) + r.du - 1)) * H, ht = r.du * H;
      return `<g class="slot ${r.state}${r.key === curKey ? ' cur' : ''}" data-k="${r.key}" tabindex="0" role="button" aria-label="${esc(r.name)}, ${uLabel(r.u)}">
        <title>${esc(r.name)} · ${uLabel(r.u)}</title><rect x="12" y="${y + 0.5}" width="${W - 14}" height="${ht - 1}" rx="1.5"/>
        <text x="${12 + (W - 14) / 2}" y="${y + ht / 2 + 2.6}" text-anchor="middle">${esc(r.name)}</text></g>`;
    }).join('');
    const ticks = Array.from({ length: Math.ceil(rack.uh / 5) + 1 }, (_, i) => Math.min(rack.uh, i * 5 || 1))
      .filter((u, i, a) => a.indexOf(u) === i)
      .map((u) => `<text class="u" x="9" y="${top + (rack.uh - u) * H + 7}" text-anchor="end">${u}</text>`).join('');
    return `<div class="rk">${esc(rack.name)}</div><svg viewBox="0 0 ${W} ${h}" role="group" aria-label="Rack ${esc(rack.name)}">
      <rect class="frame" x="11" y="${top - 1}" width="${W - 12}" height="${rack.uh * H + 2}" rx="2"/>${ticks}${slots}</svg>`;
  }
  const overviewHtml = (d) => `
    ${d.state === 'fault' && d.reason ? `<p class="dev-alert">${esc(d.reason)}</p>` : ''}
    <h3>Device</h3>${kv([['Status', `${d.statusLabel || STATE_LABEL[d.state]}`], ...d.identity])}
    <p class="dev-src">Source: NetBox</p>`;
  const hardwareHtml = (d) => d.hardware.length
    ? `<h3>Hardware</h3>${kv(d.hardware)}<p class="dev-src">Source: NetBox device type</p>`
    : '<p class="dev-empty">NetBox has no hardware details for this device.</p>';
  function powerHtml(d, row) {
    const p = d.power, on = d.state === 'on', f = feeds.get(d.id);
    const items = [];
    if (p.drawW != null) items.push(['Power draw', on ? fmtW(p.drawW) : `${fmtW(p.drawW)} · not counted in room load`]);
    if (p.util != null) items.push(['Utilization', `${Math.round(p.util * 100)} %`]);
    if (p.drawW != null && p.ratedW && on) items.push(['Share of rated power', `${Math.round((p.drawW / p.ratedW) * 100)} %`]);
    if (p.ratedW) items.push(['Rated power (max draw)', fmtW(p.ratedW)]);
    if (p.idleW != null) items.push(['Idle power', fmtW(p.idleW)]);
    if (p.psuW != null) items.push(['PSU rating', fmtW(p.psuW)]);
    const feed = f === null || f === undefined ? '<p class="dev-empty">Loading power connections…</p>'
      : f === 'err' ? '<p class="dev-empty">Power connections could not be read from NetBox.</p>'
      : f.length ? `<table class="dev-tbl"><thead><tr><th>Input</th><th>Connected to</th><th>Max draw</th></tr></thead><tbody>${f.map((x) => `
          <tr><td>${esc(x.port)}</td><td>${x.pdu ? `${esc(x.pdu)} · ${esc(x.outlet)}` : '<i>not connected</i>'}</td><td>${x.maxW ? fmtW(x.maxW) : '—'}</td></tr>`).join('')}</tbody></table>`
      : '<p class="dev-empty">No power inputs in NetBox.</p>';
    return `<h3>Load</h3>${items.length ? kv(items) : '<p class="dev-empty">NetBox has no power values for this device.</p>'}
      <h3>Power connections</h3>${feed}<p class="dev-src">Source: NetBox</p>`;
  }

  /* ---------- Sıcaklık sekmesi: canlı modelin son 24 saati (results_exporter/thermal.py) ---------- */
  function loadTemps(d) {
    if (d.state !== 'on' || d.power.drawW == null) return;
    const c = temps.get(d.id);
    if (c && (c.v === null || Date.now() - c.at < HIST_TTL)) return;
    temps.set(d.id, { at: Date.now(), v: c && c.v && c.v !== 'err' ? c.v : null });
    loadThermalHistory(d.id).then((v) => temps.set(d.id, { at: Date.now(), v }))
      .catch((e) => temps.set(d.id, { at: Date.now(), v: /404/.test(e.message) ? 'off' : 'err' }))
      .finally(() => { if (!modal.hidden && curTab === 'temperature' && rack && rack.rows.some((r) => r.key === curKey && r.id === d.id)) renderModal(); });
  }
  function tempHtml(d) {
    if (d.state !== 'on') return '<p class="dev-empty">No temperature data: the device is not running.</p>';
    if (d.power.drawW == null) return '<p class="dev-empty">No temperature data for this device.</p>';
    const c = temps.get(d.id), v = c && c.v;
    if (!v) return '<p class="dev-empty">Loading temperatures…</p>';
    if (v === 'err') return '<p class="dev-empty">The room thermal model did not respond.</p>';
    if (v === 'off') return '<p class="dev-empty">No temperature data for this device.</p>';
    const pts = v.points, last = pts[pts.length - 1];
    const inl = pts.map((p) => p[1]), exh = pts.map((p) => p[2]);
    const items = [
      ['Inlet air', `${last[1].toFixed(1)} °C`],
      ['Exhaust air', `${last[2].toFixed(1)} °C`],
      ['Delta-T', `${(last[2] - last[1]).toFixed(1)} K`],
      ['Inlet, last 24 h', `${Math.min(...inl).toFixed(1)} – ${Math.max(...inl).toFixed(1)} °C`],
      ['Inlet limit (ASHRAE)', `${v.limit_c || TEMP_LIMIT} °C`],
    ];
    return `<h3>Now · ${trTime(last[0])} TR</h3>${kv(items)}
      <h3>Last 24 hours</h3>${tempChart(pts, v.limit_c || TEMP_LIMIT, inl, exh)}
      <p class="dev-src">Source: room thermal model (CFD inlet profile, cooler supply, fan airflow from NetBox power)</p>`;
  }
  /** 24 saatlik çizgi grafik: giriş (mavi), çıkış (kırmızı), 27 °C sınırı (kesik çizgi). Saatler TR saati. */
  function tempChart(pts, limit, inl, exh) {
    const W = 560, H = 190, L = 34, R = 8, T = 10, B = 24;
    const lo = Math.floor(Math.min(...inl) - 1), hi = Math.ceil(Math.max(...exh, limit) + 1);
    const t0 = pts[0][0], t1 = pts[pts.length - 1][0];
    const x = (t) => L + ((t - t0) / (t1 - t0 || 1)) * (W - L - R), y = (c) => T + (1 - (c - lo) / (hi - lo)) * (H - T - B);
    const line = (i) => pts.map((p, k) => `${k ? 'L' : 'M'}${x(p[0]).toFixed(1)},${y(p[i]).toFixed(1)}`).join('');
    const yt = [];
    const stepY = hi - lo > 16 ? 5 : 2;
    for (let c = Math.ceil(lo / stepY) * stepY; c <= hi; c += stepY) yt.push(c);
    const xt = [];
    for (let t = Math.ceil(t0 / 21600) * 21600; t <= t1; t += 21600) xt.push(t);
    return `<svg class="dev-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Inlet and exhaust air temperature, last 24 hours">
      ${yt.map((c) => `<line class="g" x1="${L}" x2="${W - R}" y1="${y(c)}" y2="${y(c)}"/><text class="ax" x="${L - 5}" y="${y(c) + 3.5}" text-anchor="end">${c}</text>`).join('')}
      ${xt.map((t) => `<text class="ax" x="${x(t)}" y="${H - 7}" text-anchor="middle">${trTime(t)}</text>`).join('')}
      <line class="lim" x1="${L}" x2="${W - R}" y1="${y(limit)}" y2="${y(limit)}"/>
      <path class="ex" d="${line(2)}"/><path class="in" d="${line(1)}"/>
    </svg>
    <div class="dev-legend"><span class="in"><i></i>Inlet</span><span class="ex"><i></i>Exhaust</span><span class="lim"><i></i>Inlet limit ${limit} °C</span><span>°C · TR time</span></div>`;
  }

  /* ---------- IPMI sekmesi: sunucunun BMC sensörleri (results_exporter/bmc.py), sekme açıkken 5 s'de bir ---------- */
  function startBmc(id) {
    if (bmcTimer && bmcTimer.id === id) return;
    stopBmc();
    const tick = () => loadBmc(id).then((v) => bmc.set(id, v)).catch(() => bmc.set(id, bmc.get(id) && bmc.get(id) !== 'err' ? bmc.get(id) : 'err'))
      .finally(() => { if (!modal.hidden && curTab === 'ipmi' && bmcTimer && bmcTimer.id === id) renderModal(); });
    bmcTimer = { id, h: setInterval(tick, BMC_POLL) };
    if (!bmc.has(id)) bmc.set(id, null);
    tick();
  }
  function stopBmc() { if (bmcTimer) { clearInterval(bmcTimer.h); bmcTimer = null; } }
  const BMC_STATE = { ok: 'OK', warning: 'Warning', critical: 'Critical', na: '—' };
  function ipmiHtml(d) {
    const v = bmc.get(d.id);
    if (!v) return '<p class="dev-empty">Reading sensors…</p>';
    if (v === 'err') return '<p class="dev-empty">The BMC did not respond.</p>';
    const groups = [];
    for (const x of v.sensors) { let g = groups.find((y) => y.name === x.group); if (!g) groups.push(g = { name: x.group, rows: [] }); g.rows.push(x); }
    const fmt = (x) => (x.value == null ? '<i>No reading</i>' : typeof x.value === 'number'
      ? `${esc(x.value.toLocaleString('en-US', { minimumFractionDigits: x.unit === 'A' ? 2 : x.unit === '°C' ? 1 : 0 }))} ${esc(x.unit)}` : esc(x.value));
    const lim = (x) => (x.warn != null ? `${x.warn} / ${x.crit} ${esc(x.unit)}` : '—');
    const tbl = (g) => `<h3>${esc(g.name)}</h3><table class="dev-tbl bmc"><thead><tr><th>Sensor</th><th>Reading</th><th>Warning / critical</th><th>Status</th></tr></thead><tbody>${
      g.rows.map((x) => `<tr><td>${esc(x.name)}</td><td>${fmt(x)}</td><td>${lim(x)}</td><td><span class="bmc-st ${x.status}">${BMC_STATE[x.status] || '—'}</span></td></tr>`).join('')}</tbody></table>`;
    const ev = v.events.length ? `<h3>Event log</h3><table class="dev-tbl"><thead><tr><th>Sensor</th><th>Event</th><th>Status</th></tr></thead><tbody>${
      v.events.map((e) => `<tr><td>${esc(e.sensor)}</td><td>${esc(e.text)}</td><td><span class="bmc-st ${e.status}">${BMC_STATE[e.status]}</span></td></tr>`).join('')}</tbody></table>` : '';
    return `<h3>Now · ${trClock(v.t)} TR</h3>${groups.map(tbl).join('')}${ev}
      <p class="dev-src">Source: room thermal model and NetBox (power draw, PSU inputs, power feed, status)</p>`;
  }

  /** Kabin dışı ekipman kartı: yalnızca ad ve bir sayfa bağlantısı. */
  function showCard({ title, href, link }) {
    if (rack) { rack = null; hot = null; sel = null; onHover(null); }
    el.classList.add('card');
    el.setAttribute('aria-label', title);
    el.innerHTML = `
      <header class="rp-head">
        <div><h2>${esc(title)}</h2></div>
        <button class="x" type="button" aria-label="Close panel">&times;</button>
      </header>
      ${href ? `<a class="rp-link" href="${esc(href)}">${esc(link)} →</a>` : '<div class="rp-pad"></div>'}`;
    el.hidden = false;
  }

  function show(r, selKey = null) {
    el.classList.remove('card');
    el.setAttribute('aria-label', 'Rack');
    const changed = !rack || rack.index !== r.index;
    rack = r; sel = selKey;
    if (changed) { hot = null; el.querySelector('.rp-list')?.scrollTo(0, 0); el.innerHTML = ''; }
    render();
    el.hidden = false;
  }
  function hide() {
    if (el.hidden) return;
    el.hidden = true; rack = null; hot = null; sel = null;
    onHover(null); onClose();
  }

  return {
    show, showCard, hide, mark, select,
    get rackIndex() { return rack ? rack.index : null; },
    get open() { return !el.hidden; },
    /** Canlı güncelleme (NetBox senkronizasyonu): açık kabinin verisini yeniler. */
    update(r) { if (rack && r && r.index === rack.index) { rack = r; render(); if (!modal.hidden) renderModal(); } },
    /** Esc: önce modal, sonra panel kapanır. Bir şey kapattıysa true. */
    escape() {
      if (!modal.hidden) { closeModal(); return true; }
      if (!el.hidden) { hide(); return true; }
      return false;
    },
  };
}
