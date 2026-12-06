"""Rebuild data/devices_bitnet.json from the Bitnet room NetBox (site "idt-bitnet" = "Bitnet odasi", racks K1-K4).

Fields: name, rack, role, model, position (U), maxw (largest PSU maximum_draw of the device), cores / gpus / idle / gpu_model
(device-type custom fields cpu_cores, gpu_count, idle_power_w, gpu_model). Those custom fields are DEMO ASSUMPTIONS in NetBox
(hardware_source says so). Rack PDUs (role Pdu) are left out; devices without a PSU power port keep maxw = null.

Run after the stack in the project root is up (docker compose up -d):   python3 export_devices.py
Environment: NETBOX_URL (default http://localhost:<NETBOX_PORT from the .env, else 8091>), NETBOX_ENV (path of the .env, default: the project root .env).
"""
import json, os, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
env_path = Path(os.environ.get("NETBOX_ENV", HERE.parent.parent / ".env"))
env = {}
for line in env_path.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1); env[k.strip()] = v.strip()
URL = os.environ.get("NETBOX_URL", f"http://localhost:{env.get('NETBOX_PORT', '8091')}")
TOKEN = f"nbt_{env['NETBOX_API_KEY']}.{env['NETBOX_API_TOKEN']}"
SITE = os.environ.get("NETBOX_SITE", "idt-bitnet")

def get(path):
    req = urllib.request.Request(URL + path, headers={"Authorization": "Bearer " + TOKEN, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

def all_pages(path):
    out, url = [], path + ("&" if "?" in path else "?") + "limit=500"
    while url:
        page = get(url); out += page["results"]
        url = page["next"].replace(URL, "") if page.get("next") else None
    return out

devices = all_pages(f"/api/dcim/devices/?site={SITE}")
ports = {}
for p in all_pages(f"/api/dcim/power-ports/?site={SITE}"):
    ports.setdefault(p["device"]["id"], []).append(p.get("maximum_draw") or 0)
types = {}
rows = []
for d in devices:                    # keep the order NetBox returns (the simulations were run with this order)
    if d["role"]["name"] == "Pdu":   # rack PDUs are not IT load
        continue
    t = d["device_type"]["id"]
    if t not in types:
        types[t] = get(f"/api/dcim/device-types/{t}/")["custom_fields"]
    cf = types[t]; mw = max(ports.get(d["id"], [0])) or None
    rows.append(dict(name=d["name"], rack=d["rack"]["name"] if d.get("rack") else None, role=d["role"]["name"], model=d["device_type"]["model"],
                     position=d["position"], maxw=mw, cores=cf.get("cpu_cores"), gpus=cf.get("gpu_count"), idle=cf.get("idle_power_w"), gpu_model=cf.get("gpu_model")))
out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "data" / "devices_bitnet.json"
out.write_text(json.dumps(rows, indent=1))
print(f"{len(rows)} devices written to {out}")
