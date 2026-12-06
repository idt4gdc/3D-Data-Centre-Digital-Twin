"""Bitnet odasındaki cihazlara NetBox alanı `utilization_pct` (cihaz yüzde kaç meşgul, 0–100) yazar.

Değer, NetBox'taki mevcut watt değerinden (power_draw_w) birebir geri hesaplanır; watt değerlerine DOKUNULMAZ:

    utilization_pct = 100 * (power_draw_w - idle) / (max_draw - idle)
      idle      cihaz tipi alanı idle_power_w
      max_draw  cihazın güç portlarının en büyük maximum_draw değeri

Böylece 3D odadaki Utilization ve Power aynı varsayımdan gelir ve birbirine uyar (seed_power_demo.py'deki u'nun aynısı).
Bilinen sorunlar (GPU oranı, sabit rol oranları): docs/issue_guc_oranlari.md. power_draw_w değişirse bu script yeniden çalıştırılmalı.

Kullanım (kök dizindeki yığın açıkken):   python seed_utilization.py [--dry-run]
Ortam: NETBOX_URL (varsayılan http://localhost:<.env NETBOX_PORT, yoksa 8091>), NETBOX_ENV (.env yolu), NETBOX_LOCATION.
"""
import json, os, sys, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
env_path = Path(os.environ.get("NETBOX_ENV", HERE.parent.parent / ".env"))
env = {}
for line in env_path.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1); env[k.strip()] = v.strip()
URL = os.environ.get("NETBOX_URL", f"http://localhost:{env.get('NETBOX_PORT', '8091')}").rstrip("/")
TOKEN = f"nbt_{env['NETBOX_API_KEY']}.{env['NETBOX_API_TOKEN']}"
LOCATION = os.environ.get("NETBOX_LOCATION", "Bitnet odası")
DRY = "--dry-run" in sys.argv
FIELD = "utilization_pct"


def call(method, path, body=None):
    req = urllib.request.Request(URL + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + TOKEN, "Accept": "application/json", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r) if r.status != 204 else None


def all_pages(path):
    out, url = [], path + ("&" if "?" in path else "?") + "limit=500"
    while url:
        page = call("GET", url); out += page["results"]
        url = page["next"].replace(URL, "") if page.get("next") else None
    return out


# 1. Alan (yoksa oluşturulur)
if not all_pages(f"/api/extras/custom-fields/?name={FIELD}"):
    spec = dict(name=FIELD, label="Utilization (%)", type="integer", object_types=["dcim.device"], required=False,
                validation_minimum=0, validation_maximum=100, group_name="Power", weight=110,
                description="Share of the device's capacity in use, 0-100. Derived from power_draw_w "
                            "(simulations/netbox_tools/seed_utilization.py); not measured.")
    print("would create" if DRY else "creating", "custom field", FIELD)
    if not DRY:
        call("POST", "/api/extras/custom-fields/", spec)

# 2. Odadaki cihazlar, anma güçleri ve idle değerleri
loc = all_pages("/api/dcim/locations/?name=" + urllib.parse.quote(LOCATION))[0]
racks = [r for r in all_pages(f"/api/dcim/racks/?location_id={loc['id']}")
         if str((r.get("custom_fields") or {}).get("provenance") or "").startswith("Gerçek")]
q = "&".join(f"rack_id={r['id']}" for r in racks)
devices = all_pages(f"/api/dcim/devices/?{q}")
max_draw = {}
for p in all_pages(f"/api/dcim/power-ports/?{q}&fields=id,device,maximum_draw"):
    max_draw[p["device"]["id"]] = max(max_draw.get(p["device"]["id"], 0), p["maximum_draw"] or 0)
idle_by_type = {t["id"]: (t.get("custom_fields") or {}).get("idle_power_w") for t in all_pages("/api/dcim/device-types/")}

# 3. Watt değerinden oran
updates, rows, skipped = [], [], []
for d in devices:
    w = (d.get("custom_fields") or {}).get("power_draw_w")
    mx, idle = max_draw.get(d["id"]), idle_by_type.get(d["device_type"]["id"])
    if w is None or not mx or idle is None or mx <= idle:
        skipped.append(d["name"]); continue
    pct = round(100 * min(1.0, max(0.0, (w - idle) / (mx - idle))))
    rows.append((d["name"], d["role"]["slug"], d["status"]["value"], w, idle, mx, pct))
    updates.append({"id": d["id"], "custom_fields": {FIELD: pct}})

for r in sorted(rows):
    print(f"{r[0]:10} {r[1]:15} {r[2]:8} {r[3]:5} W (idle {r[4]}, max {r[5]})  ->  {r[6]}%")
print(f"{len(updates)} devices written, {len(skipped)} without power data (PDU / blade): {', '.join(sorted(skipped))}")
if not DRY and updates:
    for i in range(0, len(updates), 50):
        call("PATCH", "/api/dcim/devices/", updates[i:i + 50])
    print("written to NetBox (power_draw_w unchanged)")
