"""Bitnet odasının canlı sıcaklık modeli: her açık cihazın giriş (inlet) ve çıkış (exhaust) hava sıcaklığı.

Ölçüm değildir (odada okunabilen sensör yok); her an, o anki saat ve NetBox verisiyle HESAPLANIR. Aynı an için hep aynı
sonucu verir (rastgelelik saat ve cihaz adından türetilir), bu yüzden geçmiş her zaman yeniden hesaplanabilir:
Prometheus verisi silinse bile (docker compose down -v) modalın 24 saatlik grafiği kaybolmaz.

  giriş   = soğutucu üfleme (18 °C, kontrol salınımıyla ±0,25 °C)
            + CFD'deki kabin önü artışı (cihazın yüksekliğinde) × (kabinin bugünkü gücü / CFD'deki gücü)
            + küçük yavaş dalgalanma (±0,15 °C)
  çıkış   = giriş + ΔT;  ΔT = 15 K × f / (0,4 + 0,6 · f),  f = P / P_max
            (fanlar hava akışını çekilen güçle artırır: boşta en çok hava akışının %40'ı, tam güçte tamamı; tam güçte 15 K.
             Fan hızı her cihaz tipinde gücü izler; switch / depolama için elle verilmiş meşguliyet oranı kullanılmaz)
  P = power_draw_w, P_max = güç portunun maximum_draw değeri (NetBox; 3B odayla aynı)

Sınır: ASHRAE TC 9.9 önerilen giriş aralığı 18-27 °C (izin verilen A1: 15-32 °C). Kural giriş havası içindir; çıkış havasının
30-40 °C olması normaldir.
Kapalı / arızalı cihazlar için değer üretilmez (Power ile aynı kapsam).
"""
import hashlib
import json
import math
import time
from pathlib import Path

import room_metrics as R

PROFILE = json.loads((Path(__file__).resolve().parent / "data" / "thermal_profile.json").read_text())
SUPPLY = float(PROFILE["supply_c"])
CELL = float(PROFILE["cell_m"])
U_M = 0.04445                 # 1 U yüksekliği (m)
RACK_BASE_M = 0.1             # U1'in alt kenarı, yükseltilmiş döşemeden (m)
DT_FULL = 15.0                # tam yükte çıkış - giriş farkı (K)
FLOW_IDLE = 0.4               # boştaki fan hava akışı / en yüksek hava akışı
LIMIT_REC, LIMIT_ALLOW = 27.0, 32.0
# Soğutucuların üfleme sıcaklığı salınımı (kontrol döngüsü): periyot (s) ve faz; kabin, iki yanındaki soğutucunun ortalamasını alır
COOLERS = {"C1": (17 * 60, 0.0), "C2": (21 * 60, 2.1), "C3": (26 * 60, 4.2)}
RACK_COOLERS = {"K1": ("C1", "C2"), "K2": ("C1", "C2"), "K3": ("C2", "C3"), "K4": ("C2", "C3")}
CACHE_S = 10
_cache = {"at": 0.0}


def _hash01(*parts):
    h = hashlib.blake2b("|".join(map(str, parts)).encode(), digest_size=8).digest()
    return int.from_bytes(h, "big") / 2 ** 64


def _smooth_noise(seed, t, step):
    """-1..1 arası, `step` saniyede bir düğüm noktası olan, düğümler arasında yumuşak geçişli tekrarlanabilir gürültü."""
    k = math.floor(t / step)
    f = t / step - k
    f = f * f * (3 - 2 * f)
    a, b = _hash01(seed, k) * 2 - 1, _hash01(seed, k + 1) * 2 - 1
    return a + (b - a) * f


def cooler_supply(name, t):
    period, phase = COOLERS[name]
    return SUPPLY + 0.25 * math.sin(2 * math.pi * t / period + phase) + 0.05 * _smooth_noise("sup" + name, t, 90)


def _profile_rise(rack, y):
    prof = PROFILE["racks"].get(rack)
    if not prof:
        return 0.0
    p = prof["inlet_c"]
    x = min(max(y / CELL - 0.5, 0.0), len(p) - 1.0)   # hücre merkezleri arasında doğrusal ara değer
    i = int(x)
    j = min(i + 1, len(p) - 1)
    v = p[i] + (p[j] - p[i]) * (x - i)
    return max(0.0, v - SUPPLY)


def _devices():
    """NetBox'tan açık cihazlar ve kabin güçleri (10 s önbellek; Prometheus ve 3B oda aynı anda sorabilir)."""
    if time.time() - _cache["at"] < CACHE_S and "devs" in _cache:
        return _cache["devs"], _cache["rack_kw"]
    R._load_static()
    st = R._static
    rack_ids = [r["id"] for r in st["racks"]]
    devices = R._all(f"devices/?location_id={st['loc_id']}&" + "&".join(f"rack_id={i}" for i in rack_ids) + "&limit=1000")
    devs, rack_kw = [], {r["name"]: 0.0 for r in st["racks"]}
    for d in devices:
        du = st["types"].get((d.get("device_type") or {}).get("id"))
        if d.get("position") is None or not du:
            continue
        status = (d.get("status") or {}).get("value")
        if status in R.FAULT_STATES or status in R.OFF_STATES:
            continue
        cf = d.get("custom_fields") or {}
        w, rated = R._num(cf.get("power_draw_w")), st["rated"].get(d["id"])
        if w is None or w < 0 or not rated:
            continue
        rack = (d.get("rack") or {}).get("name", "")
        rack_kw[rack] = rack_kw.get(rack, 0.0) + w / 1000
        devs.append({"id": d["id"], "name": d["name"], "rack": rack, "w": w, "rated": rated,
                     "y": RACK_BASE_M + (float(d["position"]) - 1 + du / 2) * U_M})
    _cache.update(at=time.time(), devs=devs, rack_kw=rack_kw)
    return devs, rack_kw


def _scale(rack, rack_kw):
    prof = PROFILE["racks"].get(rack)
    return rack_kw.get(rack, 0.0) / prof["cfd_kw"] if prof and prof["cfd_kw"] else 1.0


def device_temps(dev, t, rack_kw):
    a, b = RACK_COOLERS.get(dev["rack"], ("C2", "C2"))
    sup = (cooler_supply(a, t) + cooler_supply(b, t)) / 2
    inlet = sup + _profile_rise(dev["rack"], dev["y"]) * _scale(dev["rack"], rack_kw) + 0.15 * _smooth_noise("in" + dev["name"], t, 300)
    f = min(1.0, dev["w"] / dev["rated"])
    dt = DT_FULL * f / (FLOW_IDLE + (1 - FLOW_IDLE) * f)
    dt = min(max(dt, 3.0), 20.0) + 0.3 * _smooth_noise("dt" + dev["name"], t, 180)
    return round(inlet, 1), round(inlet + dt, 1)


def state(t=None):
    """Şu anki (ya da verilen andaki) tüm açık cihazların sıcaklıkları."""
    t = time.time() if t is None else t
    devs, rack_kw = _devices()
    out = {}
    for d in devs:
        i, e = device_temps(d, t, rack_kw)
        out[str(d["id"])] = {"name": d["name"], "rack": d["rack"], "inlet": i, "exhaust": e}
    return {"t": int(t), "supply_c": SUPPLY, "limit_c": LIMIT_REC, "allowable_c": LIMIT_ALLOW,
            "coolers": {c: round(cooler_supply(c, t), 1) for c in COOLERS}, "devices": out}


def history(dev_id, hours=24, step=300):
    """Bir cihazın geçmişi: bugünkü NetBox verisiyle (watt değerleri sabit) aynı modelden yeniden hesaplanır."""
    devs, rack_kw = _devices()
    dev = next((d for d in devs if d["id"] == dev_id), None)
    if not dev:
        return None
    now = math.floor(time.time() / step) * step
    pts = []
    for k in range(int(hours * 3600 / step), -1, -1):
        t = now - k * step
        i, e = device_temps(dev, t, rack_kw)
        pts.append([int(t), i, e])
    return {"id": dev_id, "name": dev["name"], "step": step, "limit_c": LIMIT_REC, "points": pts}


def metrics_text():
    s = state()
    dc = R.DC
    lines, racks = [], {}
    for d in s["devices"].values():
        lines.append(f'dc_device_inlet_temp_celsius{{dc="{dc}",rack="{R._esc(d["rack"])}",device="{R._esc(d["name"])}"}} {d["inlet"]}')
        lines.append(f'dc_device_exhaust_temp_celsius{{dc="{dc}",rack="{R._esc(d["rack"])}",device="{R._esc(d["name"])}"}} {d["exhaust"]}')
        racks.setdefault(d["rack"], []).append(d)
    out = ["# HELP dc_device_inlet_temp_celsius Device inlet air temperature (live model: CFD profile + cooler supply).",
           "# TYPE dc_device_inlet_temp_celsius gauge",
           "# HELP dc_device_exhaust_temp_celsius Device exhaust air temperature (inlet + delta-T from power and fan airflow).",
           "# TYPE dc_device_exhaust_temp_celsius gauge", *lines,
           "# HELP dc_rack_inlet_temp_top_celsius Hottest device inlet in the rack.", "# TYPE dc_rack_inlet_temp_top_celsius gauge",
           *[f'dc_rack_inlet_temp_top_celsius{{dc="{dc}",rack="{R._esc(r)}"}} {max(x["inlet"] for x in v)}' for r, v in sorted(racks.items())],
           "# HELP dc_rack_delta_t_celsius Mean exhaust minus mean inlet of the rack's running devices.", "# TYPE dc_rack_delta_t_celsius gauge",
           *[f'dc_rack_delta_t_celsius{{dc="{dc}",rack="{R._esc(r)}"}} '
             f'{round(sum(x["exhaust"] - x["inlet"] for x in v) / len(v), 2)}' for r, v in sorted(racks.items())],
           "# HELP dc_cooler_supply_temp_celsius InRow cooler supply air temperature (set point 18 C).", "# TYPE dc_cooler_supply_temp_celsius gauge",
           *[f'dc_cooler_supply_temp_celsius{{dc="{dc}",cooler="{c}"}} {v}' for c, v in s["coolers"].items()],
           "# HELP dc_inlet_limit_celsius ASHRAE recommended maximum inlet temperature.", "# TYPE dc_inlet_limit_celsius gauge",
           f'dc_inlet_limit_celsius{{dc="{dc}"}} {LIMIT_REC}']
    return "\n".join(out) + "\n"
