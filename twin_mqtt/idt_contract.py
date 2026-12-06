"""The data contract proposed to the iDT4GDC partner for its data-centre locations.

One HTTP GET returns a snapshot of a location: what is installed (racks, devices, U positions)
and its present readings. We poll it; nothing is pushed to us. Units are in the field names (SI,
power in kW for facility and racks, W for devices). Readings a location does not have are left
out — they are shown as "—", never filled in. docs/idt-veri-sozlesmesi.md is the human version
(English, to send to the partner); config/integrations/idt_sample.json is an example.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "1.0"
TELEMETRY_PATH = "/api/v1/telemetry"

DeviceRole = Literal["server", "gpu_server", "storage", "network", "other"]
DeviceStatus = Literal["active", "offline", "maintenance"]


class _Model(BaseModel):
    # Extra fields are allowed (a partner may send more than we read) and ignored.
    model_config = ConfigDict(extra="ignore")


class Location(_Model):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    city: Optional[str] = None
    country: Optional[str] = None
    timezone: Optional[str] = None


class Facility(_Model):
    total_power_kw: Optional[float] = Field(default=None, ge=0)
    it_power_kw: Optional[float] = Field(default=None, ge=0)
    cooling_power_kw: Optional[float] = Field(default=None, ge=0)
    # On-site renewable power serving the location now (PV, …); grid draw = total − renewable.
    renewable_power_kw: Optional[float] = Field(default=None, ge=0)
    # The location's grid emission factor; without it the demo uses the Turkish ministry's.
    grid_co2_kg_per_kwh: Optional[float] = Field(default=None, ge=0, le=2)
    outdoor_temp_c: Optional[float] = None


class Device(_Model):
    id: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=120)
    role: DeviceRole = "server"
    u_position: int = Field(ge=1, le=60)  # lowest U the device occupies
    u_height: int = Field(default=1, ge=1, le=20)
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    status: DeviceStatus = "active"
    power_w: Optional[float] = Field(default=None, ge=0)
    inlet_temp_c: Optional[float] = Field(default=None, ge=-20, le=90)
    outlet_temp_c: Optional[float] = Field(default=None, ge=-20, le=120)
    cpu_util_pct: Optional[float] = Field(default=None, ge=0, le=100)
    gpu_count: int = Field(default=0, ge=0, le=16)
    gpu_util_pct: Optional[float] = Field(default=None, ge=0, le=100)


class Rack(_Model):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    u_height: int = Field(default=42, ge=1, le=60)
    tenant: Optional[str] = None
    power_kw: Optional[float] = Field(default=None, ge=0)  # None: the sum of its devices
    inlet_temp_c: Optional[float] = Field(default=None, ge=-20, le=90)
    outlet_temp_c: Optional[float] = Field(default=None, ge=-20, le=120)
    humidity_pct: Optional[float] = Field(default=None, ge=0, le=100)
    devices: list[Device] = []

    @model_validator(mode="after")
    def _fits(self) -> "Rack":
        used: dict[int, str] = {}
        for d in self.devices:
            top = d.u_position + d.u_height - 1
            if top > self.u_height:
                raise ValueError(f"device {d.id} reaches U{top}, above the rack's {self.u_height}U")
            for u in range(d.u_position, top + 1):
                if u in used:
                    raise ValueError(f"devices {used[u]} and {d.id} both occupy U{u}")
                used[u] = d.id
        return self


class Snapshot(_Model):
    schema_version: str
    location: Location
    timestamp: datetime
    facility: Facility = Facility()
    racks: list[Rack] = Field(min_length=1, max_length=400)

    @model_validator(mode="after")
    def _known(self) -> "Snapshot":
        if self.schema_version.split(".")[0] != SCHEMA_VERSION.split(".")[0]:
            raise ValueError(f"schema_version {self.schema_version} is not {SCHEMA_VERSION}")
        ids = [r.id for r in self.racks]
        if len(set(ids)) != len(ids):
            raise ValueError("rack ids must be unique")
        return self
