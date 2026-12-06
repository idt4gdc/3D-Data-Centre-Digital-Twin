"""Bitnet odası lokasyonuna PUE ve karbon hesabının girdilerini NetBox alanı olarak yazar.

3D odadaki Carbon filtresi bu alanları okur ve PUE'yu canlı hesaplar (IT load NetBox'tan, her durum yenilemesinde):

    tesis gücü = IT + IT / cooling_cop + IT * (1 / ups_efficiency - 1) + fixed_overhead_kw
    PUE        = tesis gücü / IT
    CO2 (kg/h) = tesis gücü (kW) * co2_kg_per_kwh

  co2_kg_per_kwh     0.469  Türkiye şebeke katsayısı (kullanıcı, 2026-11-25)
  cooling_cop        3.0    chiller verimi; Cooling Optimization sayfasındaki varsayımla aynı (18 °C besleme)
  ups_efficiency     0.95   APC Symmetra PX veri sayfası (%35-100 yükte >= %95)
  fixed_overhead_kw  yükle değişmeyen tüketim: chiller fan/pompaları (2 x 70 kW kurulu, düşük yükte de çalışır),
                     InRow fanları, UPS boştaki kaybı, aydınlatma, ofis. Ölçüm yok; takımın kullandığı PUE 1.72 ile
                     aynı sonucu verecek şekilde bugünkü IT load'dan hesaplanır (TARGET_PUE).
Sabit kısım yüzünden IT load düşerse (sunucu kapanır/arızalanır) PUE yükselir; odadaki her cihaz açık olsa bile
(IT ~33.5 kW) PUE 1.70'in altına inmez.

Hiçbir mevcut değer değişmez: yalnızca lokasyona 4 yeni alan eklenir.
Kullanım (kök dizindeki yığın açıkken):   python seed_pue.py [--dry-run]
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

TARGET_PUE = 1.72      # takımın kullandığı değer (karşı taraf, aynı NetBox)
CO2 = 0.469
COP = 3.0
UPS_EFF = 0.95


def call(method, path, body=None):
    req = urllib.request.Request(URL + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + TOKEN, "Accept": "application/json", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r) if r.status != 204 else None


def all_pages(path):
    out, url = [], path + ("&" if "?" in path else "?") + "limit=500"
    while url:
        page = call("GET", url); out += page["results"]
        url = page["next"].replace(URL, "") if page.get("next") else None
    return out


# 1. Bugünkü IT load: odadaki açık cihazların power_draw_w toplamı (3D odadaki IT LOAD ile aynı kapsam)
loc = all_pages("/api/dcim/locations/?name=" + urllib.parse.quote(LOCATION))[0]
racks = [r for r in all_pages(f"/api/dcim/racks/?location_id={loc['id']}")
         if str((r.get("custom_fields") or {}).get("provenance") or "").startswith("Gerçek")]
q = "&".join(f"rack_id={r['id']}" for r in racks)
devs = all_pages(f"/api/dcim/devices/?{q}&status=active&fields=id,name,custom_fields")
it_kw = sum((d.get("custom_fields") or {}).get("power_draw_w") or 0 for d in devs) / 1000
fixed = round((TARGET_PUE - 1 - 1 / COP - (1 / UPS_EFF - 1)) * it_kw, 2)
facility = it_kw + it_kw / COP + it_kw * (1 / UPS_EFF - 1) + fixed
print(f"IT {it_kw:.3f} kW · cooling {it_kw / COP:.2f} · UPS loss {it_kw * (1 / UPS_EFF - 1):.2f} · fixed {fixed:.2f} "
      f"-> facility {facility:.2f} kW, PUE {facility / it_kw:.3f}, CO2 {facility * CO2:.2f} kg/h")

FIELDS = [
    ("co2_kg_per_kwh", "CO2 factor (kg/kWh)", CO2, "Grid emission factor, Türkiye."),
    ("cooling_cop", "Cooling COP", COP, "Chiller efficiency (heat removed / electricity). Same as the cooling simulation (18 C supply). Not measured."),
    ("ups_efficiency", "UPS efficiency", UPS_EFF, "APC Symmetra PX datasheet: >= 95% at 35-100% load."),
    ("fixed_overhead_kw", "Fixed overhead (kW)", fixed, "Load-independent consumption: chiller fans/pumps, InRow fans, UPS no-load loss, "
                                                           "lighting, office. Not measured; set so the room matches the team's PUE 1.72 "
                                                           "(simulations/netbox_tools/seed_pue.py)."),
]
for i, (name, label, _, desc) in enumerate(FIELDS):
    if all_pages(f"/api/extras/custom-fields/?name={name}"):
        continue
    print("would create" if DRY else "creating", "custom field", name)
    if not DRY:
        call("POST", "/api/extras/custom-fields/", dict(name=name, label=label, type="decimal", object_types=["dcim.location"],
                                                       required=False, group_name="Energy", weight=200 + i * 10, description=desc))
values = {name: v for name, _, v, _ in FIELDS}
print(("would write" if DRY else "writing"), values, "to location", LOCATION)
if not DRY:
    call("PATCH", f"/api/dcim/locations/{loc['id']}/", {"custom_fields": values})
    print("done (no existing value changed)")
