# Kaynak: twin-grafana-export/partners/exadigit.py (kopya). Değişiklikler: içe aktarma yolları ve salon dosyası
# bu klasöre taşındı; iş gönderme (submit) çıkarıldı, bu servis yalnızca dinler, broker'a hiçbir şey yayınlamaz.
"""The iDT4GDC partner's live twins (ExaDigiT / RAPS; systems london, reading, edinburgh — london is
their "Data Hall A") over MQTT, as described in their "iDT4GDC Live Twin Integration Guide": topics
idt4gdc/<system>/{power, cdu/<cdu>, racks/<cdu>, system, sim, jobs/<id>, jobs/<id>/power,
jobs/submit[/ack]}, JSON payloads, every message with its sim_id.

`TwinState` turns the message stream into a snapshot of the whole hall (every CDU's 12 racks), in our
partner data contract (partners/idt_contract.py), so the demo page shows it like any partner location. `MqttTwin` is the connection: TLS + username/password, outbound from
our server (no port is opened here), automatic reconnect, and job submission when the user may.

What is theirs and what is derived here:
  • hall IT power, CDU power / temperatures / flow / pumps, rack power (racks/<cdu>: every rack, idle
    included), jobs, energy, carbon: as sent;
  • which racks a job's nodes sit in: node n in rack n // 16, rack r on CDU r // 12, both 0-based
    (NODES_PER_RACK / RACKS_PER_CDU), as in their data_hall_a_from_netbox.py. The twin sends no
    server list (no names, models or U positions), so every rack at all three sites is drawn as a
    cabinet without servers. (Until 2026-12-03 London showed servers from our own "Data Hall A" NetBox
    file; removed at the user's request, as the partner did not send them.)
  • a node's power: its job's power / the job's node count (jobs run at full utilisation, per the
    guide); a rack's power is its racks/<cdu> value, else (before it arrives) the power of its jobs.
"""

from __future__ import annotations

import json
import logging
import re
import ssl
import threading
import time
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Optional

from idt_contract import SCHEMA_VERSION, Device, Facility, Location, Rack, Snapshot

logger = logging.getLogger(__name__)

NODES_PER_RACK = 16
RACKS_PER_CDU = 12
GPM_TO_LPM = 3.785411784  # US gallons per minute → litres per minute
JOB_DONE = {"COMPLETED", "FAILED", "CANCELLED", "TIMEOUT", "KILLED"}
# Salon dosyası yok: ortak sunucu listesi göndermiyor; kendi NetBox'ımızdan sunucu eklenmez (kullanıcı, 2026-12-03).
HALL_FILES: dict[str, Path] = {}
GPUS_PER_GPU_NODE = 8  # DGX B200, as in their config


@lru_cache(maxsize=None)
def load_hall(system: str) -> Optional[dict[str, Any]]:
    """The hall's racks in the twin's node order (real names, servers per slot), if we have it."""
    path = HALL_FILES.get(system)
    if path is None or not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _number(value: Any) -> Optional[int]:
    """A node / CDU id as a number: 17, "17", "node017", "cdu_03" → 17 / 3."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    match = re.search(r"(\d+)\s*$", str(value))
    return int(match.group(1)) if match else None


class TwinState:
    """The latest state of one ExaDigiT system, fed message by message (pure: no network)."""

    def __init__(self, system: str, hall: Optional[dict[str, Any]] = None):
        self.system = system
        self.hall = hall if hall is not None else load_hall(system)
        self.prefix = f"idt4gdc/{system}/"
        self.sim_id: Optional[str] = None
        self.sim: dict[str, Any] = {}
        self.power: dict[str, Any] = {}
        self.cdus: dict[int, dict[str, Any]] = {}
        self.rack_power: dict[int, float] = {}  # rack number (0-based, hall-wide) → kW, from racks/<cdu>
        self.system_stats: dict[str, Any] = {}
        self.jobs: dict[str, dict[str, Any]] = {}
        self.job_power: dict[str, float] = {}
        self.acks: dict[str, dict[str, Any]] = {}
        self.carbon_rate_kg_h: Optional[float] = None
        self._carbon_last: Optional[tuple[float, float]] = None  # (timestamp, carbon_t)
        self.last_message: Optional[float] = None
        self.last_timestamp: Optional[datetime] = None

    def _new_sim(self, sim_id: str) -> None:
        """A restarted simulation: what belonged to the old one goes (retained job messages outlive
        their simulation, per the guide)."""
        self.sim_id = sim_id
        self.power, self.cdus, self.system_stats, self.rack_power = {}, {}, {}, {}
        self.jobs, self.job_power = {}, {}
        self.carbon_rate_kg_h, self._carbon_last = None, None

    def feed(self, topic: str, payload: bytes | str) -> None:
        if not topic.startswith(self.prefix):
            return
        try:
            data = json.loads(payload)
        except (ValueError, TypeError):
            logger.warning("ExaDigiT: not JSON on %s", topic)
            return
        if not isinstance(data, dict):
            return
        path = topic[len(self.prefix):]
        sim_id = data.get("sim_id")
        if path == "sim":
            if sim_id and sim_id != self.sim_id and data.get("state") in (None, "running"):
                self._new_sim(sim_id)
            if sim_id == self.sim_id or self.sim_id is None:
                self.sim = data
            return
        if path == "jobs/submit/ack":
            if data.get("job_id") is not None:
                self.acks[str(data["job_id"])] = data
            return
        if path == "jobs/submit":
            return
        # Every other message belongs to a simulation; the first one seen sets it until a sim message says otherwise.
        if sim_id:
            if self.sim_id is None:
                self.sim_id = sim_id
            elif sim_id != self.sim_id:
                return
        self.last_message = time.time()
        stamp = data.get("timestamp")
        if isinstance(stamp, str):
            try:
                self.last_timestamp = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            except ValueError:
                pass
        if path == "power":
            self.power = data
        elif path.startswith("cdu/"):
            cdu = _number(data.get("cdu", path[4:]))
            if cdu is not None:
                self.cdus[cdu] = data
        elif path.startswith("racks/"):
            for rack in data.get("racks") or []:
                if isinstance(rack, dict) and isinstance(rack.get("power_kw"), (int, float)):
                    r = _number(rack.get("rack"))
                    if r is not None:
                        self.rack_power[r] = float(rack["power_kw"])
        elif path == "system":
            self._carbon(data)
            self.system_stats = data
        elif path.startswith("jobs/"):
            parts = path.split("/")
            if len(parts) == 3 and parts[2] == "power":
                if isinstance(data.get("power_w"), (int, float)):
                    self.job_power[parts[1]] = float(data["power_w"])
            elif len(parts) == 2:
                self.jobs[parts[1]] = data
                if str(data.get("state", "")).upper() in JOB_DONE:
                    self.job_power.pop(parts[1], None)

    def _carbon(self, data: dict[str, Any]) -> None:
        carbon = data.get("carbon_t")
        if not isinstance(carbon, (int, float)) or self.last_timestamp is None:
            return
        now = self.last_timestamp.timestamp()
        if self._carbon_last and now - self._carbon_last[0] >= 5 and carbon >= self._carbon_last[1]:
            self.carbon_rate_kg_h = (carbon - self._carbon_last[1]) * 1000 / ((now - self._carbon_last[0]) / 3600)
            self._carbon_last = (now, float(carbon))
        elif self._carbon_last is None or carbon < self._carbon_last[1]:
            self._carbon_last = (now, float(carbon))

    # --- what the page shows

    def running_nodes(self) -> dict[int, tuple[str, Optional[float]]]:
        """Node number → (job id, the node's share of the job's power in W) for running jobs."""
        out: dict[int, tuple[str, Optional[float]]] = {}
        for job_id, job in self.jobs.items():
            if str(job.get("state", "")).upper() != "RUNNING":
                continue
            nodes = [n for n in (_number(x) for x in job.get("nodes") or []) if n is not None]
            power = self.job_power.get(job_id)
            share = power / len(nodes) if power is not None and nodes else None
            for n in nodes:
                out[n] = (job_id, share)
        return out

    def rack_nodes_running(self) -> dict[int, int]:
        """Rack number → its nodes running a job. Jobs run at full utilisation (their guide, 2.4), so
        these nodes are at 100 % and the rest idle: the count is all there is to say per rack."""
        counts: dict[int, int] = {}
        for node in self.running_nodes():
            counts[node // NODES_PER_RACK] = counts.get(node // NODES_PER_RACK, 0) + 1
        return counts

    def cdu_numbers(self) -> list[int]:
        return sorted(self.cdus)

    def rack_count(self) -> int:
        """Racks in the hall: from the hall file, else the CDU count it sends × 12 (or the racks seen)."""
        if self.hall is not None:
            return len(self.hall["racks"])
        cdus = _number(self.power.get("cdus")) or 0
        return max(cdus * RACKS_PER_CDU, max(self.rack_power, default=-1) + 1)

    def rack_info(self, r: int, gpu_cdus: int) -> dict[str, Any]:
        """Rack r in node order: from the hall file, or (no file) a cabinet without servers; compute
        CDUs come first, then the `gpu_cdus` GPU CDUs (their node order)."""
        if self.hall is not None:
            return self.hall["racks"][r]
        cdus = self.rack_count() // RACKS_PER_CDU
        gpu = r // RACKS_PER_CDU >= cdus - gpu_cdus
        return {"name": f"{'G' if gpu else 'C'}{r // RACKS_PER_CDU + 1:02d}-{r % RACKS_PER_CDU + 1:02d}",
                "gpu": gpu, "u_height": 42, "servers": []}

    def snapshot(self, location_id: str, name: str, gpu_cdus: int = 0) -> Optional[Snapshot]:
        """The whole hall (every CDU's racks) as a partner snapshot; None until its power has arrived."""
        if not self.power:
            return None
        running = self.running_nodes()
        racks = []
        for r in range(self.rack_count()):
            info = self.rack_info(r, gpu_cdus)
            devices = []
            for slot, server in enumerate(info["servers"]):
                node = r * NODES_PER_RACK + slot
                job = running.get(node)
                gpus = GPUS_PER_GPU_NODE if info["gpu"] else 0
                devices.append(Device(
                    id=server["name"], name=server["name"], role="gpu_server" if gpus else "server",
                    u_position=server["u"], u_height=server["u_height"], model=server["model"], status="active",
                    power_w=job[1] if job else None, cpu_util_pct=100.0 if job else 0.0,
                    gpu_count=gpus, gpu_util_pct=(100.0 if job else 0.0) if gpus else None,
                ))
            if r in self.rack_power:
                power = self.rack_power[r]
            else:
                shares = (running.get(r * NODES_PER_RACK + s, (None, None))[1] for s in range(NODES_PER_RACK))
                power = sum(w for w in shares if w is not None) / 1000
            cdu = r // RACKS_PER_CDU + 1
            kind = "GPU" if info["gpu"] else "Compute"
            racks.append(Rack(id=info["name"], name=f"CDU {cdu} · {kind} · {info['name']}", u_height=info["u_height"],
                              tenant=None, power_kw=power, devices=devices))
        pumps = [c.get("pump_kw") for c in self.cdus.values() if isinstance(c.get("pump_kw"), (int, float))]
        return Snapshot(
            schema_version=SCHEMA_VERSION,
            location=Location(id=location_id, name=name, timezone="UTC"),
            timestamp=self.last_timestamp or datetime.now(timezone.utc),
            facility=Facility(it_power_kw=self.power.get("it_power_kw"),
                              cooling_power_kw=sum(pumps) if pumps else None),
            racks=racks,
        )

    def summary(self, cdu: int) -> dict[str, Any]:
        """Hall and CDU figures for the panel and KPI bar (as sent; flow in L/min)."""
        c = self.cdus.get(cdu, {})
        flow = c.get("flow_gpm")
        return {
            "sim_id": self.sim_id, "sim_state": self.sim.get("state"),
            "it_power_kw": self.power.get("it_power_kw"), "cdus": self.power.get("cdus"),
            "max_return_temp_c": self.power.get("max_return_temp_c"), "supply_temp_c": self.power.get("supply_temp_c"),
            "jobs_running": self.system_stats.get("jobs_running"), "jobs_pending": self.system_stats.get("jobs_pending"),
            "jobs_completed": self.system_stats.get("jobs_completed"), "energy_mwh": self.system_stats.get("energy_mwh"),
            "carbon_t": self.system_stats.get("carbon_t"), "cost": self.system_stats.get("cost"),
            "p_flops": self.system_stats.get("p_flops"), "carbon_kg_per_hour": self.carbon_rate_kg_h,
            "cdu": cdu, "cdu_power_kw": c.get("power_kw"), "cdu_loss_kw": c.get("loss_kw"),
            "cdu_supply_temp_c": c.get("supply_temp_c"), "cdu_return_temp_c": c.get("return_temp_c"),
            "cdu_flow_lpm": flow * GPM_TO_LPM if isinstance(flow, (int, float)) else None, "cdu_pump_kw": c.get("pump_kw"),
            "cdu_numbers": self.cdu_numbers(),
            "demo_jobs": sorted((j for j in self.jobs.values() if not str(j.get("job_id", "")).startswith("bg-")),
                                key=lambda j: str(j.get("time_submission", "")), reverse=True)[:8],
        }


class MqttTwin:
    """The MQTT connection to the partner's broker. Started by connect(), stopped by disconnect()."""

    def __init__(self, system: str, client_factory: Optional[Callable[[str], Any]] = None):
        self.state = TwinState(system)
        self.system = system
        self.status = "disconnected"  # disconnected / connecting / ok / error
        self.error: Optional[str] = None
        self._client: Any = None
        self._lock = threading.Lock()
        self._acks: dict[str, threading.Event] = {}
        self._factory = client_factory

    def connect(self, host: str, port: int, tls: bool, username: str, password: str, wait_s: float = 6.0) -> None:
        import paho.mqtt.client as mqtt

        self.disconnect()
        with self._lock:
            self.state = TwinState(self.system)
            self.status, self.error = "connecting", None
            client = (self._factory or (lambda cid: mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid)))(
                f"smartdc-{uuid.uuid4().hex[:8]}")
            if username:
                client.username_pw_set(username, password)
            if tls:
                client.tls_set(cert_reqs=ssl.CERT_REQUIRED)  # the system CA store (their certificate is Let's Encrypt)
            client.reconnect_delay_set(min_delay=2, max_delay=30)
            ready = threading.Event()

            def on_connect(c, _u, _flags, reason, _props=None):
                if getattr(reason, "is_failure", False):
                    self.status, self.error = "error", f"broker: {reason}"
                else:
                    self.status, self.error = "ok", None
                    c.subscribe(f"idt4gdc/{self.system}/#", qos=1)
                ready.set()

            def on_disconnect(_c, _u, _flags, reason, _props=None):
                if self.status == "ok":
                    self.status, self.error = "error", f"bağlantı koptu: {reason}; yeniden deneniyor"

            def on_message(_c, _u, msg):
                self.state.feed(msg.topic, msg.payload)
                if msg.topic.endswith("/jobs/submit/ack"):
                    try:
                        job_id = str(json.loads(msg.payload).get("job_id"))
                    except (ValueError, AttributeError):
                        return
                    if job_id in self._acks:
                        self._acks[job_id].set()

            client.on_connect, client.on_disconnect, client.on_message = on_connect, on_disconnect, on_message
            self._client = client
            try:
                client.connect_async(host, port, keepalive=45)
                client.loop_start()
            except (OSError, ValueError) as exc:
                self.status, self.error = "error", f"bağlantı: {exc}"
                return
        if not ready.wait(wait_s) and self.status == "connecting":
            self.status, self.error = "error", f"{host}:{port} yanıt vermedi (adres, port ya da güvenlik duvarı)"

    def disconnect(self) -> None:
        with self._lock:
            if self._client is not None:
                try:
                    self._client.loop_stop()
                    self._client.disconnect()
                except Exception:  # the old connection is gone either way
                    pass
            self._client = None
            self.status, self.error = "disconnected", None
