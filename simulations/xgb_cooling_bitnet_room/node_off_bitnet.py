"""Node power-off study on the NEW Bitnet room server model (NetBox export 20 Nov 2026). COOLING IS NOT TOUCHED.

Servers: every Compute/GPU server device in site "Bitnet odasi" (blade chassis count as one unit), with cpu_cores, gpu_count,
idle_power_w (device-type fields, an assumption record in NetBox) and the per-device maximum draw. Storage, network, appliances stay on.
Cooling stays at the legacy baseline: supply 18 C, fans hold the CPU at 50 C, plant model of cooling_demo.py.
Jobs: GPU jobs need GPUs (capacity unit = GPU), CPU jobs need CPU cores on the compute servers. Demand = rho x capacity in both classes.
Policies: all-on spread / random subset / XGB basic subset / XGB extended subset (ranks W per capacity unit from inlet temperature +
the fan duty of the legacy controller + plant share). Headroom = spare powered-on capacity above demand. Standby of an off server = 10 W.
ASSUMED: U-position inlet term and rack heat coupling (HEAT_K from the OpenFOAM run, 2e-5 K/W), thermal/fan constants, any GPU type can run any GPU job,
boot energy and delay not modelled. Training data are generated from the same physics model.
Run: PLANT=econ TOUT_MEAN=14 TOUT_SD=6 OUT=node_off_bitnet_mild.json python3 -I node_off_bitnet.py
"""
import json, os, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cooling_demo as C
R = C.R
HERE = Path(__file__).resolve().parent
STANDBY_W = 10.0
HEAT_K = float(os.environ.get("HEAT_K", 2e-5))
IDLE_SCALE = float(os.environ.get("IDLE_SCALE", 1.0))
RHOS = [0.05, 0.10, 0.20, 0.30, 0.50, 0.70, 0.90]
MARGINS = [0.0, 0.10, 0.25, 0.50]


class Hall:
    pass


def build():
    dev = json.loads((HERE / "devices_bitnet.json").read_text())
    h = Hall(); nodes = []; fixed = {}
    for d in dev:
        if d["maxw"] is None:
            continue
        if d["role"] in ("Compute Server", "Gpu Server"):
            gpu = d["role"] == "Gpu Server"
            nodes.append(dict(name=d["name"], rack=int(d["rack"][1:]), u=float(d["position"]), model=d["model"], gpu=gpu,
                              cap=float(d["gpus"] if gpu else d["cores"]), idle=d["idle"] * IDLE_SCALE, maxw=float(d["maxw"])))
        else:
            r = int(d["rack"][1:]); fixed[r] = fixed.get(r, 0.0) + float(d["maxw"])
    h.nodes = nodes; h.N = len(nodes); h.fixed = fixed
    arr = lambda k: np.array([n[k] for n in nodes], float)
    h.cap = arr("cap"); h.racks = np.array([n["rack"] for n in nodes]); h.gpu = np.array([n["gpu"] for n in nodes])
    pmax = 0.94 * arr("maxw")
    h.spec = dict(idle=arr("idle"), pmax=pmax, th=33.0 / pmax, fan=np.where(h.gpu, 0.12, 0.05) * arr("maxw"))
    h.tin0 = R.T_SUP + 4.0 * (arr("u") / 42.0) ** 2        # all four racks touch an InRow cooler: no extra offset
    return h


def tin_field(h, sup, P):
    rack_w = {r: P[h.racks == r].sum() + h.fixed[r] for r in h.fixed}
    return h.tin0 + (sup - R.T_SUP) + HEAT_K * np.array([rack_w[r] for r in h.racks])


def ctrl_duty(h, u, tin):
    sp = h.spec; p_cpu = sp["idle"] + (sp["pmax"] - sp["idle"]) * u
    return np.clip((tin + 1.6 * sp["th"] * p_cpu - C.BASE_TARGET_C) / (0.9 * sp["th"] * p_cpu), 0.2, 1.0)


def evaluate(h, u, on):
    u = np.where(on, u, 0.0)
    tin = h.tin0 + (C.BASE_SUP - R.T_SUP)
    for _ in range(3):
        duty = ctrl_duty(h, u, tin)
        P, _ = C.phys(h.spec, u, tin, duty); P = np.where(on, P, STANDBY_W)
        tin = tin_field(h, C.BASE_SUP, P)
    duty = ctrl_duty(h, u, tin)
    P, tc = C.phys(h.spec, u, tin, duty); P = np.where(on, P, STANDBY_W)
    fx = float(sum(h.fixed.values()))
    return dict(server_w=float(P.sum()), fixed_w=fx, plant_w=C.plant_w(float(P.sum()) + fx, C.BASE_SUP),
                max_cpu_c=float(tc[on].max()), nodes_on=int(on.sum()))


tot = lambda r: r["server_w"] + r["fixed_w"] + r["plant_w"]


def util(h, on, demand, cls):
    u = np.zeros(h.N); cap = h.cap[on & cls].sum()
    if cap > 0:
        u[on & cls] = min(1.0, demand / cap)
    return u


def score(h, models, on_guess, kind):
    one = np.ones(h.N)
    if kind == "basic":
        return models["basic"].predict(np.column_stack([one, h.spec["idle"], h.spec["pmax"], h.cap, h.spec["fan"]])) / h.cap
    p_guess = np.where(on_guess, h.spec["pmax"], STANDBY_W)
    for _ in range(2):
        tin = tin_field(h, C.BASE_SUP, p_guess); duty = ctrl_duty(h, one, tin)
        c = C.cols(h, one, tin, duty)
        p_guess = np.where(on_guess, models["ext"].predict(np.column_stack([c[f] for f in C.EXT])), STANDBY_W)
    c = C.cols(h, one, tin, duty)
    return models["ext"].predict(np.column_stack([c[f] for f in C.EXT])) * (1 + C.plant_w(1.0, C.BASE_SUP)) / h.cap


def select(h, models, dg, dc, margin, kind, rng):
    on = np.ones(h.N, bool)
    for _ in range(2 if kind == "ext" else 1):
        sc = rng.random(h.N) if kind == "random" else score(h, models, on, kind)
        new = np.zeros(h.N, bool)
        for cls, need in ((h.gpu, dg * (1 + margin)), (~h.gpu, dc * (1 + margin))):
            idx = np.where(cls)[0]; got = 0.0
            for i in idx[np.argsort(sc[idx], kind="stable")]:
                if got >= min(need, h.cap[cls].sum()):
                    break
                new[i] = True; got += h.cap[i]
        on = new
    return on


def main():
    rng = np.random.default_rng(C.SEED)
    h = build()
    rows = C.make_data(h, rng)
    mb, eb = C.fit(rows, C.BASIC, "p"); me, ee = C.fit(rows, C.EXT, "p")
    models = dict(basic=mb, ext=me)
    print(f"{h.N} servers ({int(h.gpu.sum())} GPU servers, {h.cap[h.gpu].sum():.0f} GPUs; {int((~h.gpu).sum())} CPU servers, {h.cap[~h.gpu].sum():.0f} cores), "
          f"fixed IT {sum(h.fixed.values())/1000:.1f} kW, plant {C.PLANT}, power RMSE basic {eb:.0f} W ext {ee:.0f} W", flush=True)
    out = dict(plant=C.PLANT, heat_k=HEAT_K, idle_scale=IDLE_SCALE, rhos=RHOS, margins=MARGINS, nodes=[{k: v for k, v in n.items()} for n in h.nodes], tests=[])
    allon = np.ones(h.N, bool)
    for rho in RHOS:
        dg, dc = rho * h.cap[h.gpu].sum(), rho * h.cap[~h.gpu].sum()
        u0 = util(h, allon, dg, h.gpu) + util(h, allon, dc, ~h.gpu)
        base = evaluate(h, u0, allon)
        t = dict(rho=rho, base=dict(**base, total_w=tot(base)), margins={})
        line = f"rho {rho:4.0%} base {tot(base)/1000:6.2f} kW |"
        for m in MARGINS:
            e = {}
            for kind in ("random", "basic", "ext"):
                on = select(h, models, dg, dc, m, kind, rng)
                u = util(h, on, dg, h.gpu) + util(h, on, dc, ~h.gpu); r = evaluate(h, u, on)
                e[kind] = dict(**r, total_w=tot(r), saving=1 - tot(r) / tot(base), on=[int(x) for x in on])
            t["margins"][str(m)] = e
            line += f" m{int(m*100):2d}%: rnd {100*e['random']['saving']:4.1f} bas {100*e['basic']['saving']:4.1f} ext {100*e['ext']['saving']:4.1f} ({e['ext']['nodes_on']:2d} on) |"
        print(line, flush=True)
        out["tests"].append(t)
    (HERE / os.environ.get("OUT", "node_off_bitnet.json")).write_text(json.dumps(out, separators=(",", ":")))


if __name__ == "__main__":
    main()
