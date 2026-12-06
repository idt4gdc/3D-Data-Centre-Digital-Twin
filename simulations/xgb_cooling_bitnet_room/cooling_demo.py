"""Cooling optimisation demo for the Bitnet room pilot hall, driven by the JOB DISTRIBUTION (placement).

Idea (D4.5): "extended XGBoost" = ordinary XGBoost trained on extra telemetry features (fan use, inlet/core/outlet temperatures).
Here the extended model is used as a what-if model for cooling: given a job distribution, choose
  - the fan duty of every server, and
  - the hall supply-air temperature
that minimise (server power + cooling-plant power) while every CPU stays below a temperature limit.

Compared, for each placement policy and each test load (D4.5 Table 5 core shares):
  baseline        fan controller holding the CPU at 55 C, supply 22 C (the physics model's default)
  XGBoost basic   same features as the placement study (no inlet temperature, no fan duty): cannot see the cooling action -> keeps baseline
  XGBoost ext     power and core-temperature models with inlet temperature and fan duty as inputs, grid search over duty and supply
  physics optimum same search on the true physics (upper bound)

EVERYTHING except layout.csv is ASSUMED (see ASSUME in the output): server specs, inlet field, plant COP curve, CPU limit.
Nothing is measured. Run: python3 -I cooling_demo.py && python3 -I build_cooling.py
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
import json, math, sys
from pathlib import Path
import numpy as np
from xgboost import XGBRegressor
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bitnet_room_sim as R

HERE = R.HERE
SEED = 20261111
T_LIMIT, MARGIN = 70.0, 3.0                 # assumed CPU limit, safety margin used by the model-based optimiser
SUP_MAX = float(os.environ.get('SUP_MAX', 27))   # 27 = ASHRAE recommended upper limit; above it = allowable range (user-chosen cap, assumed)
SCALE = int(os.environ.get('SCALE', 1))            # copies of the 4-rack layout
GPU_HALL = os.environ.get('GPU_HALL', '1') == '1'   # hypothetical variant: every 2U/1U server replaced by a 4U GPU node
BASE_SUP = float(os.environ.get('BASE_SUP', 18))   # conservative legacy supply-air setpoint (assumed)
BASE_TARGET_C = float(os.environ.get('BASE_TARGET', 50))  # conservative fan controller: hold CPU at this temperature (assumed)
SUP_GRID = np.arange(min(BASE_SUP, 20.0), SUP_MAX + 0.01, 0.5)
DUTY_GRID = np.arange(0.2, 1.001, 0.05)
HEAT_K = 0.0004                             # same rack-heat feedback as bitnet_room_sim.Hall.power


PLANT = os.environ.get("PLANT", "mech")            # "mech" = chiller only; "econ" = chiller + free cooling (economizer)
TOUT_MEAN, TOUT_SD = float(os.environ.get("TOUT_MEAN", 10)), float(os.environ.get("TOUT_SD", 5))  # assumed outdoor-temperature distribution (C)
APPROACH, COP_FREE = 5.0, 15.0                     # free cooling works when outdoor <= supply - approach; fans/pumps only


def free_fraction(t_sup):
    """Share of the year with free cooling under the assumed normal outdoor-temperature distribution."""
    z = (float(t_sup) - APPROACH - TOUT_MEAN) / (TOUT_SD * math.sqrt(2))
    return 0.5 * (1 + math.erf(z))


def plant_w(heat, t_sup):
    """Cooling-plant power for a heat load; annual-average view when the economizer is on."""
    mech = heat / float(cop(t_sup))
    if PLANT != "econ":
        return mech
    f = free_fraction(t_sup)
    return f * heat / COP_FREE + (1 - f) * mech


def cop(t_sup):
    """Assumed plant efficiency: heat removed per watt of cooling power; improves with warmer supply air."""
    return 3.0 + 0.15 * (np.asarray(t_sup) - 18.0)


def phys(spec, u, tin, duty):
    p_cpu = spec["idle"] + (spec["pmax"] - spec["idle"]) * u
    t_cpu = tin + spec["th"] * (1.6 - 0.9 * duty) * p_cpu
    p = p_cpu + spec["fan"] * duty ** 3 + 0.12 * spec["idle"] * np.exp((t_cpu - 50.0) / 25.0)
    return p, t_cpu


def tout_of(p_cpu_heat, tin, duty):
    """Outlet air temperature: heat carried by an airflow that scales with fan duty (assumed constant)."""
    return tin + p_cpu_heat / (28.0 * (0.25 + 0.75 * duty))


def tin_field(hall, t_sup, P):
    rack_w = {r: P[hall.racks == r].sum() + hall.fixed[r] for r in R.RACK_COOLER_DIST}
    return hall.tin0 + (t_sup - R.T_SUP) + HEAT_K * np.array([rack_w[r] for r in hall.racks])


def evaluate(hall, u, duty, t_sup):
    """True physics, 3 heat-feedback sweeps. Returns server W, plant W, max CPU temp."""
    tin = hall.tin0 + (t_sup - R.T_SUP)
    for _ in range(3):
        P, t_cpu = phys(hall.spec, u, tin, duty)
        tin = tin_field(hall, t_sup, P)
    P, t_cpu = phys(hall.spec, u, tin, duty)
    heat = float(P.sum() + sum(hall.fixed.values()))
    return dict(server_w=float(P.sum()), plant_w=plant_w(heat, t_sup), fixed_w=float(sum(hall.fixed.values())),
                max_cpu_c=float(t_cpu.max()), t_sup=float(t_sup))


def baseline_duty(hall, u):
    """Conservative legacy controller: supply at BASE_SUP, fan holds the CPU at BASE_TARGET_C (floor 20 % duty)."""
    sp = hall.spec
    p_cpu = sp["idle"] + (sp["pmax"] - sp["idle"]) * u
    tin = hall.tin0 + (BASE_SUP - R.T_SUP)
    for _ in range(3):
        duty = np.clip((tin + 1.6 * sp["th"] * p_cpu - BASE_TARGET_C) / (0.9 * sp["th"] * p_cpu), 0.2, 1.0)
        P, _ = phys(sp, u, tin, duty)
        tin = tin_field(hall, BASE_SUP, P)
    return np.clip((tin + 1.6 * sp["th"] * p_cpu - BASE_TARGET_C) / (0.9 * sp["th"] * p_cpu), 0.2, 1.0)


def physics_optimum(hall, u):
    best = None
    for ts in SUP_GRID:
        tin = hall.tin0 + (ts - R.T_SUP)
        duty = np.ones(hall.N)
        for _ in range(3):
            cand_p = np.empty((hall.N, len(DUTY_GRID))); cand_t = np.empty_like(cand_p)
            for j, d in enumerate(DUTY_GRID):
                cand_p[:, j], cand_t[:, j] = phys(hall.spec, u, tin, d)
            cost = np.where(cand_t <= T_LIMIT - MARGIN, cand_p, np.inf)
            j = np.where(np.isfinite(cost).any(axis=1), cost.argmin(axis=1), len(DUTY_GRID) - 1)
            duty = DUTY_GRID[j]
            P, _ = phys(hall.spec, u, tin, duty)
            tin = tin_field(hall, ts, P)
        r = evaluate(hall, u, duty, ts)
        if r["max_cpu_c"] <= T_LIMIT and (best is None or r["server_w"] + r["plant_w"] + r["fixed_w"] < best[0]):
            best = (r["server_w"] + r["plant_w"] + r["fixed_w"], duty.copy(), ts)
    return best[1], best[2]


# ---------- models ----------
BASIC = ["u", "idle", "pmax", "cores", "fan"]
EXT = BASIC + ["tin", "duty"]


def make_data(hall, rng, per_node=300):
    rows = []
    for i in range(hall.N):
        spec = {k: hall.spec[k][i] for k in hall.spec}
        for _ in range(per_node):
            u = 0.0 if rng.random() < 0.2 else rng.uniform(0, 1)
            duty = rng.uniform(0.2, 1.0)
            tin = hall.tin0[i] + rng.uniform(-6.0, 12.0)
            p, tc = phys(spec, u, tin, duty)
            rows.append(dict(u=u, idle=spec["idle"], pmax=spec["pmax"], cores=hall.cap[i], fan=spec["fan"],
                             tin=tin + rng.normal(0, 0.3), duty=duty + rng.normal(0, 0.02),
                             p=p * (1 + rng.normal(0, 0.01)), tc=tc + rng.normal(0, 0.3)))
    return rows


def fit(rows, feats, target):
    X = np.array([[r[f] for f in feats] for r in rows]); y = np.array([r[target] for r in rows])
    m = XGBRegressor(n_estimators=300, max_depth=5, learning_rate=0.08, random_state=SEED, verbosity=0, n_jobs=1)
    cut = int(0.8 * len(y))
    m.fit(X[:cut], y[:cut])
    err = m.predict(X[cut:]) - y[cut:]
    return m, float(np.sqrt((err ** 2).mean()))


def cols(hall, u, tin, duty):
    return dict(u=u, idle=hall.spec["idle"], pmax=hall.spec["pmax"], cores=hall.cap, fan=hall.spec["fan"], tin=tin, duty=duty)


def model_optimum(hall, u, mp, mt):
    """Same search as physics_optimum but power and core temperature come from the extended-feature models."""
    best = None
    for ts in SUP_GRID:
        tin = hall.tin0 + (ts - R.T_SUP)
        duty = np.ones(hall.N)
        for _ in range(3):
            pp = np.empty((hall.N, len(DUTY_GRID))); tt = np.empty_like(pp)
            for j, d in enumerate(DUTY_GRID):
                c = cols(hall, u, tin, np.full(hall.N, d))
                X = np.column_stack([c[f] for f in EXT])
                pp[:, j], tt[:, j] = mp.predict(X), mt.predict(X)
            cost = np.where(tt <= T_LIMIT - MARGIN, pp, np.inf)
            ok = np.isfinite(cost).any(axis=1)
            j = np.where(ok, cost.argmin(axis=1), len(DUTY_GRID) - 1)
            duty = DUTY_GRID[j]
            P_pred = pp[np.arange(hall.N), j]
            tin = tin_field(hall, ts, P_pred)
        heat = P_pred.sum() + sum(hall.fixed.values())
        pred_total = P_pred.sum() + plant_w(heat, ts) + sum(hall.fixed.values())
        if best is None or pred_total < best[0]:
            best = (pred_total, duty.copy(), ts, float(P_pred.sum()))
    return best[1], best[2], best[3]


def joint_order(hall, mp, mt, use_physics=False):
    """Rank servers by the extra power one more core costs once each server's fan duty is chosen for the cooling limit
    (at a typical 27 C supply). Same ranking idea as bitnet_room_sim.policy_model, but with the cooling action inside."""
    tin = hall.tin0 + (27.0 - R.T_SUP)
    best = []
    for u in (0.0, 1.0):
        uu = np.full(hall.N, u)
        pp = np.empty((hall.N, len(DUTY_GRID))); tt = np.empty_like(pp)
        for j, d in enumerate(DUTY_GRID):
            if use_physics:
                pp[:, j], tt[:, j] = phys(hall.spec, uu, tin, d)
            else:
                c = cols(hall, uu, tin, np.full(hall.N, d)); X = np.column_stack([c[f] for f in EXT])
                pp[:, j], tt[:, j] = mp.predict(X), mt.predict(X)
        cost = np.where(tt <= T_LIMIT - MARGIN, pp, np.inf)
        best.append(np.where(np.isfinite(cost).any(axis=1), cost.min(axis=1), pp[:, -1]))
    per_core = (best[1] - best[0]) / hall.cap
    return np.lexsort((np.arange(hall.N), np.round(per_core, 9)))


def placements(hall, total, rng, mp, mt):
    order_cool = np.argsort(hall.tin0, kind="stable")
    return {
        "Random": R.policy_random(hall, total, rng),
        "ECO-EAWA": R.policy_eawa(hall, total, rng),
        "Coolest-first": R.fill(order_cool, hall.cap, total),
        "XGB-ext joint": R.fill(joint_order(hall, mp, mt), hall.cap, total),
        "Physics joint (bound)": R.fill(joint_order(hall, mp, mt, True), hall.cap, total),
    }


def scaled_hall(k):
    """k copies of the pilot layout (racks renumbered, each copy has its own in-row cooler positions and fixed IT load)."""
    base = R.Hall(False)
    if k == 1:
        return base
    dist, fixed, nodes = {}, {}, []
    for j in range(k):
        for r, d in R.RACK_COOLER_DIST.items():
            dist[r + 4 * j] = d; fixed[r + 4 * j] = base.fixed[r]
    for j in range(k):
        for nd in base.nodes:
            n2 = dict(nd, id=len(nodes), rack=nd["rack"] + 4 * j); nodes.append(n2)
    R.RACK_COOLER_DIST.clear(); R.RACK_COOLER_DIST.update(dist)
    h = R.Hall.__new__(R.Hall)
    h.nodes, h.fixed, h.N = nodes, fixed, len(nodes)
    h.cap = R.arrays(nodes, "cores"); h.total_cores = int(h.cap.sum())
    h.racks = np.array([n["rack"] for n in nodes]); h.tin0 = R.arrays(nodes, "tin0")
    h.spec = {key: R.arrays(nodes, key) for key in ("idle", "pmax", "th", "fan")}
    return h


def gpu_variant(hall):
    sp = R.SPECS["gpu4u"]
    for i, nd in enumerate(hall.nodes):
        if nd["type"] in ("r2u", "r1u"):
            nd.update(type="gpu4u", cores=sp["cores"], idle=sp["idle"], pmax=sp["max"], th=sp["th"], fan=sp["fan"])
            for key, val in (("idle", sp["idle"]), ("pmax", sp["max"]), ("th", sp["th"]), ("fan", sp["fan"])):
                hall.spec[key][i] = val
            hall.cap[i] = sp["cores"]
    hall.total_cores = int(hall.cap.sum())
    return hall


def main():
    rng = np.random.default_rng(SEED)
    hall = scaled_hall(SCALE)
    if GPU_HALL:
        hall = gpu_variant(hall)
    rows = make_data(hall, rng)
    mp_b, e_pb = fit(rows, BASIC, "p")
    mp, e_p = fit(rows, EXT, "p")
    mt, e_t = fit(rows, EXT, "tc")
    print(f"power RMSE basic {e_pb:.1f} W | extended {e_p:.1f} W | core temp RMSE extended {e_t:.2f} C", flush=True)
    out = dict(
        assume=dict(limit_c=T_LIMIT, margin_c=MARGIN, supply_grid=[float(x) for x in SUP_GRID], cop="3.0 + 0.15*(Tsup-18)",
                    baseline=f"conservative legacy: supply {BASE_SUP:.0f} C, fans hold CPU at {BASE_TARGET_C:.0f} C", baseline_label=f"Baseline (supply {BASE_SUP:.0f} °C, fans hold CPU at {BASE_TARGET_C:.0f} °C)", hall_variant=("GPU-heavy hypothetical: all 28 2U/1U servers replaced by 4U GPU nodes (31 GPU nodes, 80 blades, 4 FX2)" if GPU_HALL else "pilot layout as listed"), supply_max=SUP_MAX, plant=PLANT, plant_label=("chiller only (COP 3.0 + 0.15*(Tsup-18))" if PLANT != "econ" else f"chiller + free cooling: outdoor ~ N({TOUT_MEAN:.0f}, {TOUT_SD:.0f}) C (assumed), free when outdoor <= supply - {APPROACH:.0f} C, COP {COP_FREE:.0f}"), outlet="Tin + heat / (28*(0.25+0.75*duty))",
                    features_basic=BASIC, features_ext=EXT,
                    note="Server specs, inlet field, plant COP and CPU limit are assumed. Training data is generated from the same physics, so the extended model is judged on a world it was trained on."),
        metrics=dict(power_rmse_basic=e_pb, power_rmse_ext=e_p, temp_rmse_ext=e_t),
        nodes=[dict(id=n["id"], rack=n["rack"], u=n["u"], model=n["model"], type=n["type"], cores=n["cores"]) for n in hall.nodes],
        total_cores=hall.total_cores, tests=[])
    for frac in R.TEST_FRACTIONS:
        total = int(round(frac / 1344 * hall.total_cores))
        test = dict(share_cores=frac, cores=total, placements={})
        for name, cores in placements(hall, total, rng, mp, mt).items():
            u = np.minimum(cores / hall.cap, 1.0)
            d0 = baseline_duty(hall, u)
            base = evaluate(hall, u, d0, BASE_SUP)
            dm, tsm, p_pred = model_optimum(hall, u, mp, mt)
            ext = evaluate(hall, u, dm, tsm)
            dp, tsp = physics_optimum(hall, u)
            opt = evaluate(hall, u, dp, tsp)
            tot = lambda r: r["server_w"] + r["plant_w"] + r["fixed_w"]
            tout = tout_of(hall.spec["idle"] + (hall.spec["pmax"] - hall.spec["idle"]) * u, hall.tin0, d0)
            test["placements"][name] = dict(
                cores=[int(c) for c in cores],
                baseline=dict(**base, total_w=tot(base), duty=[round(float(x), 3) for x in d0]),
                basic=dict(**base, total_w=tot(base), note="no inlet/duty input -> cannot choose an action"),
                ext=dict(**ext, total_w=tot(ext), duty=[round(float(x), 3) for x in dm], pred_server_w=p_pred),
                optimum=dict(**opt, total_w=tot(opt), duty=[round(float(x), 3) for x in dp]))
            print(f"{frac:4d} {name:13s} base {tot(base):7.0f} W | ext {tot(ext):7.0f} W ({100*(tot(ext)/tot(base)-1):+.1f}%, sup {tsm:.0f}C, max {ext['max_cpu_c']:.1f}C)"
                  f" | optimum {tot(opt):7.0f} W ({100*(tot(opt)/tot(base)-1):+.1f}%, sup {tsp:.0f}C)", flush=True)
        out["tests"].append(test)
    (HERE / os.environ.get("OUT", "cooling.json")).write_text(json.dumps(out, separators=(",", ":")))


if __name__ == "__main__":
    main()
