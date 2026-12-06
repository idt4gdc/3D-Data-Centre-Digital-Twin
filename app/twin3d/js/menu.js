// Left menu (pages of this room + filters) and the room switcher (top right).
// All links are relative to this page (/twin3d/), so the app also works under a sub-path on a
// remote server (e.g. https://host/bitnet/twin3d/). Never use absolute or machine paths here.

// Pages of the current room, shown in the left menu.
const PAGES = [
  { href: './', label: '3D Bitnet Room' },
  { href: '../pages/ontology/', label: 'Ontology' },
  // Group: a heading that opens / closes its sub-pages (open by default if one of them is the current page)
  { label: 'Job Placement/Scheduling', children: [
    { href: '../pages/bitnet_200core.html', label: '200 / 600-Core Placement' },
    { href: '../pages/bitnet_cooling.html', label: 'Cooling Optimization' },
    { href: '../pages/bitnet_gpu.html', label: 'Simulated GPU Sharing' },
  ] },
  // v1 (bitnet_device_selection.html, masa sahnesi) menüde yok; yalnızca doğrudan adresle açılır (kullanıcı kararı, 2026-11-30)
  { href: '../pages/bitnet_device_selection_v2.html', label: 'Device Selection (CPU/GPU/FPGA)' },
  // AutoRouter: Bitnet_AutoRouter_Room_Demo/pages'ten alındı, içerik aynı; yalnız açık tema, Home butonu ve Base varsayılan (2026-12-04)
  { href: '../pages/bitnet_autorouter.html', label: 'AutoRouter' },
  // Auto Router (bitnet_auto_router.html) ve Transformer (bitnet_transformer_v2.html, v1 bitnet_transformer.html) menüde yok;
  // dosyalar duruyor, yalnızca doğrudan adresle açılır (kullanıcı kararı, 2026-12-03)
  { href: '../pages/bitnet_sustainability.html', label: 'Sustainability' },
];

// UK rooms (hall.html?site=...): the 3D room, then Forecasting (opens on the same site) and Scheduling (all three sites).
const UK_PAGES = [
  { href: './hall.html?site=london', label: '3D Room', keepSite: true },
  { href: '../pages/uk_forecasting.html', label: 'Forecasting', withSite: true },
  { href: '../pages/uk_scheduling.html', label: 'Scheduling' },
];

// Rooms by region, shown in the room switcher. To add a room, add an entry to its region:
//   { id: 'x', label: 'X Room', href: '../x/' }
const REGIONS = [
  { id: 'TR', label: 'Türkiye', rooms: [{ id: 'bitnet', label: 'Bitnet Room', href: './' }] },
  { id: 'UK', label: 'United Kingdom', rooms: [
    { id: 'london', label: 'London Room', href: './hall.html?site=london' },
    { id: 'reading', label: 'Reading Room', href: './hall.html?site=reading' },
    { id: 'edinburgh', label: 'Edinburgh Room', href: './hall.html?site=edinburgh' },
  ] },
];

const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const here = new URL(location.href);
// Same page; if the link names a site (?site=...), the site must match too (the three UK rooms share one page)
const samePage = (href) => {
  const u = new URL(href, here);
  return u.pathname === here.pathname && (!u.searchParams.has('site') || u.searchParams.get('site') === here.searchParams.get('site'));
};
const IS_UK = document.body.dataset.region === 'UK';

/* ---------- Left menu ---------- */
const btn = document.getElementById('menu-btn');
const panel = document.getElementById('menu');
const link = (p) => `<a href="${esc(p.href)}"${samePage(p.href) ? ' aria-current="page"' : ''}>${esc(p.label)}</a>`;
// On a UK room the page link points to the room being shown
const UK_SITE = encodeURIComponent(here.searchParams.get('site') || 'london');
const SHOWN = IS_UK ? UK_PAGES.map((p) => (p.keepSite ? { ...p, href: `./hall.html?site=${UK_SITE}` }
  : p.withSite ? { ...p, href: `${p.href}?site=${UK_SITE}` } : p)) : PAGES;
document.getElementById('menu-pages').innerHTML = SHOWN.map((p, i) => {
  if (!p.children) return link(p);
  const open = p.children.some((c) => samePage(c.href));
  return `<button type="button" class="menu-group" aria-expanded="${open}" aria-controls="menu-sub-${i}">${esc(p.label)}<i class="menu-caret"></i></button>` +
    `<div class="menu-sub" id="menu-sub-${i}"${open ? '' : ' hidden'}>${p.children.map(link).join('')}</div>`;
}).join('');
document.getElementById('menu-pages').addEventListener('click', (e) => {
  const g = e.target.closest('.menu-group');
  if (!g) return;
  const open = g.getAttribute('aria-expanded') !== 'true';
  g.setAttribute('aria-expanded', String(open));
  document.getElementById(g.getAttribute('aria-controls')).hidden = !open;
});

/* ---------- Room switcher ---------- */
const roomBtn = document.getElementById('room-btn');
const roomPanel = document.getElementById('rooms');
const current = REGIONS.flatMap((r) => r.rooms.map((m) => ({ ...m, region: r.id }))).find((m) => samePage(m.href));
let shownRegion = current ? current.region : REGIONS[0].id;
roomBtn.setAttribute('aria-label', `Room: ${current ? `${current.region} ${current.label}` : 'none'}. Change room`);
roomBtn.innerHTML = current
  ? `<span class="room-reg">${esc(current.region)}</span>${esc(current.label)}<i class="room-caret"></i>`
  : `Rooms<i class="room-caret"></i>`;

function renderRooms() {
  const reg = REGIONS.find((r) => r.id === shownRegion);
  roomPanel.innerHTML =
    `<div class="room-tabs" role="tablist" aria-label="Region">` +
    REGIONS.map((r) => `<button type="button" role="tab" data-reg="${esc(r.id)}" aria-selected="${r.id === shownRegion}" title="${esc(r.label)}">${esc(r.id)}</button>`).join('') +
    `</div><div class="room-list" role="tabpanel" aria-label="${esc(reg.label)}">` +
    (reg.rooms.length
      ? reg.rooms.map((m) => `<a href="${esc(m.href)}"${current && m.id === current.id ? ' aria-current="page"' : ''}>${esc(m.label)}</a>`).join('')
      : `<div class="room-empty">No rooms yet</div>`) +
    `</div>`;
}
roomPanel.addEventListener('click', (e) => {
  const t = e.target.closest('[data-reg]');
  if (t) { shownRegion = t.dataset.reg; renderRooms(); roomPanel.querySelector(`[data-reg="${shownRegion}"]`).focus(); }
});

/* ---------- Open / close (one popup at a time) ---------- */
const popups = [[btn, panel], [roomBtn, roomPanel]];
function setOpen(b, p, open) {
  b.setAttribute('aria-expanded', String(open));
  p.hidden = !open;
  if (open) {
    for (const [ob, op] of popups) if (op !== p) setOpen(ob, op, false);
    if (p === roomPanel) renderRooms();
    const f = p.querySelector('[aria-current="page"], a, button');
    if (f) f.focus();
  }
}
for (const [b, p] of popups) {
  b.addEventListener('click', (e) => { e.stopPropagation(); setOpen(b, p, b.getAttribute('aria-expanded') !== 'true'); });
}
document.addEventListener('pointerdown', (e) => {
  for (const [b, p] of popups) if (!p.hidden && !p.contains(e.target) && !b.contains(e.target)) setOpen(b, p, false);
});
// Esc closes an open popup; the scene's Esc (back to the overview) does not fire in that case
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape') return;
  for (const [b, p] of popups) if (!p.hidden) { e.stopPropagation(); setOpen(b, p, false); b.focus(); }
}, true);
