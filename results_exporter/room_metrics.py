"""Bitnet odasının canlı sayıları (NetBox'tan), Grafana panoları için Prometheus metin biçiminde.

3B odanın üst bandıyla AYNI hesap (app/twin3d/js/app.js: roomSummary / energyOf), aynı kapsam:
  IT yükü = durumu "açık" olan, power_draw_w'si ve anma gücü (power portu maximum_draw) olan cihazların toplamı
  tesis gücü = IT + IT/COP + IT·(1/η − 1) + sabit tüketim;  PUE = tesis / IT;  CO₂ = tesis × katsayı
Girdiler (COP, UPS verimi, sabit tüketim, CO₂ katsayısı) NetBox'taki "Bitnet odası" lokasyon alanlarıdır (seed_pue.py);
biri eksikse tesis gücü, PUE ve CO₂ YAZILMAZ (tahmin yok).

Odada yerinde yenilenebilir üretim yok (3B odadaki CO₂ da tüm tesis gücünü şebekeden sayar): şebeke gücü = tesis gücü.
Bu kopyada olmayan veriler (kabin giriş sıcaklığı, delta-T, güneş paneli, 24 saatlik KPI'lar) üretilmez; o paneller boş kalır.
"""
import json
import math
import os
import time
import urllib.parse
import urllib.request

NETBOX = os.environ.get("NETBOX_URL", "").rstrip("/")
TOKEN = os.environ.get("NETBOX_TOKEN", "")
SITE, LOCATION, DC = "idt-bitnet", "Bitnet odası", "idt-bitnet"
OFF_STATES = {"offline", "decommissioning", "planned", "staged", "inventory"}   # app.js ile aynı
FAULT_STATES = {"failed"}
STATIC_TTL = 600        # kabinler, cihaz tipleri, anma güçleri: 10 dk'da bir
_static = {"at": 0.0}


def _get(path):
    req = urllib.request.Request(NETBOX + "/api/dcim/" + path,
                                 headers={"Authorization": "Token " + TOKEN, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def _all(path):
    out, data = [], _get(path)
    out += data["results"]
    while data.get("next"):
        data = _get(urllib.parse.urlsplit(data["next"]).path.split("/api/dcim/")[1] + "?" + urllib.parse.urlsplit(data["next"]).query)
        out += data["results"]
    return out


def _load_static():
    if time.time() - _static["at"] < STATIC_TTL and "racks" in _static:
        return
    loc = next(l for l in _all(f"locations/?site={SITE}&limit=200") if l["name"] == LOCATION)
    racks = [r for r in _all(f"racks/?location_id={loc['id']}&limit=1000")
             if str((r.get("custom_fields") or {}).get("provenance") or "").startswith("Gerçek")]
    types = {t["id"]: t.get("u_height") for t in _all("device-types/?limit=1000&fields=id,u_height")}
    ports = _all("power-ports/?" + "&".join(f"rack_id={r['id']}" for r in racks) + "&fields=id,device,maximum_draw&limit=1000")
    rated = {}
    for p in ports:
        if p.get("device") and p.get("maximum_draw"):
            rated[p["device"]["id"]] = max(rated.get(p["device"]["id"], 0), p["maximum_draw"])
    _static.update(at=time.time(), loc_id=loc["id"], racks=racks, types=types, rated=rated)


def _esc(v):
    return str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def metrics_text():
    if not NETBOX or not TOKEN:
        raise RuntimeError("NETBOX_URL / NETBOX_TOKEN tanımlı değil")
    _load_static()
    rack_ids = [r["id"] for r in _static["racks"]]
    loc = _get(f"locations/{_static['loc_id']}/")
    devices = _all(f"devices/?location_id={_static['loc_id']}&" + "&".join(f"rack_id={i}" for i in rack_ids) + "&limit=1000")

    def energy_param(key):
        return _num((loc.get("custom_fields") or {}).get(key))
    co2, cop, ups, fixed = (energy_param(k) for k in ("co2_kg_per_kwh", "cooling_cop", "ups_efficiency", "fixed_overhead_kw"))
    params_ok = bool(co2 and co2 > 0 and cop and cop > 0 and ups and 0 < ups <= 1 and fixed is not None and fixed >= 0)

    racks = {r["name"]: 0.0 for r in _static["racks"]}
    servers = {"on": 0, "off": 0, "out_of_service": 0}
    # 3B bantla aynı kapsam: güç portu (anma gücü) olan tüm cihazlar (bugün 94; switch ve cihazlar dahil)
    devices_by_state = {"on": 0, "off": 0, "out_of_service": 0}
    dev_lines, util_lines, it_w, rated_w = [], [], 0.0, 0.0
    for d in devices:
        if d.get("position") is None or not _static["types"].get((d.get("device_type") or {}).get("id")):
            continue                                   # 3B odada çizilmeyen (kabine monte olmayan) cihaz
        status = (d.get("status") or {}).get("value")
        state = "fault" if status in FAULT_STATES else "off" if status in OFF_STATES else "on"
        rack = (d.get("rack") or {}).get("name", "")
        role = ((d.get("role") or {}).get("slug") or "")
        if "server" in role:
            servers["out_of_service" if state == "fault" else state] += 1
        if _static["rated"].get(d["id"]):
            devices_by_state["out_of_service" if state == "fault" else state] += 1
            rated_w += _static["rated"][d["id"]]       # 3B bandın "max draw"ı: kurulu TÜM cihazlar (yalnızca açıklar değil)
        u = _num((d.get("custom_fields") or {}).get("utilization_pct"))
        if state == "on" and u is not None and 0 <= u <= 100 and _static["rated"].get(d["id"]):
            # 3B Utilization filtresiyle aynı kapsam: açık, anma gücü ve utilization_pct değeri olan cihazlar
            util_lines.append(f'dc_device_utilization_percent{{dc="{DC}",rack="{_esc(rack)}",device="{_esc(d["name"])}",role="{_esc(role)}"}} {u:.10g}')
        w = _num((d.get("custom_fields") or {}).get("power_draw_w"))
        if state == "on" and w is not None and w >= 0 and _static["rated"].get(d["id"]):
            it_w += w
            racks[rack] = racks.get(rack, 0.0) + w
            dev_lines.append(f'dc_device_power_watts{{dc="{DC}",rack="{_esc(rack)}",device="{_esc(d["name"])}",role="{_esc(role)}"}} {w:.10g}')

    out = []

    def fam(name, help_, lines):
        out.extend([f"# HELP {name} {help_}", f"# TYPE {name} gauge", *lines])
    fam("dc_servers", "Servers by state (devices whose role contains 'server'; off = offline family, out_of_service = failed).",
        [f'dc_servers{{dc="{DC}",state="{s}"}} {n}' for s, n in servers.items()])
    fam("dc_devices", "Devices by state, same scope as the 3D room band (every device with a rated power; off = offline family, out_of_service = failed).",
        [f'dc_devices{{dc="{DC}",state="{s}"}} {n}' for s, n in devices_by_state.items()])
    fam("dc_device_power_watts", "Power draw of a running device (NetBox power_draw_w; only devices that are on and have a rated power).", dev_lines)
    fam("dc_device_utilization_percent", "Utilization of a running device (NetBox utilization_pct; same scope as the 3D Utilization filter).", util_lines)
    if rated_w > 0:
        fam("dc_max_draw_kw", "Max draw: NetBox maximum_draw of ALL installed devices with a rated power (not only the ones on).",
            [f'dc_max_draw_kw{{dc="{DC}"}} {rated_w / 1000:.10g}'])
    fam("dc_rack_active_power_kw", "Rack IT power: sum of its running devices.",
        [f'dc_rack_active_power_kw{{dc="{DC}",rack="{_esc(r)}"}} {w / 1000:.10g}' for r, w in racks.items()])
    if it_w > 0:
        it = it_w / 1000
        fam("dc_it_power_kw", "Room IT load: the running devices that have a power value.", [f'dc_it_power_kw{{dc="{DC}"}} {it:.10g}'])
        if params_ok:
            cooling, ups_loss = it / cop, it * (1 / ups - 1)
            facility = it + cooling + ups_loss + fixed
            fam("dc_cooling_power_kw", "Cooling power: IT / COP (NetBox location field cooling_cop).", [f'dc_cooling_power_kw{{dc="{DC}"}} {cooling:.10g}'])
            fam("dc_facility_power_kw", "Facility power: IT + cooling + UPS loss + fixed overhead.", [f'dc_facility_power_kw{{dc="{DC}"}} {facility:.10g}'])
            fam("dc_grid_power_kw", "Grid draw: no on-site generation in the room, so equal to the facility power.", [f'dc_grid_power_kw{{dc="{DC}"}} {facility:.10g}'])
            fam("dc_grid_carbon_intensity_kg_per_kwh", "Grid emission factor (NetBox location field co2_kg_per_kwh).", [f'dc_grid_carbon_intensity_kg_per_kwh{{dc="{DC}"}} {co2:.10g}'])
    return "\n".join(out) + "\n"
