"""ECO-EAWA style placement with the ECO-SERVERPOWER formula (D2.5 Eq.7, Table 3) and XGBoost as the power predictor.
Paper numbers: c0=51.6; u<=0.5: c1=263.8868 c2=-38.5184 c3=3.8138 c4=-0.0269; u>0.5: c1=221.19235 c2=-138.9345 c3=4.2665 c4=-0.0281; Pfan=50.4*FDC^3.
T_cpu(u,FDC): ASSUMED interpolation between paper idle table (u=0) and Table 5 (u=0.64), Tin of those tests assumed 22 C.
Server = OCP-like, capacity CAP cores (ASSUMED 40, u=cores/40). 61 CPU servers from the Bitnet room NetBox inventory (positions -> inlet)."""
import json, os, numpy as np
from pathlib import Path
from xgboost import XGBRegressor
HERE = Path(__file__).resolve().parent
CAP = int(os.environ.get("CAP", 40)); FDC = float(os.environ.get("FDC", 0.5)); TIN_REF = 22.0; COP = 3.0
FD = np.array([.1,.2,.3,.4,.5,.6,.7,.8,.9,1.0])
T64 = np.array([66.70,61.95,52.41,48.31,45.68,43.80,42.88,41.49,40.92,40.27])
T0 = np.array([34.53,32.22,30.46,29.44,28.71,28.25,27.78,27.31,27.25,27.39])
def tcpu(u, fdc, tin):
    a = np.interp(fdc, FD, T0); b = np.interp(fdc, FD, T64)
    return a + (b - a) * np.minimum(u, 1.0) / 0.64 + (tin - TIN_REF)
def pserver_raw(u, fdc, tin):
    T = tcpu(u, fdc, tin); lo = u <= 0.5
    c1 = np.where(lo, 263.8868, 221.19235); c2 = np.where(lo, -38.5184, -138.9345)
    c3 = np.where(lo, 3.8138, 4.2665); c4 = np.where(lo, -0.0269, -0.0281)
    return 51.6 + c1*u + c2 + c3*T + c4*T*T + 50.4*fdc**3
def pserver(u, fdc, tin):
    # paper formula has a ~100 W drop at u=0.5 (hyper-threading); we forbid power falling with load
    u = np.asarray(u, float); return np.where(u > 0.5, np.maximum(pserver_raw(u, fdc, tin), pserver_raw(0.5, fdc, tin)), pserver_raw(u, fdc, tin))
dev = json.loads((HERE.parent/"data"/"devices_bitnet.json").read_text())
cpu = [d for d in dev if d["role"] == "Compute Server" and d["maxw"]]
gpu_idle = sum(d["idle"] for d in dev if d["role"] == "Gpu Server" and d["maxw"])
fixed = sum(float(d["maxw"]) for d in dev if d["maxw"] and d["role"] not in ("Compute Server", "Gpu Server"))
N = len(cpu); tin = np.array([22.0 + 4.0*(float(d["position"])/42.0)**2 for d in cpu])
rng = np.random.default_rng(1)
U = np.where(rng.random(40000) < .1, 0, rng.uniform(0, 1, 40000)); F = rng.uniform(.1, 1, 40000); TI = rng.uniform(18, 34, 40000)
Y = pserver(U, F, TI)*(1+rng.normal(0, .01, 40000))
def fit(X):
    m = XGBRegressor(n_estimators=300, max_depth=5, learning_rate=.08, random_state=1, verbosity=0, n_jobs=1); m.fit(X[:32000], Y[:32000])
    return m, float(np.sqrt(((m.predict(X[32000:]) - Y[32000:])**2).mean()))
mb, eb = fit(np.column_stack([U, F])); me, ee = fit(np.column_stack([U, F, TI]))
ks = np.arange(CAP+1)/CAP
Pb = np.tile(mb.predict(np.column_stack([ks, np.full_like(ks, FDC)])), (N, 1))
Pe = np.array([me.predict(np.column_stack([ks, np.full_like(ks, FDC), np.full_like(ks, t)])) for t in tin])
Pf = np.array([pserver(ks, FDC, t) for t in tin])
def dp(P, C):
    best = np.full(C+1, np.inf); best[0] = 0; choice = []
    for i in range(N):
        new = np.full(C+1, np.inf); ch = np.zeros(C+1, int)
        for k in range(min(CAP, C)+1):
            cand = np.full(C+1, np.inf); cand[k:] = best[:C+1-k] + P[i, k]
            m = cand < new; new[m] = cand[m]; ch[m] = k
        best = new; choice.append(ch)
    k_ = np.zeros(N, int); c = C
    for i in range(N-1, -1, -1):
        k_[i] = choice[i][c]; c -= k_[i]
    return k_
def spread(C):
    k = np.full(N, C//N); k[:C % N] += 1; return k
def fill(C):
    k = np.zeros(N, int); r = C
    for i in range(N):
        k[i] = min(CAP, r); r -= k[i]
    return k
def total(k):
    s = pserver(k/CAP, FDC, tin).sum(); it = s + gpu_idle + fixed
    return it*(1+1/COP), s
print(f"N={N} CPU servers, CAP={CAP}, FDC={FDC}, XGB RMSE basic {eb:.1f} W ext {ee:.1f} W; idle server {pserver(0.0,FDC,22.0):.0f} W, GPU idle {gpu_idle/1000:.1f} kW, fixed {fixed/1000:.1f} kW")
print("rho   base_kW | saving % of total: fill(EAWA-like)  XGBbasic-DP  XGBext-DP  formula-DP  | server-only %: XGBext")
res = []
for rho in (.05, .1, .2, .3, .5, .7, .9):
    C = int(round(rho*N*CAP)); tb, sb = total(spread(C)); row = []
    for k in (fill(C), dp(Pb, C), dp(Pe, C), dp(Pf, C)):
        row.append(100*(1 - total(k)[0]/tb))
    kx = dp(Pe, C); res.append(dict(rho=rho, base_kw=tb/1000, fill=row[0], xb=row[1], xe=row[2], oracle=row[3], srv_xe=100*(1-total(kx)[1]/sb), loads=[int(x) for x in kx]))
    print(f"{rho:4.0%}  {tb/1000:6.2f} |  {row[0]:6.1f}  {row[1]:6.1f}  {row[2]:6.1f}  {row[3]:6.1f}  | {res[-1]['srv_xe']:5.1f}")
