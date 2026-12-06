"""Rebuild the cooling and GPU pages from their templates and the JSON results (pages embed their data inline).
The pages are served by the web app, so they are written to ../../app/pages.
The 200/600-core placement page and the XGBoost cooling page are published snapshots there (no builder)."""
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
import json
PAGES = "../../app/pages"

# --- Cooling optimisation page
d = json.load(open("../data/cooling_opt.json"))
t = open("cooling_tpl.html").read().replace("__DATA__", json.dumps(d, separators=(",", ":")))
open(f"{PAGES}/bitnet_cooling.html", "w").write(t)

# --- GPU sharing page
g = json.load(open("../data/gpu_share.json")); dev = json.load(open("../data/devices_bitnet.json"))
gn = {s["name"] for s in g["servers"]}
servers = [dict(rack=s["rack"], U=s["U"], n=s["n"]) for s in g["servers"]]
others = [dict(rack=x["rack"], U=float(x["position"])) for x in dev if x["position"] is not None and x["name"] not in gn]
runs = {j: {k: dict(kw=r[k]["kw"], servers_on=r[k]["servers_on"], gpus_alloc=r[k]["gpus_alloc"], util=r[k]["util"], slow=r[k].get("slow", 0),
                    per=[dict(p=round(p["p"], 1), on=p["on"], load=round(p["load"], 3)) for p in r[k]["per"]]) for k in ("base", "off", "rt")}
        for j, r in g["runs"].items()}
t = open("gpu_tpl.html").read().replace("__DATA__", json.dumps(dict(servers=servers, others=others, runs=runs), separators=(",", ":")))
open(f"{PAGES}/bitnet_gpu.html", "w").write(t)
print("pages rebuilt")
