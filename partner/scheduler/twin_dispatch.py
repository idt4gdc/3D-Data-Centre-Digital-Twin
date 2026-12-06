"""
Dispatches confirmed jobs to the iDT4GDC digital twins (idt4gdc-digital-twins) over MQTT.

When a confirmed job's start time arrives, it is submitted to the live twin of the site the
solver chose (`idt4gdc/<site>/jobs/submit`), which then simulates its power, cooling and
telemetry. The twin's answers are written back to `scheduled_jobs`:

  twin_state   NULL        not dispatched yet
               waiting     start time reached, but the site has no running live sim yet
               dispatched  published, waiting for the relay's ack
               accepted    the relay accepted it; waiting for the sim to pick it up
               pending     queued in the sim (the site is full)
               running     running in the sim
               completed   finished in the sim
               rejected    refused (twin_error says why, e.g. bigger than the site)
               lost        never seen running, or its sim ended while it ran
               missed      its end time passed before it could be dispatched
               cancelled   cancelled on the twin (the job was cleared from the queue)

Only active when TWIN_MQTT_HOST is set, so the demo runs unchanged without the twins.

Units: `resource_count` is a node count, as the twins count it (CPU servers, or DGX nodes for
GPU jobs), so it is sent as `nodes` unchanged; GPU jobs set `gpus: 1`, which places them on the
site's GPU nodes. The run time sent is the time left until the planned end, so the twin's job
ends when the plan says even if dispatch was late (e.g. after a scheduler restart).
"""
import json
import logging
import os
import re
import ssl
import threading
import time
from datetime import datetime, timezone
from typing import Callable, Optional

log = logging.getLogger(__name__)

MQTT_HOST = os.getenv("TWIN_MQTT_HOST", "")
MQTT_TLS = os.getenv("TWIN_MQTT_TLS", "false").lower() in ("1", "true", "yes")
MQTT_PORT = int(os.getenv("TWIN_MQTT_PORT") or ("8883" if MQTT_TLS else "1883"))
MQTT_CAFILE = os.getenv("TWIN_MQTT_CAFILE") or None      # default: the system CAs
MQTT_USERNAME = os.getenv("TWIN_MQTT_USERNAME", "scheduler")
MQTT_PASSWORD = os.getenv("TWIN_MQTT_PASSWORD", "")
PREFIX = os.getenv("TWIN_MQTT_PREFIX", "idt4gdc")
JOB_PREFIX = os.getenv("TWIN_JOB_PREFIX", "sched")
INTERVAL_S = float(os.getenv("TWIN_DISPATCH_INTERVAL_S", "10"))
# An accepted job the twin hasn't reported (pending or running) within this time is marked lost:
# usually no live sim was running for the site, so nothing consumed it.
START_TIMEOUT_S = float(os.getenv("TWIN_START_TIMEOUT_S", "300"))
ACK_TIMEOUT_S = float(os.getenv("TWIN_ACK_TIMEOUT_S", "60"))
MIN_RUNTIME_S = 60

SITE_RE = re.compile(r"^[a-z0-9_]+$")

MIGRATION = """
ALTER TABLE scheduled_jobs
    ADD COLUMN IF NOT EXISTS twin_site          VARCHAR(50),
    ADD COLUMN IF NOT EXISTS twin_job_id        TEXT,
    ADD COLUMN IF NOT EXISTS twin_state         VARCHAR(20),
    ADD COLUMN IF NOT EXISTS twin_error         TEXT,
    ADD COLUMN IF NOT EXISTS twin_sim_id        TEXT,
    ADD COLUMN IF NOT EXISTS twin_dispatched_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS twin_started_at    TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS twin_ended_at      TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS twin_power_w       DOUBLE PRECISION;
CREATE UNIQUE INDEX IF NOT EXISTS idx_scheduled_jobs_twin_job_id ON scheduled_jobs (twin_job_id);
"""

# Twin job states (RAPS) -> twin_state. Anything finished other than these counts as completed:
# RAPS has no cancelled state, a cancelled job reports COMPLETED.
TWIN_JOB_STATES = {"PENDING": "pending", "RUNNING": "running"}
ACTIVE = ("dispatched", "accepted", "pending", "running")


def enabled() -> bool:
    return bool(MQTT_HOST)


def site_key(dc: dict) -> str:
    """The twin site name (`<dc>` in the MQTT topics) for a DATA_CENTRES entry: its `twin` key,
    else its name in lower case (Reading -> reading)."""
    return str(dc.get("twin") or dc["name"]).lower()


def twin_job_id(submission_id: int, start_time: datetime) -> str:
    """Unique per job and planned start, so a recreated database (ids from 1 again) can't collide
    with a job the same day's sim has already seen (the twin rejects duplicate ids)."""
    return f"{JOB_PREFIX}-{submission_id}-{start_time.astimezone(timezone.utc):%Y%m%dT%H%M}"


def submit_payload(job_id: str, job_type: str, resource_count: int, end_time: datetime,
                   now: datetime) -> Optional[dict]:
    """The twin's job submission, or None when too little of the planned run is left."""
    runtime = (end_time - now).total_seconds()
    if runtime < MIN_RUNTIME_S:
        return None
    return {"job_id": job_id, "runtime_s": int(runtime), "nodes": int(resource_count),
            "gpus": 1 if job_type == "GPU" else 0}


def parse_job_topic(topic: str) -> Optional[tuple[str, str, str]]:
    """`<prefix>/<site>/jobs/<job_id>[/power]` -> (site, job_id, kind), kind 'state' or 'power';
    None for other topics (including jobs/submit[/ack] and jobs/cancel[/ack])."""
    parts = topic.split("/")
    if len(parts) < 4 or parts[0] != PREFIX or parts[2] != "jobs":
        return None
    if parts[3] in ("submit", "cancel"):
        return None
    if len(parts) == 4:
        return parts[1], parts[3], "state"
    if len(parts) == 5 and parts[4] == "power":
        return parts[1], parts[3], "power"
    return None


class TwinDispatcher:
    def __init__(self, new_conn: Callable, data_centres: list[dict]):
        import paho.mqtt.client as mqtt     # only needed when dispatch is on

        self.new_conn = new_conn
        self.sites = {dc["name"]: site_key(dc) for dc in data_centres}
        for name, site in self.sites.items():
            if not SITE_RE.match(site):
                raise ValueError(f"data centre {name}: twin site {site!r} is not a valid topic level")
        self.sim_running: dict[str, Optional[str]] = {}   # site -> running sim id (None: not running)
        self.lock = threading.Lock()
        self.connected = threading.Event()

        self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"idt4gdc-scheduler-{os.getpid()}")
        if MQTT_USERNAME:
            self.mqtt.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD or None)
        if MQTT_TLS:
            self.mqtt.tls_set(ca_certs=MQTT_CAFILE, cert_reqs=ssl.CERT_REQUIRED)
        self.mqtt.on_connect = self.on_connect
        self.mqtt.on_disconnect = lambda *a: self.connected.clear()
        self.mqtt.on_message = self.on_message
        self.mqtt.reconnect_delay_set(1, 30)

    # ── MQTT ──────────────────────────────────────────────────────────────────

    def on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            log.error(f"twin MQTT connection refused: {reason_code}")
            return
        log.info(f"twin MQTT connected to {MQTT_HOST}:{MQTT_PORT} as {MQTT_USERNAME}")
        for site in set(self.sites.values()):
            client.subscribe(f"{PREFIX}/{site}/sim", qos=1)
            client.subscribe(f"{PREFIX}/{site}/jobs/submit/ack", qos=1)
            client.subscribe(f"{PREFIX}/{site}/jobs/+", qos=1)
            client.subscribe(f"{PREFIX}/{site}/jobs/+/power", qos=0)
        self.connected.set()

    def on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload) if msg.payload else None
        except ValueError:
            return
        try:
            if msg.topic.endswith("/sim"):
                self.on_sim(msg.topic.split("/")[1], payload)
            elif msg.topic.endswith("/jobs/submit/ack"):
                self.on_ack(payload)
            else:
                parsed = parse_job_topic(msg.topic)
                if parsed and parsed[1].startswith(f"{JOB_PREFIX}-"):
                    (self.on_job_power if parsed[2] == "power" else self.on_job_state)(parsed[1], payload)
        except Exception:
            log.exception(f"twin message on {msg.topic} failed")

    def on_sim(self, site: str, sim: Optional[dict]):
        running = sim.get("sim_id") if sim and sim.get("state") == "running" else None
        with self.lock:
            previous = self.sim_running.get(site)
            self.sim_running[site] = running
        if previous and previous != running:
            # Jobs running when a sim ends get no finished state; the daily restart loses them.
            self.update("""UPDATE scheduled_jobs SET twin_state='lost', twin_ended_at=NOW(),
                               twin_error='the site''s live sim ended while the job ran'
                           WHERE twin_sim_id=%s AND twin_state IN ('pending', 'running')""", (previous,))

    def on_ack(self, ack: Optional[dict]):
        if not ack or not str(ack.get("job_id", "")).startswith(f"{JOB_PREFIX}-"):
            return
        if ack.get("accepted"):
            self.update("UPDATE scheduled_jobs SET twin_state='accepted' "
                        "WHERE twin_job_id=%s AND twin_state='dispatched'", (ack["job_id"],))
        else:
            self.update("UPDATE scheduled_jobs SET twin_state='rejected', twin_error=%s "
                        "WHERE twin_job_id=%s", (ack.get("error") or "rejected by the twin", ack["job_id"]))
            log.warning(f"twin rejected {ack['job_id']}: {ack.get('error')}")

    def on_job_state(self, job_id: str, job: Optional[dict]):
        if not job:          # retained state cleared: finished (sent separately) or its sim ended
            return
        state = TWIN_JOB_STATES.get(job.get("state"), "completed")
        if state == "running":
            sql = ("UPDATE scheduled_jobs SET twin_state='running', twin_sim_id=%s, "
                   "twin_started_at=COALESCE(twin_started_at, NOW()) "
                   "WHERE twin_job_id=%s AND twin_state IN ('dispatched', 'accepted', 'pending', 'lost')")
        elif state == "pending":
            sql = ("UPDATE scheduled_jobs SET twin_state='pending', twin_sim_id=%s "
                   "WHERE twin_job_id=%s AND twin_state IN ('dispatched', 'accepted', 'lost')")
        else:
            sql = ("UPDATE scheduled_jobs SET twin_state=CASE WHEN twin_state='cancelled' "
                   "THEN 'cancelled' ELSE 'completed' END, twin_sim_id=%s, twin_ended_at=NOW() "
                   "WHERE twin_job_id=%s AND twin_state NOT IN ('completed', 'rejected')")
        self.update(sql, (job.get("sim_id"), job_id))

    def on_job_power(self, job_id: str, power: Optional[dict]):
        if power and power.get("power_w") is not None:
            self.update("UPDATE scheduled_jobs SET twin_power_w=%s WHERE twin_job_id=%s",
                        (float(power["power_w"]), job_id))

    # ── DB ────────────────────────────────────────────────────────────────────

    def update(self, sql: str, params: tuple):
        conn = self.new_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params)
            conn.commit()
        finally:
            conn.close()

    # ── Dispatch ──────────────────────────────────────────────────────────────

    def dispatch_due(self, now: Optional[datetime] = None) -> int:
        """Submit every confirmed job whose start time has come. Returns how many were sent."""
        now = now or datetime.now(timezone.utc)
        sent = 0
        conn = self.new_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT sj.job_submission_id, sj.data_centre_name, sj.start_time, sj.end_time,
                           sj.twin_state, js.job_type, js.resource_count
                    FROM scheduled_jobs sj JOIN job_submissions js ON js.id = sj.job_submission_id
                    WHERE sj.status = 'confirmed' AND sj.start_time <= %s
                      AND (sj.twin_state IS NULL OR sj.twin_state = 'waiting')
                    ORDER BY sj.start_time
                    FOR UPDATE OF sj SKIP LOCKED
                """, (now,))
                for sid, dc_name, start, end, twin_state, job_type, count in cur.fetchall():
                    site = self.sites.get(dc_name)
                    job_id = twin_job_id(sid, start)
                    payload = submit_payload(job_id, job_type, count, end, now)
                    if site is None or payload is None:
                        cur.execute("UPDATE scheduled_jobs SET twin_state='missed', twin_error=%s "
                                    "WHERE job_submission_id=%s",
                                    ("no twin for this data centre" if site is None
                                     else "its planned end passed before it could be dispatched", sid))
                        continue
                    with self.lock:
                        sim_id = self.sim_running.get(site)
                    if not self.connected.is_set() or sim_id is None:
                        if twin_state is None:
                            cur.execute("UPDATE scheduled_jobs SET twin_state='waiting', twin_site=%s, "
                                        "twin_error=%s WHERE job_submission_id=%s",
                                        (site, "MQTT not connected" if not self.connected.is_set()
                                         else f"no live sim running for {site}", sid))
                        continue
                    info = self.mqtt.publish(f"{PREFIX}/{site}/jobs/submit", json.dumps(payload), qos=1)
                    if info.rc != 0:
                        log.warning(f"publishing {job_id} failed (rc {info.rc}); will retry")
                        continue
                    cur.execute("""UPDATE scheduled_jobs SET twin_state='dispatched', twin_site=%s,
                                       twin_job_id=%s, twin_sim_id=%s, twin_error=NULL,
                                       twin_dispatched_at=%s
                                   WHERE job_submission_id=%s""", (site, job_id, sim_id, now, sid))
                    log.info(f"dispatched {job_id} to {site}: {payload['nodes']} "
                             f"{'GPU' if payload['gpus'] else 'CPU'} nodes, {payload['runtime_s']} s")
                    sent += 1

                # Accepted but never seen in the sim, or never acked: nothing consumed it.
                cur.execute("""UPDATE scheduled_jobs SET twin_state='lost',
                                   twin_error=CASE twin_state WHEN 'dispatched' THEN 'no ack from the twin relay'
                                              ELSE 'the twin never reported it (no live sim consumed it?)' END
                               WHERE (twin_state='dispatched' AND twin_dispatched_at < %s - make_interval(secs => %s))
                                  OR (twin_state='accepted' AND twin_dispatched_at < %s - make_interval(secs => %s))""",
                            (now, ACK_TIMEOUT_S, now, START_TIMEOUT_S))
            conn.commit()
        finally:
            conn.close()
        return sent

    def cancel(self, twin_jobs: list[tuple[str, str]]):
        """Cancel (site, twin job id) pairs on the twins, e.g. jobs cleared from the queue."""
        for site, job_id in twin_jobs:
            self.mqtt.publish(f"{PREFIX}/{site}/jobs/cancel", json.dumps({"job_id": job_id}), qos=1)
            log.info(f"cancelled {job_id} on {site}")

    def loop(self):
        while True:
            try:
                self.dispatch_due()
            except Exception:
                log.exception("twin dispatch failed")
            time.sleep(INTERVAL_S)

    def start(self):
        conn = self.new_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(MIGRATION)
            conn.commit()
        finally:
            conn.close()
        self.mqtt.connect_async(MQTT_HOST, MQTT_PORT, keepalive=60)
        self.mqtt.loop_start()
        threading.Thread(target=self.loop, daemon=True, name="twin-dispatch").start()
        log.info(f"twin dispatch on: {self.sites}")
