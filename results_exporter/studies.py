# Kaynak: SmartDC (Kodlar/Bitnet/smartdc, v1.0.15, 26 Kasım 2026) kopyası. Değişen yalnızca içe aktarma yolları ve veri klasörü;
# hesap ve sayılar aynıdır (sunucudaki /api/results/metrics çıktısıyla birebir karşılaştırılır).
"""The two simulation studies of the Bitnet room on the demo pages: room cooling (web/cooling.html,
"Extended XGBoost scheduling") and GPU sharing (web/gpu-sharing.html).

Both are recorded results of the studies' own runs (config/integrations/room_cooling_study.json,
config/integrations/gpu_sharing_study.json): nothing is simulated here. The API validates them and adds
the percentage changes against the base case, the only arithmetic on them, so the pages and Grafana
(api/results_metrics.py) show the same numbers. Evidence class: simulation.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

INTEGRATIONS = Path(__file__).resolve().parent / "data"
COOLING_FILE = INTEGRATIONS / "room_cooling_study.json"
GPU_FILE = INTEGRATIONS / "gpu_sharing_study.json"


def change_percent(value: float, base: float) -> float:
    """Change against the base case, in percent (negative = less)."""
    return 100.0 * (value / base - 1.0)


# ---------------------------------------------------------------- room cooling


class SliceGrid(BaseModel):
    """The horizontal temperature slice: nx × ny cells of cell_m, from (x0_m, z0_m), at height_m."""

    nx: int
    ny: int
    x0_m: float
    z0_m: float
    cell_m: float
    height_m: float


class Box(BaseModel):
    centre_m: tuple[float, float, float]
    size_m: tuple[float, float, float]


class CoolingGeometry(BaseModel):
    slice: SliceGrid
    racks: dict[str, tuple[float, float]]  # x extent of each cabinet (m)
    coolers: dict[str, tuple[float, float]]  # x extent of each InRow cooler (m)
    cabinet: dict[str, float]  # height_m, depth_m, z_m (centre of the row)
    room: Box
    ups: Box


class CoolingSetting(BaseModel):
    coolers_on: int
    coolers_off: list[str]
    supply_c: float
    it_kw: float
    chiller_kw: float
    fan_kw: float
    cooling_kw: float
    total_kw: float
    cop: float
    max_inlet_c: float
    rack_inlet_c: dict[str, float]  # hottest inlet of each cabinet
    rack_it_kw: dict[str, float]  # IT power of each cabinet (sums to it_kw)
    slice_c: list[Optional[float]]  # row-major, null = inside a cabinet or cooler


class CoolingLoad(BaseModel):
    base: CoolingSetting
    optimised: CoolingSetting


class CoolingChange(BaseModel):
    """Optimised against base, percent."""

    it: float
    cooling: float
    total: float


class RoomCoolingStudy(BaseModel):
    study: str
    evidence: Literal["simulation"]
    source: str
    inlet_limit_c: float  # top of the ASHRAE recommended inlet range
    colour_scale_c: tuple[float, float]
    geometry: CoolingGeometry
    loads: dict[str, CoolingLoad]  # key: busy CPU cores

    @model_validator(mode="after")
    def _consistent(self) -> "RoomCoolingStudy":
        cells = self.geometry.slice.nx * self.geometry.slice.ny
        for load in self.loads.values():
            for s in (load.base, load.optimised):
                assert len(s.slice_c) == cells, "slice size"
                assert set(s.rack_inlet_c) == set(s.rack_it_kw) == set(self.geometry.racks), "racks"
                assert abs(sum(s.rack_it_kw.values()) - s.it_kw) < 0.01, "cabinet IT power"
                assert set(s.coolers_off) <= set(self.geometry.coolers), "coolers"
                assert s.coolers_on + len(s.coolers_off) == len(self.geometry.coolers), "cooler count"
        return self


class RoomCoolingOut(RoomCoolingStudy):
    changes: dict[str, CoolingChange] = Field(default_factory=dict)


def cooling_changes(study: RoomCoolingStudy) -> dict[str, CoolingChange]:
    return {
        cores: CoolingChange(
            it=change_percent(load.optimised.it_kw, load.base.it_kw),
            cooling=change_percent(load.optimised.cooling_kw, load.base.cooling_kw),
            total=change_percent(load.optimised.total_kw, load.base.total_kw),
        )
        for cores, load in study.loads.items()
    }


@lru_cache(maxsize=2)
def _cooling(stamp: float) -> RoomCoolingOut:
    study = RoomCoolingStudy.model_validate(json.loads(COOLING_FILE.read_text(encoding="utf-8")))
    return RoomCoolingOut(**study.model_dump(), changes=cooling_changes(study))


def load_room_cooling() -> RoomCoolingOut:
    return _cooling(COOLING_FILE.stat().st_mtime)


# ---------------------------------------------------------------- GPU sharing

GpuMode = Literal["base", "idle_off", "realistic"]
GPU_MODES: tuple[GpuMode, ...] = ("base", "idle_off", "realistic")


class GpuAssumptions(BaseModel):
    real_use_percent: float  # real use of a requested GPU
    max_jobs_per_gpu: int
    max_gpu_use_percent: float
    literature_gpu_use_percent: float  # the share reached in the calibration literature (EaCO)
    runtime_change_percent: float  # longer run of shared jobs
    standby_w: float  # a switched-off server
    spare_servers: int
    wakes_per_day: int
    boot_min: float
    calibration: list[str]


class GpuLayout(BaseModel):
    u_height_m: float
    rack_pitch_m: float
    racks: list[str]


class GpuServer(BaseModel):
    rack: str
    u: int
    gpus: int


class GpuServerRun(BaseModel):
    power_w: float
    on: bool
    load_gpus: float  # real GPU use on the server, in whole GPUs


class GpuModeRun(BaseModel):
    power_kw: float  # the GPU servers together
    servers_on: int
    gpus_in_use: int
    gpu_use_percent: float
    runtime_change_percent: float
    servers: list[GpuServerRun]  # in the order of GpuSharingStudy.servers


class GpuChange(BaseModel):
    """Against Base, percent: power, and energy with the longer runtime."""

    power: float
    energy: float


class GpuSharingStudy(BaseModel):
    study: str
    evidence: Literal["simulation"]
    source: str
    assumptions: GpuAssumptions
    layout: GpuLayout
    servers: list[GpuServer]
    other_devices_u: dict[str, list[int]]  # rack -> U of every other device (drawn, not simulated)
    runs: dict[str, dict[GpuMode, GpuModeRun]]  # key: number of jobs

    @model_validator(mode="after")
    def _consistent(self) -> "GpuSharingStudy":
        for modes in self.runs.values():
            assert set(modes) == set(GPU_MODES), "modes"
            for run in modes.values():
                assert len(run.servers) == len(self.servers), "servers"
                assert run.servers_on == sum(s.on for s in run.servers), "servers on"
        assert {s.rack for s in self.servers} | set(self.other_devices_u) <= set(self.layout.racks), "racks"
        return self


class GpuSharingOut(GpuSharingStudy):
    changes: dict[str, dict[GpuMode, Optional[GpuChange]]] = Field(default_factory=dict)


def gpu_changes(study: GpuSharingStudy) -> dict[str, dict[GpuMode, Optional[GpuChange]]]:
    out: dict[str, dict[GpuMode, Optional[GpuChange]]] = {}
    for jobs, modes in study.runs.items():
        base = modes["base"].power_kw
        out[jobs] = {"base": None}
        for mode in GPU_MODES[1:]:
            run = modes[mode]
            # Shared jobs run longer: the energy of the same work is power × the longer runtime.
            energy = run.power_kw * (1.0 + run.runtime_change_percent / 100.0)
            out[jobs][mode] = GpuChange(power=change_percent(run.power_kw, base), energy=change_percent(energy, base))
    return out


@lru_cache(maxsize=2)
def _gpu(stamp: float) -> GpuSharingOut:
    study = GpuSharingStudy.model_validate(json.loads(GPU_FILE.read_text(encoding="utf-8")))
    return GpuSharingOut(**study.model_dump(), changes=gpu_changes(study))


def load_gpu_sharing() -> GpuSharingOut:
    return _gpu(GPU_FILE.stat().st_mtime)
