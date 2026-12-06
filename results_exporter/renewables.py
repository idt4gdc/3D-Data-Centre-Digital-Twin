# Kaynak: SmartDC (Kodlar/Bitnet/smartdc, v1.0.15, 26 Kasım 2026) kopyası. Değişen yalnızca içe aktarma yolları ve veri klasörü;
# hesap ve sayılar aynıdır (sunucudaki /api/results/metrics çıktısıyla birebir karşılaştırılır).
"""The Renewable Energy Engine of iDT4GDC D3.4, as an hourly year (8,760 steps).

D3.4 §3 describes the method and Table 5 its results; this module runs the same four scenarios
on the demo room's load and on D3.4's own reference pool:

  S0  grid only
  S1  PV used directly: renewable = min(load, PV)
  S2  S1 + renewable-aware timing: up to `flexible_share` of each day's energy moves from hours
      without PV (night first, at most `max_hour_reduction` of any one hour) into hours with PV
      surplus; the day's energy is preserved
  S3  S2 + battery: greedy dispatch — surplus charges first, deficit discharges before the grid
      (power limit, SOC window, round-trip loss split evenly between charge and discharge)

REF = renewable energy serving the load / load energy; CO₂ = grid import × CEF (constant, as in
D3.4). The PV and load profiles are synthetic, deterministic and normalised to the annual figures
— D3.4's own profiles are not published, so the totals match its inputs but hour-by-hour they
differ, and so do the results a little (shown beside its Table 5).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np

from config import RenewableEngineConfig

HOURS = 8760
SCENARIOS = ("S0", "S1", "S2", "S3")
SCENARIO_NAMES = {
    "S0": "Yalnız şebeke",
    "S1": "GES doğrudan",
    "S2": "GES + iş kaydırma",
    "S3": "GES + batarya + iş kaydırma",
}

# D3.4 Table 5 (annual results of its Istanbul simulation, 57.23 MWh pool, CEF 0.431).
D34_TABLE5 = {
    "S0": {"grid_mwh": 57.23, "renewable_mwh": 0.00, "ref_percent": 0.00, "surplus_mwh": 0.00, "co2_t": 24.66},
    "S1": {"grid_mwh": 35.66, "renewable_mwh": 21.56, "ref_percent": 37.68, "surplus_mwh": 5.44, "co2_t": 15.37},
    "S2": {"grid_mwh": 32.39, "renewable_mwh": 24.84, "ref_percent": 43.40, "surplus_mwh": 2.16, "co2_t": 13.96},
    "S3": {"grid_mwh": 30.43, "renewable_mwh": 26.80, "ref_percent": 46.82, "surplus_mwh": 0.00, "co2_t": 13.12},
}

# Istanbul's monthly clearness (share of clear-sky irradiation reaching the panels, Jan…Dec),
# shaped like its climate normals: grey winters, clear summers. Only the shape matters — the
# year is normalised to the specific yield.
MONTHLY_CLEARNESS = (0.40, 0.44, 0.50, 0.55, 0.62, 0.68, 0.71, 0.70, 0.64, 0.53, 0.43, 0.38)
DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
MONTH_OF_DAY = np.repeat(np.arange(12), DAYS_IN_MONTH)
MONTH_OF_HOUR = np.repeat(MONTH_OF_DAY, 24)


def pv_profile(cfg: RenewableEngineConfig) -> np.ndarray:
    """Hourly AC output (kW) of the PV array, as D3.4 §3.3 describes it: a daylight profile whose
    day length follows the sun at the latitude, weighted by the month, normalised to the yield.
    No day-to-day clouds (D3.4 has none either; with them direct matching drops ~3 points)."""
    day = np.repeat(np.arange(HOURS // 24), 24)
    hour = np.tile(np.arange(24) + 0.5, HOURS // 24)  # solar time, mid-hour
    declination = np.radians(23.44) * np.sin(2 * np.pi * (284 + day + 1) / 365)
    latitude = math.radians(cfg.latitude_deg)
    hour_angle = np.radians(15 * (hour - 12))
    elevation = np.sin(latitude) * np.sin(declination) + np.cos(latitude) * np.cos(declination) * np.cos(hour_angle)
    # Exponent < 1: diffuse light and a tilted array flatten the noon peak (AC peak ~2/3 of kWp).
    shape = np.clip(elevation, 0, None) ** 0.8 * np.array(MONTHLY_CLEARNESS)[MONTH_OF_HOUR]
    annual_kwh = cfg.pv_peak_kw * cfg.pv_specific_yield_kwh_per_kwp
    return np.minimum(shape * annual_kwh / shape.sum(), cfg.pv_peak_kw)


def load_shape() -> np.ndarray:
    """A small server pool's smooth utilisation over a year, 0…1 (D3.4 §3.2: daily, weekday /
    weekend and seasonal components; summer cooling makes the facility a little heavier)."""
    t = np.arange(HOURS)
    hour = t % 24
    weekday = (t // 24) % 7 < 5  # the year starts on a Monday
    daily = 0.5 - 0.5 * np.cos(2 * np.pi * (hour - 3) / 24)  # low ~03:00, high ~15:00
    seasonal = 0.5 - 0.5 * np.cos(2 * np.pi * (t / HOURS - 0.04))  # high in mid-July
    shape = 0.55 * daily * np.where(weekday, 1.0, 0.6) + 0.30 * seasonal + 0.15 * weekday
    return (shape - shape.min()) / (shape.max() - shape.min())


def scaled_load(mean_kw: float, min_kw: float, max_kw: float) -> np.ndarray:
    """The load shape spread over [min_kw, max_kw] with the given mean (a power on the shape moves
    its mean without changing the range)."""
    shape = load_shape()
    target = (mean_kw - min_kw) / (max_kw - min_kw)
    low, high = 0.05, 20.0
    for _ in range(60):
        gamma = math.sqrt(low * high)
        if (shape**gamma).mean() > target:
            low = gamma
        else:
            high = gamma
    return min_kw + (max_kw - min_kw) * shape**gamma


def shift_flexible(load: np.ndarray, pv: np.ndarray, share: float, max_reduction: float) -> np.ndarray:
    """D3.4 §3.4: move up to `share` of each day's energy from hours without PV surplus into its
    surplus hours (no more than the surplus there). Sources are taken darkest first — night
    before evening — each giving at most `max_reduction` of its load."""
    shifted = load.copy()
    for start in range(0, HOURS, 24):
        day = slice(start, start + 24)
        surplus = np.clip(pv[day] - load[day], 0, None)
        room = surplus.sum()
        if room <= 0:
            continue
        budget = min(share * load[day].sum(), room)
        sources = np.where(surplus <= 0)[0]
        moved = 0.0
        for h in sources[np.argsort(pv[day][sources], kind="stable")]:
            take = min(max_reduction * load[start + h], budget - moved)
            if take <= 0:
                break
            shifted[start + h] -= take
            moved += take
        shifted[start:start + 24] += surplus * (moved / room)
    return shifted


@dataclass
class Battery:
    capacity_kwh: float
    power_kw: float
    round_trip: float
    soc_min: float
    soc_max: float

    def dispatch(self, load: np.ndarray, pv: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Greedy hourly dispatch → (charge from PV kW, discharge to load kW, SOC 0…1 at hour end).
        Starts at the bottom of the window."""
        eff = math.sqrt(self.round_trip)
        low, high = self.soc_min * self.capacity_kwh, self.soc_max * self.capacity_kwh
        energy = low
        charge, discharge, soc = np.zeros(HOURS), np.zeros(HOURS), np.zeros(HOURS)
        for t in range(HOURS):
            net = pv[t] - load[t]
            if net > 0:
                charge[t] = min(net, self.power_kw, (high - energy) / eff)
                energy += charge[t] * eff
            else:
                discharge[t] = min(-net, self.power_kw, (energy - low) * eff)
                energy -= discharge[t] / eff
            soc[t] = energy / self.capacity_kwh
        return charge, discharge, soc


@dataclass
class ScenarioResult:
    load_kw: np.ndarray
    renewable_kw: np.ndarray  # PV (direct or via the battery) serving the load
    grid_kw: np.ndarray
    surplus_kw: np.ndarray  # PV neither used nor stored (export / curtailment)
    charge_kw: np.ndarray = field(default_factory=lambda: np.zeros(HOURS))
    soc: np.ndarray | None = None


def _direct(load: np.ndarray, pv: np.ndarray) -> ScenarioResult:
    used = np.minimum(load, pv)
    return ScenarioResult(load, used, load - used, pv - used)


def run_scenarios(cfg: RenewableEngineConfig, load: np.ndarray) -> tuple[np.ndarray, dict[str, ScenarioResult]]:
    pv = pv_profile(cfg)
    s0 = ScenarioResult(load, np.zeros(HOURS), load.copy(), np.zeros(HOURS))
    s1 = _direct(load, pv)
    shifted = shift_flexible(load, pv, cfg.flexible_share, cfg.max_hour_reduction)
    s2 = _direct(shifted, pv)
    battery = Battery(cfg.battery_kwh, cfg.battery_kw, cfg.battery_round_trip, cfg.battery_soc_min, cfg.battery_soc_max)
    charge, discharge, soc = battery.dispatch(shifted, pv)
    direct = np.minimum(shifted, pv)
    s3 = ScenarioResult(shifted, direct + discharge, shifted - direct - discharge, pv - direct - charge, charge, soc)
    return pv, {"S0": s0, "S1": s1, "S2": s2, "S3": s3}


def _mwh(series: np.ndarray) -> float:
    return float(series.sum()) / 1000


def summarise(cfg: RenewableEngineConfig, load: np.ndarray, grid_kg_per_kwh: float, now: datetime) -> dict:
    """Annual table, monthly matching, a representative summer 48 h and the engine's signals for
    the present hour — what the demo page draws."""
    pv, results = run_scenarios(cfg, load)
    baseline_co2 = _mwh(results["S0"].grid_kw) * grid_kg_per_kwh
    load_mwh = _mwh(load)
    scenarios = []
    for key in SCENARIOS:
        r = results[key]
        co2 = _mwh(r.grid_kw) * grid_kg_per_kwh
        scenarios.append({
            "id": key,
            "name": SCENARIO_NAMES[key],
            "grid_mwh": _mwh(r.grid_kw),
            "renewable_mwh": _mwh(r.renewable_kw),
            "ref_percent": 100 * _mwh(r.renewable_kw) / load_mwh,
            "surplus_mwh": _mwh(r.surplus_kw) if key != "S0" else 0.0,
            "co2_t": co2,
            "co2_saving_t": baseline_co2 - co2,
            "shifted_mwh": _mwh(np.clip(load - r.load_kw, 0, None)),
            "battery_mwh": _mwh(r.charge_kw),
        })

    monthly = {
        "load_mwh": [], "pv_mwh": [],
        **{f"{key}_renewable_mwh": [] for key in SCENARIOS[1:]},
    }
    for month in range(12):
        hours = MONTH_OF_HOUR == month
        monthly["load_mwh"].append(_mwh(load[hours]))
        monthly["pv_mwh"].append(_mwh(pv[hours]))
        for key in SCENARIOS[1:]:
            monthly[f"{key}_renewable_mwh"].append(_mwh(results[key].renewable_kw[hours]))

    # The clearest two-day window of July (D3.4 Fig. 4 shows a summer interval).
    july = np.where(MONTH_OF_HOUR == 6)[0]
    start = max(range(july[0], july[-1] - 47, 24), key=lambda h: pv[h:h + 48].sum())
    window = slice(start, start + 48)
    s3 = results["S3"]
    window_out = {
        "start_hour_of_year": start,
        "load_kw": load[window].tolist(),
        "scheduled_kw": s3.load_kw[window].tolist(),
        "pv_kw": pv[window].tolist(),
        "grid_kw": s3.grid_kw[window].tolist(),
        "battery_charge_kw": s3.charge_kw[window].tolist(),
        "battery_discharge_kw": (s3.renewable_kw - np.minimum(s3.load_kw, pv))[window].tolist(),
        "soc_percent": (100 * s3.soc[window]).tolist(),
    }

    # D3.4 §2 scheduling signals for this hour of the modelled year.
    start_of_year = datetime(now.year, 1, 1, tzinfo=timezone.utc)
    solar_hours = (now - start_of_year).total_seconds() / 3600 + cfg.longitude_deg / 15
    t = min(max(int(solar_hours), 0), HOURS - 1)
    day = slice(t - t % 24, t - t % 24 + 24)
    surplus_ahead = float(np.clip(pv[t:day.stop] - load[t:day.stop], 0, None).sum())
    if pv[t] > load[t]:
        recommendation = "run_now"  # PV surplus now: deferred work should start
    elif surplus_ahead > 0:
        recommendation = "defer"  # surplus later today: hold flexible work for it
    else:
        recommendation = "no_shift"
    signals = {
        "hour_of_year": t,
        "renewable_available_kw": float(pv[t]),
        "load_kw": float(load[t]),
        "residual_grid_kw": float(max(load[t] - pv[t], 0)),
        "renewable_match_ratio": float(min(pv[t], load[t]) / load[t]),
        "carbon_factor": grid_kg_per_kwh,
        "battery_soc_percent": float(100 * s3.soc[t]),
        "surplus_ahead_kwh": surplus_ahead,
        "shift_recommendation": recommendation,
    }
    return {
        "pv_mwh": _mwh(pv),
        "load_mwh": load_mwh,
        "load_min_kw": float(load.min()),
        "load_max_kw": float(load.max()),
        "grid_kg_per_kwh": grid_kg_per_kwh,
        "scenarios": scenarios,
        "monthly": monthly,
        "window": window_out,
        "signals": signals,
    }
