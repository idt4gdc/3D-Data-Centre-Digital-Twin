"""Bitnet room / ECO-Qube pilot hall: does an AI placement rule beat ECO-EAWA when judged by a physics model?

Input:  layout.csv (DSTech IT layout, 4 racks, APC in-row cooler between racks 2 and 3).
Output: results.json for index.html.

Everything except the layout is an ASSUMPTION and is flagged as such in results.json:
  - server types: cores, idle/max power, thermal resistance, fan power (typical Dell datasheet figures, not measured here)
  - inlet temperature field (supply, distance to the in-row cooler, height in the rack, rack heat)
  - leakage and fan-duty laws (structure of D4.4 ECO-SERVERPOWER; constants are assumed)
The "IPMI" training data is generated from the same physics with sensor noise. Nothing here is measured on the hall.
Run:  python3 -I bitnet_room_sim.py   (needs numpy, scikit-learn, xgboost, torch)
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"   # xgboost, scikit-learn and torch share libomp on macOS and deadlock with several threads
import csv, json, math, sys, time
from pathlib import Path
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from xgboost import XGBRegressor
import torch
from torch import nn

HERE = Path(__file__).resolve().parent
SEED = 20261109
TARGET_CPU_C, T_SUP, U_PER_RACK = 55.0, 22.0, 42
SPECS = {  # cores, idle W, max W (CPU-bound job), CPU thermal resistance K/W at full fan, fan W at 100 % duty
    "m610": dict(cores=12, idle=95, max=270, th=0.10, fan=12),
    "fc630": dict(cores=24, idle=110, max=400, th=0.08, fan=20),
    "r2u": dict(cores=24, idle=140, max=480, th=0.07, fan=30),
    "r1u": dict(cores=16, idle=110, max=350, th=0.09, fan=25),
    "gpu4u": dict(cores=16, idle=350, max=600, th=0.06, fan=80),
}
FIXED_W = {"Dell Storage Shelf": 150, "Switch": 120, "Backbone Switch": 250, "APC Netbotz": 15, "Poseidon": 10}
TEST_FRACTIONS = [20, 56, 100, 200, 504, 680]            # cores of 1344 in D4.5 Table 5 -> same share of this hall
RACK_COOLER_DIST = {1: 1, 2: 0, 3: 0, 4: 1}              # racks 2 and 3 touch the in-row cooler


def load_nodes(identical=False):
    nodes, fixed = [], {r: 0.0 for r in RACK_COOLER_DIST}
    for row in list(csv.reader(open(HERE / "layout.csv")))[1:]:
        rack, first, height, kind, model = int(row[0]), int(row[1]), int(row[2]), row[3], row[4]
        u_mid = first - 1 + height / 2
        if kind != "server":
            fixed[rack] += FIXED_W.get(model, 0.0)
            continue
        if "Blade" in model: typ, n = "m610", 16
        elif "FX2S" in model: typ, n = "fc630", 4
        elif "GPU" in model: typ, n = "gpu4u", 1
        elif "1U" in model: typ, n = "r1u", 1
        else: typ, n = "r2u", 1
        for k in range(n):
            nodes.append(dict(id=len(nodes), rack=rack, u=u_mid, model=model, type="m610" if identical else typ, slot=k))
    for nd in nodes:
        s = SPECS[nd["type"]]
        nd.update(cores=s["cores"], idle=s["idle"], pmax=s["max"], th=s["th"], fan=s["fan"],
                  tin0=T_SUP + 1.8 * RACK_COOLER_DIST[nd["rack"]] + 4.0 * (nd["u"] / U_PER_RACK) ** 2)
    return nodes, fixed


def node_power(spec, u, tin):
    """ECO-SERVERPOWER structure: CPU (idle + dynamic) + fan (cubic in duty) + temperature-dependent leakage."""
    p_cpu = spec["idle"] + (spec["pmax"] - spec["idle"]) * u
    duty = np.clip((tin + 1.6 * spec["th"] * p_cpu - TARGET_CPU_C) / (0.9 * spec["th"] * p_cpu), 0.2, 1.0)
    t_cpu = tin + spec["th"] * (1.6 - 0.9 * duty) * p_cpu
    p_fan = spec["fan"] * duty ** 3
    p_leak = 0.12 * spec["idle"] * np.exp((t_cpu - 50.0) / 25.0)
    return p_cpu + p_fan + p_leak, t_cpu, duty


def arrays(nodes, key):
    return np.array([n[key] for n in nodes], dtype=float)


class Hall:
    def __init__(self, identical=False):
        self.nodes, self.fixed = load_nodes(identical)
        self.N = len(self.nodes)
        self.cap = arrays(self.nodes, "cores")
        self.total_cores = int(self.cap.sum())
        self.racks = np.array([n["rack"] for n in self.nodes])
        self.tin0 = arrays(self.nodes, "tin0")
        self.spec = {k: arrays(self.nodes, k) for k in ("idle", "pmax", "th", "fan")}

    def power(self, cores, heat_scale=1.0):
        """True node power (W) for a core allocation, with rack heat feeding back on the inlet temperature (3 sweeps)."""
        u = np.minimum(cores / self.cap, 1.0)
        tin = self.tin0.copy()
        for _ in range(3):
            P, tcpu, duty = node_power(self.spec, u, tin)
            rack_w = {r: P[self.racks == r].sum() + self.fixed[r] for r in RACK_COOLER_DIST}
            tin = self.tin0 + 0.0004 * heat_scale * np.array([rack_w[r] for r in self.racks])
        return P, tin, tcpu, duty


# ---------- synthetic IPMI campaign and models ----------
BASIC = ["u", "idle", "pmax", "cores", "fan"]
EXT = BASIC + ["tin", "tcpu_idle", "duty_idle"]


def make_dataset(hall, rng, per_node=120):
    """Random utilisation states under random hall heat levels; sensors at the node's idle state, as IPMI would give them."""
    rows = []
    for nd in hall.nodes:
        s = SPECS[nd["type"]]
        for _ in range(per_node):
            h = rng.uniform(0.5, 1.3)
            tin = nd["tin0"] + 0.7 * (h - 1) * 3.0
            u = 0.0 if rng.random() < 0.2 else rng.uniform(0, 1)
            spec = {"idle": s["idle"], "pmax": s["max"], "th": s["th"], "fan": s["fan"]}
            P, _, _ = node_power(spec, u, tin)
            _, tc0, d0 = node_power(spec, 0.0, tin)
            rows.append(dict(node=nd["id"], u=u, idle=s["idle"], pmax=s["max"], cores=s["cores"], fan=s["fan"],
                             tin=tin + rng.normal(0, 0.3), tcpu_idle=tc0 + rng.normal(0, 0.3), duty_idle=d0 + rng.normal(0, 0.02),
                             y=P * (1 + rng.normal(0, 0.01))))
    return rows


class LstmReg:
    """Small LSTM on a 3-step sequence of the feature vector (a stand-in for an IPMI window)."""
    def __init__(self, dim, seed):
        torch.manual_seed(seed); torch.set_num_threads(1)
        self.mu = self.sd = None
        self.net = nn.LSTM(dim, 24, batch_first=True)
        self.head = nn.Linear(24, 1)

    def _seq(self, X, rng=None):
        X = (X - self.mu) / self.sd
        noise = 0 if rng is None else rng.normal(0, 0.02, size=(3,) + X.shape)
        return torch.tensor(np.stack([X + (noise[k] if rng is not None else 0) for k in range(3)], 1), dtype=torch.float32)

    def fit(self, X, y, epochs=40):
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-9
        self.ym, self.ys = y.mean(), y.std()
        rng = np.random.default_rng(1)
        Xt, yt = self._seq(X, rng), torch.tensor((y - self.ym) / self.ys, dtype=torch.float32)
        opt = torch.optim.Adam(list(self.net.parameters()) + list(self.head.parameters()), lr=5e-3)
        for _ in range(epochs):
            perm = torch.randperm(len(yt))
            for i in range(0, len(yt), 256):
                b = perm[i:i + 256]
                out, _ = self.net(Xt[b])
                loss = ((self.head(out[:, -1]).squeeze(-1) - yt[b]) ** 2).mean()
                opt.zero_grad(); loss.backward(); opt.step()
        return self

    def predict(self, X):
        with torch.no_grad():
            out, _ = self.net(self._seq(X))
            return self.head(out[:, -1]).squeeze(-1).numpy() * self.ys + self.ym


def build_models(hall, rng):
    data = make_dataset(hall, rng)
    ids = np.array([d["node"] for d in data])
    test_mask = rng.random(len(ids)) < 0.2
    # whole contexts are held out by sample, not by node: every node stays in training, as in a deployed model
    out, metrics = {}, {}
    makers = {
        "XGBoost": lambda f: XGBRegressor(n_estimators=300, max_depth=4, learning_rate=0.08, random_state=SEED, verbosity=0, n_jobs=1),
        "Random Forest": lambda f: RandomForestRegressor(n_estimators=200, min_samples_leaf=2, random_state=SEED, n_jobs=1),
        "LSTM": lambda f: LstmReg(len(f), SEED),
    }
    for feats_name, feats in (("basic", BASIC), ("extended", EXT)):
        X = np.array([[d[f] for f in feats] for d in data]); y = np.array([d["y"] for d in data])
        for mname, mk in makers.items():
            key = f"{mname}|{feats_name}"
            print("training", key, flush=True)
            m = mk(feats)
            t0 = time.time(); m.fit(X[~test_mask], y[~test_mask]); t_train = time.time() - t0
            t0 = time.time(); pred = m.predict(X[test_mask]); t_inf = time.time() - t0
            yt = y[test_mask]
            out[key] = (m, feats)
            metrics[key] = dict(model=mname, features=feats_name, n_train=int((~test_mask).sum()), n_test=int(test_mask.sum()),
                                mse_w2=float(mean_squared_error(yt, pred)), rmse_w=float(math.sqrt(mean_squared_error(yt, pred))),
                                mae_w=float(mean_absolute_error(yt, pred)), r2=float(r2_score(yt, pred)),
                                train_s=t_train, infer_s=t_inf)
    imp = out["XGBoost|extended"][0].get_booster().get_score(importance_type="gain")
    names = {f"f{i}": f for i, f in enumerate(EXT)}
    importance = {names[k]: float(v) for k, v in imp.items()}
    return out, metrics, importance


def feature_matrix(hall, feats, u):
    s = hall.spec
    tc0, d0 = [], []
    for i in range(hall.N):
        spec = {k: s[k][i] for k in s}
        _, tc, d = node_power(spec, 0.0, hall.tin0[i]); tc0.append(tc); d0.append(d)
    cols = dict(u=np.asarray(u, float), idle=s["idle"], pmax=s["pmax"], cores=hall.cap, fan=s["fan"],
                tin=hall.tin0, tcpu_idle=np.array(tc0), duty_idle=np.array(d0))
    return np.column_stack([cols[f] for f in feats])


# ---------- placement policies ----------
def fill(order, cap, total):
    cores = np.zeros(len(cap))
    left = total
    for i in order:
        take = min(cap[i], left); cores[i] = take; left -= take
        if left <= 0: break
    return cores


def policy_random(hall, total, rng):
    cores = np.zeros(hall.N)
    for _ in range(total):
        free = np.flatnonzero(cores < hall.cap)
        cores[rng.choice(free)] += 1
    return cores


def policy_eawa(hall, total, rng, iters=250):
    """D4.4 §2.3: consolidate (fill servers fully), then shuffle which server gets which load; keep the best of 250 tries."""
    best, best_w = None, math.inf
    for _ in range(iters):
        c = fill(rng.permutation(hall.N), hall.cap, total)
        w = hall.power(c)[0].sum()
        if w < best_w: best, best_w = c, w
    return best


def policy_model(hall, total, model, feats):
    """Rank servers by the model's predicted extra power per core at full load; fill in that order (ties: layout order)."""
    full = model.predict(feature_matrix(hall, feats, np.ones(hall.N)))
    idle = model.predict(feature_matrix(hall, feats, np.zeros(hall.N)))
    cost = (full - idle) / hall.cap
    order = np.lexsort((np.arange(hall.N), np.round(cost, 9)))
    return fill(order, hall.cap, total)


def predicted_total(hall, cores, model, feats):
    return float(model.predict(feature_matrix(hall, feats, np.minimum(cores / hall.cap, 1.0))).sum())


def run_scenario(identical, seed):
    rng = np.random.default_rng(seed)
    hall = Hall(identical)
    models, metrics, importance = build_models(hall, rng)
    fixed_w = sum(hall.fixed.values())
    tests = []
    for t_i, ref in enumerate(TEST_FRACTIONS):
        total = round(ref / 1344 * hall.total_cores)
        res = {}
        rr = [policy_random(hall, total, np.random.default_rng(seed + 100 * t_i + k)) for k in range(20)]
        rw = np.array([hall.power(c)[0].sum() for c in rr])
        res["Random"] = dict(W=float(rw.mean()), W_std=float(rw.std()), dist=rr[0].astype(int).tolist(), true_W=float(rw.mean()))
        ce = policy_eawa(hall, total, np.random.default_rng(seed + 7 + t_i))
        res["ECO-EAWA"] = dict(W=float(hall.power(ce)[0].sum()), dist=ce.astype(int).tolist())
        for key, (m, feats) in models.items():
            c = policy_model(hall, total, m, feats)
            P, tin, _, _ = hall.power(c)
            name = f"{key.split('|')[0]} ({key.split('|')[1]})"
            res[name] = dict(W=float(P.sum()), dist=c.astype(int).tolist(), pred_W=predicted_total(hall, c, m, feats), max_inlet=float(tin.max()))
        tests.append(dict(cores=total, ref_cores=ref, share=total / hall.total_cores, policies=res))
    # position effect: spread of the extra power per core among nodes of one type, at full load
    P1 = hall.power(hall.cap)[0]; P0 = hall.power(np.zeros(hall.N))[0]
    spread = {}
    for typ in sorted({n["type"] for n in hall.nodes}):
        idx = [n["id"] for n in hall.nodes if n["type"] == typ]
        pc = (P1[idx] - P0[idx]) / hall.cap[idx]
        spread[typ] = dict(n=len(idx), min=float(pc.min()), max=float(pc.max()), spread_pct=float(100 * (pc.max() / pc.min() - 1)))
    nodes = [dict(id=n["id"], rack=n["rack"], u=n["u"], type=n["type"], model=n["model"], cores=n["cores"], tin0=round(n["tin0"], 2),
                  idle_w=round(float(P0[n["id"]]), 1), full_w=round(float(P1[n["id"]]), 1)) for n in hall.nodes]
    return dict(identical=identical, nodes=nodes, fixed_w=fixed_w, total_cores=hall.total_cores, tests=tests,
                metrics=metrics, importance=importance, position_spread=spread)


def main():
    out = dict(
        source="ECO-Qube pilot IT layout (DSTech ITLayoutBitnet, 24 Jun 2021): layout.csv; xlsx notes the in-row cooler between racks 2 and 3",
        assumptions=dict(specs=SPECS, fixed_w=FIXED_W, supply_c=T_SUP, target_cpu_c=TARGET_CPU_C,
                         inlet="supply + 1.8 C if not next to the in-row cooler + 4 C * (U/42)^2 + 0.0004 C/W of rack heat",
                         note="Server figures are typical datasheet values, not measured. Training data is generated from the same physics model, so model R2 is not comparable with D4.5 Table 6."),
        real=run_scenario(False, SEED), control_identical=run_scenario(True, SEED + 1))
    (HERE / "results.json").write_text(json.dumps(out, separators=(",", ":")))
    for name in ("real", "control_identical"):
        sc = out[name]; print("\n##", name, "nodes", len(sc["nodes"]), "cores", sc["total_cores"], "fixed W", sc["fixed_w"])
        print(" position spread (extra W/core, same type):", {k: round(v["spread_pct"], 1) for k, v in sc["position_spread"].items()})
        for t in sc["tests"]:
            base = t["policies"]["ECO-EAWA"]["W"]
            print(f" {t['cores']:5d} cores ", " | ".join(f"{k.replace(' (extended)', '+').replace(' (basic)', '')[:11]} {100 * (v['W'] / base - 1):+.2f}%" for k, v in t["policies"].items()))


if __name__ == "__main__":
    main()
