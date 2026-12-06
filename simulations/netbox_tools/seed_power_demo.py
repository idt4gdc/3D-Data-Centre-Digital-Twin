"""Write a DEMO power draw (W) to every rack-mounted device of the Bitnet room in NetBox.

There is no measured power in NetBox yet (no PDU / IPMI telemetry). The 3D room colors each device by
the device custom field `power_draw_w` relative to its rated maximum (the largest `maximum_draw` of its
power ports). This script fills that field with an estimate until real telemetry writes the same field:

    power_draw_w = idle + u * (max_draw - idle)
      idle      device type custom field idle_power_w (itself a demo assumption in NetBox)
      max_draw  largest maximum_draw of the device's power ports
      u         load 0..1:
                  CPU servers   order from the 600-core Base scenario (../data/newroom600.json, "kb" / "cap"), spread to a
                                realistic range (25.11.2026, docs/issue_guc_oranlari.md):
                                  servers with work: 2 busiest 100 %, the rest 90 % -> 60 % in the same order
                                  servers without work: 20-40 % (BASE_LEVELS, by name order; Barroso & Hoelzle 2007:
                                  servers mostly run at 10-50 %, rarely fully idle)
                                levels tuned so the room IT load stays close to the agreed 32.6 kW
                  GPU servers   GPU load of the 20-job Base run (../data/gpu_share.json) divided by the server's GPU count
                                (the file gives the load in GPUs, e.g. 0.9 = 0.9 GPU of work; before 25.11.2026 it was
                                used undivided, which overstated GPU servers)
                  others        typical constant by role (ROLE_LOAD below)
                  offline / failed devices: u = 0 (idle power; they are not counted in the IT load anyway)

The field is created if missing. Run after the stack in the project root is up:   python3 seed_power_demo.py
Environment: NETBOX_URL (default http://localhost:<NETBOX_PORT from the .env, else 8091>), NETBOX_ENV (path of the .env,
default: the project root .env), NETBOX_LOCATION (default "Bitnet odası"). Add --dry-run to only print the values.
"""
import json, os, sys, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
env_path = Path(os.environ.get("NETBOX_ENV", HERE.parent.parent / ".env"))
env = {}
for line in env_path.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1); env[k.strip()] = v.strip()
URL = os.environ.get("NETBOX_URL", f"http://localhost:{env.get('NETBOX_PORT', '8091')}").rstrip("/")
TOKEN = f"nbt_{env['NETBOX_API_KEY']}.{env['NETBOX_API_TOKEN']}"
LOCATION = os.environ.get("NETBOX_LOCATION", "Bitnet odası")
DRY = "--dry-run" in sys.argv
FIELD = "power_draw_w"
ROLE_LOAD = {"Storage Server": 0.35, "Network Switch": 0.5, "Appliance": 0.3}
DEFAULT_LOAD = 0.3
TOP_FULL = 2                                              # en meşgul kaç CPU sunucusu %100
BUSY_HI, BUSY_LO = 0.90, 0.60                             # kalan meşgul CPU sunucuları bu aralıkta (sıra korunur)
BASE_LEVELS = [0.20, 0.25, 0.20, 0.30, 0.20, 0.35, 0.20, 0.40, 0.20, 0.25]  # işi olmayan CPU sunucuları (ad sırasıyla döner)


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


# 1. Custom field
if not all_pages(f"/api/extras/custom-fields/?name={FIELD}"):
    spec = dict(name=FIELD, label="Power draw (W)", type="integer", object_types=["dcim.device"], required=False,
                validation_minimum=0, group_name="Power", weight=100,
                description="Current power draw in watts. DEMO ESTIMATE (simulations/netbox_tools/seed_power_demo.py) "
                            "until PDU/IPMI telemetry writes this field.")
    print("would create" if DRY else "creating", "custom field", FIELD)
    if not DRY:
        call("POST", "/api/extras/custom-fields/", spec)

# 2. Devices of the room and their rated maximum
loc = all_pages("/api/dcim/locations/?name=" + urllib.parse.quote(LOCATION))[0]
racks = [r for r in all_pages(f"/api/dcim/racks/?location_id={loc['id']}")
         if str((r.get("custom_fields") or {}).get("provenance") or "").startswith("Gerçek")]
q = "&".join(f"rack_id={r['id']}" for r in racks)
devices = [d for d in all_pages(f"/api/dcim/devices/?{q}") if d["position"] is not None]
max_draw = {}
for p in all_pages(f"/api/dcim/power-ports/?{q}"):
    max_draw[p["device"]["id"]] = max(max_draw.get(p["device"]["id"], 0), p["maximum_draw"] or 0)
types = {}

# 3. Load per device from the project's simulation results
raw = {s["name"]: s["kb"] / s["cap"] for s in json.loads((DATA / "newroom600.json").read_text())["servers"]}
active = {d["name"] for d in devices if d["status"]["value"] == "active"}
busy = sorted([n for n in raw if raw[n] > 0 and n in active], key=lambda n: (-raw[n], n))
idle = sorted(n for n in raw if raw[n] == 0 and n in active)
cpu = {n: 0.0 for n in raw}                                # kapalı / arızalı: boşta
for r, n in enumerate(busy):
    cpu[n] = 1.0 if r < TOP_FULL else round(BUSY_HI - (BUSY_HI - BUSY_LO) * (r - TOP_FULL) / max(1, len(busy) - TOP_FULL - 1), 2)
for i, n in enumerate(idle):
    cpu[n] = BASE_LEVELS[i % len(BASE_LEVELS)]
gs = json.loads((DATA / "gpu_share.json").read_text())
gpu = {s["name"]: (min(1.0, p["load"] / s["n"]) if s["name"] in active else 0.0)
       for s, p in zip(gs["servers"], gs["runs"]["20"]["base"]["per"])}

updates, rows = [], []
for d in devices:
    t = d["device_type"]["id"]
    if t not in types:
        types[t] = call("GET", f"/api/dcim/device-types/{t}/")["custom_fields"]
    idle, mx, role = types[t].get("idle_power_w"), max_draw.get(d["id"]), d["role"]["name"]
    if not mx or idle is None:
        rows.append((d["name"], role, None, None, None)); continue
    u = gpu.get(d["name"], cpu.get(d["name"], ROLE_LOAD.get(role, DEFAULT_LOAD)))
    w = round(idle + u * (mx - idle))
    rows.append((d["name"], role, round(u, 2), w, mx))
    updates.append({"id": d["id"], "custom_fields": {FIELD: w}})

for r in sorted(rows):
    print(f"{r[0]:10} {r[1]:16} u={r[2]}  {r[3]} W / {r[4]} W" + (f"  ({100 * r[3] / r[4]:.0f}%)" if r[3] else "  (no data)"))
print(f"{len(updates)} devices, total {sum(u['custom_fields'][FIELD] for u in updates) / 1000:.2f} kW")
if not DRY and updates:
    for i in range(0, len(updates), 50):
        call("PATCH", "/api/dcim/devices/", updates[i:i + 50])
    print("written to NetBox")
