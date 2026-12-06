"""
Carbon-aware job scheduler service.

Grid data fetch policy:
  - Carbon intensity (NESO) and electricity prices (Octopus Agile): fetched
    on every scheduled 30-min run, for the 24 h horizon from the current slot.
    Agile prices for the next day are published around 16:00 UK time; until
    then, slots without a price take the price at the same time a day earlier.
  - Job-submission triggers: re-solve only — no API calls, uses whatever
    grid data is already stored in the DB.

Confirmation: jobs starting within the next CONFIRMATION_SLOTS half-hour
slots are locked (status='confirmed') and not rescheduled on later runs.
"""
import contextvars
import copy
import json
import secrets
import logging
import math
import os
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import psycopg2
import psycopg2.extras
from fastapi import Body, Depends, FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel

import twin_dispatch
from model import schedule_jobs
from data.carbon_intensity import get_intensity_data
from data.energy_prices import get_tariff_rates

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://grafana:grafana@localhost:5432/opsdemo")
CONFIRMATION_SLOTS = int(os.getenv("CONFIRMATION_SLOTS", "2"))
SLOT_MINUTES = 30
TOTAL_SLOTS = 48  # 24-hour horizon

# The demonstration sites, matching idt4gdc-digital-twins' systems `reading`, `london` and
# `edinburgh` (exadigit/exadigit/raps/config/<system>.yaml, generated from the partner's
# Data Hall A by exadigit/scripts/sites_from_data_hall_a.py). available_cpus/available_gpus
# are node counts (not core/chip counts): CPU servers (R660/R760) and GPU nodes (DGX B200,
# 8 GPUs each).
#   postcode:   NESO regional carbon intensity; the same postcode as the site's twin
#               (E14 London, RG31 South England, EH14 South Scotland)
#   dno_region: Agile tariff region for prices (C London, H Southern, N South Scotland)
DATA_CENTRES = json.loads(os.getenv("DATA_CENTRES", json.dumps([
    {"name": "Reading",   "ss_id": 3625,  "postcode": "RG31", "dno_region": "H", "available_cpus": 2731, "available_gpus": 144},
    {"name": "London",    "ss_id": 22794, "postcode": "E14",  "dno_region": "C", "available_cpus": 1971, "available_gpus": 96},
    {"name": "Edinburgh", "ss_id": 27152, "postcode": "EH14", "dno_region": "N", "available_cpus": 908,  "available_gpus": 48},
])))

_trigger = threading.Event()
_dispatcher: Optional[twin_dispatch.TwinDispatcher] = None  # set when TWIN_MQTT_HOST is configured

DEMO_BATCH_PATH = Path(__file__).parent / "demo_job_batch.json"
try:
    _demo_batch_example = json.loads(DEMO_BATCH_PATH.read_text())
except FileNotFoundError:
    _demo_batch_example = []


# ── DB ────────────────────────────────────────────────────────────────────────

def wait_for_db() -> None:
    while True:
        try:
            psycopg2.connect(DATABASE_URL).close()
            log.info("Database connected")
            return
        except psycopg2.OperationalError:
            log.info("Waiting for database...")
            time.sleep(3)


def new_conn():
    return psycopg2.connect(DATABASE_URL)


# ── Time ──────────────────────────────────────────────────────────────────────

def horizon_start() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(minute=(now.minute // SLOT_MINUTES) * SLOT_MINUTES, second=0, microsecond=0)


# ── Grid data ─────────────────────────────────────────────────────────────────

def _fetch_ci(postcode: str, h: datetime) -> Optional[list[int]]:
    """NESO regional carbon intensity forecasts for the TOTAL_SLOTS half-hours from h, each in the
    slot of its own start time. NESO's window starts at the period *ending* at the time asked for
    (asked for 13:00, its first entry is 12:30-13:00), so it is keyed by each entry's `from`, not
    by position. A slot NESO doesn't cover takes the previous slot's value. None if the fetch fails."""
    try:
        resp = get_intensity_data(h.strftime('%Y-%m-%dT%H:%MZ'), postcode)
        by_slot = {datetime.strptime(e['from'], '%Y-%m-%dT%H:%MZ').replace(tzinfo=timezone.utc):
                   int(e['intensity']['forecast']) for e in resp['data']['data']}
    except Exception as exc:
        log.warning("CI fetch failed for %s: %s", postcode, exc)
        return None
    if not by_slot:
        log.warning("No carbon intensity returned for %s", postcode)
        return None
    slots, last = [], None
    for i in range(TOTAL_SLOTS):
        t = h + timedelta(minutes=i * SLOT_MINUTES)
        v = by_slot.get(t, last)
        if v is None:       # nothing at or before h: the first value NESO gave
            v = min(by_slot.items())[1]
        slots.append(v)
        last = v
    return slots


def _fetch_price(dno_region: str, h: datetime) -> Optional[list[int]]:
    """Agile prices for the TOTAL_SLOTS half-hours from h, each in the slot of its own start time.
    Slots not yet published take the price at the same time a day earlier (Agile follows a strong
    daily pattern), else the last known price. None if the fetch fails."""
    try:
        df = get_tariff_rates(dno_region, h - timedelta(days=1), h + timedelta(minutes=TOTAL_SLOTS * SLOT_MINUTES))
    except Exception as exc:
        log.warning("Price fetch failed for region %s: %s", dno_region, exc)
        return None
    rates = {row['from'].to_pydatetime(): float(row['price_p_per_kwh']) for _, row in df.iterrows()}
    if not rates:
        log.warning("No Agile prices returned for region %s", dno_region)
        return None
    prices, filled, last = [], 0, None
    for i in range(TOTAL_SLOTS):
        t = h + timedelta(minutes=i * SLOT_MINUTES)
        p = rates.get(t)
        if p is None:
            filled += 1
            p = rates.get(t - timedelta(days=1), last)
        if p is None:   # no earlier price at all: the first published one
            p = min(rates.items())[1]
        prices.append(round(p))
        last = p
    if filled:
        log.info("Agile %s: %d of %d slots not published yet, using the previous day's prices",
                 dno_region, filled, TOTAL_SLOTS)
    return prices


def _load_prices_from_db(conn, h: datetime, dc_name: str) -> list[int]:
    """Load stored half-hourly prices for a DC starting from horizon h."""
    with conn.cursor() as cur:
        cur.execute("""
            SELECT electricity_price_p FROM grid_forecasts
            WHERE data_centre = %s AND ts >= %s
            ORDER BY ts LIMIT %s
        """, (dc_name, h, TOTAL_SLOTS))
        prices = [int(row[0]) for row in cur.fetchall()]
    return (prices + [15] * TOTAL_SLOTS)[:TOTAL_SLOTS]


def _load_ci_from_db(conn, h: datetime, dc_name: str) -> list[int]:
    """Stored half-hourly carbon intensity for a DC from horizon h (200 g/kWh where none)."""
    with conn.cursor() as cur:
        cur.execute("""
            SELECT carbon_intensity_g_per_kwh FROM grid_forecasts
            WHERE data_centre = %s AND ts >= %s
            ORDER BY ts LIMIT %s
        """, (dc_name, h, TOTAL_SLOTS))
        ci = [int(row[0]) for row in cur.fetchall()]
    return (ci + [200] * TOTAL_SLOTS)[:TOTAL_SLOTS]


def _load_grid_from_db(conn, h: datetime) -> Optional[list[dict]]:
    """Load all grid forecast data from DB for the solver, starting at h."""
    dc_data: dict[str, dict] = {}
    with conn.cursor() as cur:
        cur.execute("""
            SELECT data_centre, carbon_intensity_g_per_kwh, electricity_price_p
            FROM grid_forecasts WHERE ts >= %s ORDER BY data_centre, ts
        """, (h,))
        for dc_name, ci, price in cur.fetchall():
            if dc_name not in dc_data:
                dc_data[dc_name] = {'ci': [], 'price': []}
            dc_data[dc_name]['ci'].append(int(ci))
            dc_data[dc_name]['price'].append(int(price))

    if not dc_data:
        return None

    dcs = []
    for cfg in DATA_CENTRES:
        data = dc_data.get(cfg['name'], {'ci': [], 'price': []})
        dcs.append({
            **cfg,
            'forecasted_ci':    (data['ci']    + [200] * TOTAL_SLOTS)[:TOTAL_SLOTS],
            'forecasted_price': (data['price'] + [15]  * TOTAL_SLOTS)[:TOTAL_SLOTS],
        })
    return dcs


def _store_grid(conn, dcs: list, h: datetime) -> None:
    rows = [
        (h + timedelta(minutes=i * SLOT_MINUTES), dc['name'],
         dc['forecasted_ci'][i], dc['forecasted_price'][i])
        for dc in dcs
        for i in range(TOTAL_SLOTS)
    ]
    with conn.cursor() as cur:
        psycopg2.extras.execute_values(cur, """
            INSERT INTO grid_forecasts (ts, data_centre, carbon_intensity_g_per_kwh, electricity_price_p)
            VALUES %s
            ON CONFLICT (ts, data_centre) DO UPDATE SET
                carbon_intensity_g_per_kwh = EXCLUDED.carbon_intensity_g_per_kwh,
                electricity_price_p        = EXCLUDED.electricity_price_p
        """, rows)
    conn.commit()


# ── Job loading ───────────────────────────────────────────────────────────────

def _load_jobs(conn, dcs: list, h: datetime) -> tuple[list[dict], list[dict]]:
    """Returns (jobs to solve, running jobs). Jobs to solve are confirmed jobs that haven't started
    (pinned to their slot) plus pending/scheduled ones. Running jobs are confirmed jobs that
    started before the current slot and haven't ended: they aren't re-solved, but their nodes are
    reserved for the rest of their run (_reserve).

    Only this scheduler's own jobs are counted: it is meant to own each site's whole load. When it
    dispatches to the digital twins, their background load is switched off (see README)."""
    dc_names = [dc['name'] for dc in dcs]
    now = datetime.now(timezone.utc)
    jobs, running = [], []

    with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
        # Confirmed jobs — pinned to their existing DC + slot
        cur.execute("""
            SELECT sj.job_submission_id AS id, sj.start_time, sj.end_time,
                   sj.data_centre_name, sj.duration_slots,
                   js.job_type, js.resource_count, js.priority, js.carbon_weight, js.cost_weight
            FROM scheduled_jobs sj
            JOIN job_submissions js ON js.id = sj.job_submission_id
            WHERE sj.status = 'confirmed'
        """)
        for row in cur.fetchall():
            end_t = row['end_time']
            if end_t.tzinfo is None:
                end_t = end_t.replace(tzinfo=timezone.utc)
            if end_t <= now:
                with conn.cursor() as c2:
                    c2.execute("UPDATE scheduled_jobs SET status='completed' WHERE job_submission_id=%s", (row['id'],))
                    c2.execute("UPDATE job_submissions SET status='completed' WHERE id=%s", (row['id'],))
                conn.commit()
                continue

            st = row['start_time']
            if st.tzinfo is None:
                st = st.replace(tzinfo=timezone.utc)
            slot = round((st - h).total_seconds() / (SLOT_MINUTES * 60))
            if slot < 0:
                running.append({'data_centre': row['data_centre_name'], 'mode': row['job_type'],
                                'resource_count': int(row['resource_count']), 'end_time': end_t})
                continue
            if slot >= TOTAL_SLOTS:
                continue
            dc_idx = dc_names.index(row['data_centre_name']) if row['data_centre_name'] in dc_names else None
            if dc_idx is None:
                continue

            dur = row['duration_slots']
            jobs.append({
                'id': row['id'], 'duration_slots': dur,
                'solver_spec': {
                    'mode': row['job_type'],
                    'int_cycles':     dur if row['job_type'] == 'CPU' else 1,
                    'float_cycles':   dur if row['job_type'] == 'GPU' else 1,
                    'resource_count': int(row['resource_count']),
                    'priority':       int(row['priority']),
                    'carbon_weight':  int(row['carbon_weight']),
                    'cost_weight':    int(row['cost_weight']),
                    'data_centre':    dc_idx,
                    'start_time':     slot,
                }
            })

        # Pending + unconfirmed scheduled — free to be (re)assigned
        cur.execute("""
            SELECT id, job_type, duration_slots, resource_count, priority,
                   carbon_weight, cost_weight, window_start, window_end
            FROM job_submissions
            WHERE status IN ('pending', 'scheduled')
        """)
        for row in cur.fetchall():
            dur = row['duration_slots']
            spec = {
                'mode': row['job_type'],
                'int_cycles':     dur if row['job_type'] == 'CPU' else 1,
                'float_cycles':   dur if row['job_type'] == 'GPU' else 1,
                'resource_count': int(row['resource_count']),
                'priority':       int(row['priority']),
                'carbon_weight':  int(row['carbon_weight']),
                'cost_weight':    int(row['cost_weight']),
            }
            for key, col in (('window_start', 'window_start'), ('window_end', 'window_end')):
                val = row[col]
                if val is not None:
                    if val.tzinfo is None:
                        val = val.replace(tzinfo=timezone.utc)
                    s = round((val - h).total_seconds() / (SLOT_MINUTES * 60))
                    if 0 <= s < TOTAL_SLOTS:
                        spec[key] = s
            jobs.append({'id': row['id'], 'duration_slots': dur, 'solver_spec': spec})

    return jobs, running


def _slots_until(end: datetime, h: datetime) -> int:
    """How many slots from horizon start `h` a job ending at `end` still occupies (part slots count)."""
    if end <= h:
        return 0
    return min(TOTAL_SLOTS, math.ceil((end - h).total_seconds() / (SLOT_MINUTES * 60)))


def _reserve(dcs: list, h: datetime, running: list[dict]) -> None:
    """Sets each DC's `reserved_cpus` / `reserved_gpus` (nodes per slot) for the solver: the nodes
    of this scheduler's running jobs, until their planned end."""
    res = {dc['name']: {'CPU': [0] * TOTAL_SLOTS, 'GPU': [0] * TOTAL_SLOTS} for dc in dcs}
    for job in running:
        if job['data_centre'] in res:
            pool = res[job['data_centre']][job['mode']]
            for i in range(_slots_until(job['end_time'], h)):
                pool[i] += job['resource_count']
    for dc in dcs:
        dc['reserved_cpus'], dc['reserved_gpus'] = res[dc['name']]['CPU'], res[dc['name']]['GPU']
        if any(j['data_centre'] == dc['name'] for j in running):
            log.info("Reserved now at %s for running jobs: %d CPU, %d GPU nodes",
                     dc['name'], dc['reserved_cpus'][0], dc['reserved_gpus'][0])


# ── Core scheduler ────────────────────────────────────────────────────────────

def run_scheduler_once(fetch_grid: bool = True) -> None:
    h = horizon_start()

    conn = new_conn()
    try:
        if fetch_grid:
            log.info("Scheduler run — horizon %s", h.isoformat())
            dcs = []
            for cfg in DATA_CENTRES:
                prices = _fetch_price(cfg['dno_region'], h)
                if prices is None:      # fetch failed: keep what was stored last time
                    prices = _load_prices_from_db(conn, h, cfg['name'])
                ci = _fetch_ci(cfg['postcode'], h)
                if ci is None:          # fetch failed: keep what was stored last time
                    ci = _load_ci_from_db(conn, h, cfg['name'])
                dcs.append({
                    **cfg,
                    'forecasted_ci':    ci,
                    'forecasted_price': prices,
                })
            _store_grid(conn, dcs, h)
        else:
            log.info("Re-solving from cached grid data — horizon %s", h.isoformat())
            dcs = _load_grid_from_db(conn, h)
            if dcs is None:
                log.warning("No grid data in DB — skipping solve")
                return

        jobs, running = _load_jobs(conn, dcs, h)
        if not jobs:
            log.info("No jobs in queue")
            return

        _reserve(dcs, h, running)
        log.info("Solving for %d jobs...", len(jobs))
        results = schedule_jobs(dcs, [j['solver_spec'] for j in jobs])
        if results is None:
            log.warning("Solver returned no feasible solution")
            return

        with conn.cursor() as cur:
            for idx, (d, start_slot, _, ci_sum, _, cost_sum, _priority, _mode) in enumerate(results):
                job = jobs[idx]
                start_time = h + timedelta(minutes=start_slot * SLOT_MINUTES)
                end_time   = start_time + timedelta(minutes=job['duration_slots'] * SLOT_MINUTES)
                status     = 'confirmed' if start_slot < CONFIRMATION_SLOTS else 'scheduled'

                cur.execute("""
                    INSERT INTO scheduled_jobs
                        (job_submission_id, scheduled_at, data_centre_name, start_slot,
                         start_time, end_time, duration_slots, carbon_total_g, cost_total_p, status)
                    VALUES (%s, NOW(), %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (job_submission_id) DO UPDATE SET
                        scheduled_at     = EXCLUDED.scheduled_at,
                        data_centre_name = EXCLUDED.data_centre_name,
                        start_slot       = EXCLUDED.start_slot,
                        start_time       = EXCLUDED.start_time,
                        end_time         = EXCLUDED.end_time,
                        duration_slots   = EXCLUDED.duration_slots,
                        carbon_total_g   = EXCLUDED.carbon_total_g,
                        cost_total_p     = EXCLUDED.cost_total_p,
                        status           = EXCLUDED.status
                """, (job['id'], dcs[d]['name'], start_slot, start_time,
                      end_time, job['duration_slots'], ci_sum, float(cost_sum), status))

                cur.execute("UPDATE job_submissions SET status=%s WHERE id=%s", (status, job['id']))

        conn.commit()
        log.info("Scheduled %d jobs", len(results))

    finally:
        conn.close()


def scheduler_loop() -> None:
    while True:
        try:
            run_scheduler_once(fetch_grid=True)
        except Exception:
            log.exception("Scheduler run failed")

        now = datetime.now(timezone.utc)
        next_slot = horizon_start() + timedelta(minutes=SLOT_MINUTES)
        wait = max(10.0, (next_slot - now).total_seconds())
        log.info("Next scheduled grid refresh in %.0fs", wait)

        if _trigger.wait(timeout=wait):
            _trigger.clear()
            log.info("New job submitted — re-solving without grid refresh")
            try:
                run_scheduler_once(fetch_grid=False)
            except Exception:
                log.exception("Triggered solve failed")


# ── FastAPI ───────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _dispatcher
    wait_for_db()
    if not SCHEDULER_API_KEY:
        log.warning("SCHEDULER_API_KEY not set: anyone who can reach the API can submit and clear jobs")
    conn = new_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(twin_dispatch.MIGRATION)   # twin_* columns, for databases created before them
        conn.commit()
    finally:
        conn.close()
    threading.Thread(target=scheduler_loop, daemon=True).start()
    if twin_dispatch.enabled():
        _dispatcher = twin_dispatch.TwinDispatcher(new_conn, DATA_CENTRES)
        _dispatcher.start()
    else:
        log.info("Twin dispatch off (TWIN_MQTT_HOST not set)")
    yield


# root_path_in_servers=False: the server URL is set per request (behind a proxy or not) in
# custom_openapi below, instead of FastAPI remembering the first prefix it saw for everyone.
app = FastAPI(title="iDT4GDC Scheduler", version="1.0", lifespan=lifespan, root_path_in_servers=False)


# ── Serving behind a reverse proxy, and the API key ──────────────────────────
#
# A proxy that serves the API under a path (e.g. /scheduler/ -> scheduler:8080/) sends that
# path in X-Forwarded-Prefix; it becomes the ASGI root_path, so /docs loads the right
# openapi.json and Swagger's "Try it out" calls go through the proxy. Direct access is unchanged.

_prefix: contextvars.ContextVar[str] = contextvars.ContextVar("prefix", default="")


class ForwardedPrefixMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            for name, value in scope.get("headers", ()):
                if name == b"x-forwarded-prefix":
                    prefix = "/" + value.decode("latin-1").strip().strip("/")
                    if prefix != "/":
                        scope = dict(scope, root_path=prefix)
                        _prefix.set(prefix)
                    break
        await self.app(scope, receive, send)


app.add_middleware(ForwardedPrefixMiddleware)

# SCHEDULER_API_KEY: when set, the endpoints that change anything (submitting and clearing jobs)
# need it in an X-API-Key header; reads stay open. Set it wherever the API is reachable by others:
# with twin dispatch on, submitted jobs also run on the digital twins.
SCHEDULER_API_KEY = os.getenv("SCHEDULER_API_KEY", "")
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False,
                               description="Needed for submitting and clearing jobs when SCHEDULER_API_KEY is set")


def require_api_key(key: Optional[str] = Security(_api_key_header)) -> None:
    if SCHEDULER_API_KEY and not (key and secrets.compare_digest(key, SCHEDULER_API_KEY)):
        raise HTTPException(401, "missing or wrong X-API-Key")


class JobRequest(BaseModel):
    label: Optional[str] = None
    job_type: str = "CPU"
    duration_slots: int = 4
    resource_count: int = 1
    priority: int = 5
    carbon_weight: float = 1.0
    cost_weight: float = 1.0
    window_start: Optional[datetime] = None
    window_end: Optional[datetime] = None


def _validate_job(req: JobRequest) -> None:
    if req.job_type not in ("CPU", "GPU"):
        raise HTTPException(400, "job_type must be 'CPU' or 'GPU'")
    if not (1 <= req.duration_slots <= TOTAL_SLOTS):
        raise HTTPException(400, f"duration_slots must be 1–{TOTAL_SLOTS}")
    if req.resource_count < 1:
        raise HTTPException(400, "resource_count must be >= 1")


def _insert_job(cur, req: JobRequest) -> dict:
    cur.execute("""
        INSERT INTO job_submissions
            (label, job_type, duration_slots, resource_count, priority, carbon_weight, cost_weight, window_start, window_end)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id, label, submitted_at, status
    """, (req.label, req.job_type, req.duration_slots, req.resource_count, req.priority,
          req.carbon_weight, req.cost_weight, req.window_start, req.window_end))
    row = cur.fetchone()
    return {"id": row[0], "label": row[1], "submitted_at": row[2].isoformat(), "status": row[3]}


@app.post("/api/jobs", status_code=201, dependencies=[Depends(require_api_key)])
def submit_job(req: JobRequest):
    _validate_job(req)

    conn = new_conn()
    try:
        with conn.cursor() as cur:
            result = _insert_job(cur, req)
        conn.commit()
    finally:
        conn.close()

    _trigger.set()
    return result


@app.post("/api/jobs/batch", status_code=201, dependencies=[Depends(require_api_key)])
def submit_jobs_batch(
    reqs: list[JobRequest] = Body(
        ...,
        openapi_examples={
            "demo_job_batch": {
                "summary": "Demo job batch (scheduler/demo_job_batch.json)",
                "description": "16 jobs spanning carbon-only, cost-only, balanced, and priority-driven "
                                "weight combinations, for demoing carbon-aware placement across the horizon.",
                "value": _demo_batch_example,
            }
        },
    ),
):
    """Submit multiple jobs in one call. Inserts are atomic (all-or-nothing) and
    trigger a single re-solve for the whole batch, rather than one per job."""
    if not reqs:
        raise HTTPException(400, "request body must be a non-empty list of jobs")
    for req in reqs:
        _validate_job(req)

    conn = new_conn()
    try:
        with conn.cursor() as cur:
            results = [_insert_job(cur, req) for req in reqs]
        conn.commit()
    finally:
        conn.close()

    _trigger.set()
    return results


@app.get("/api/jobs")
def list_jobs():
    conn = new_conn()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT id, label, job_type, duration_slots, priority, carbon_weight, cost_weight,
                       submitted_at, window_start, window_end, status
                FROM job_submissions ORDER BY submitted_at DESC LIMIT 100
            """)
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


VALID_JOB_STATUSES = ("pending", "scheduled", "confirmed", "completed", "cancelled")


@app.delete("/api/jobs", dependencies=[Depends(require_api_key)])
def clear_jobs(status: Optional[str] = None):
    """Clear job submissions (and their scheduled placements, if any) -- for
    resetting the demo queue. With no `status` query param, clears everything.
    Jobs already sent to a digital twin and not finished there are cancelled on it."""
    if status is not None and status not in VALID_JOB_STATUSES:
        raise HTTPException(400, f"status must be one of {VALID_JOB_STATUSES}")

    conn = new_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT sj.twin_site, sj.twin_job_id FROM scheduled_jobs sj
                JOIN job_submissions js ON js.id = sj.job_submission_id
                WHERE sj.twin_state IN %s AND (%s IS NULL OR js.status = %s)
            """, (twin_dispatch.ACTIVE, status, status))
            on_twin = [tuple(r) for r in cur.fetchall()]
            if status is None:
                cur.execute("DELETE FROM scheduled_jobs")
                cur.execute("DELETE FROM job_submissions")
            else:
                cur.execute("""
                    DELETE FROM scheduled_jobs
                    WHERE job_submission_id IN (SELECT id FROM job_submissions WHERE status = %s)
                """, (status,))
                cur.execute("DELETE FROM job_submissions WHERE status = %s", (status,))
            deleted = cur.rowcount
        conn.commit()
    finally:
        conn.close()

    if on_twin and _dispatcher is not None:
        _dispatcher.cancel(on_twin)
    return {"deleted": deleted, "cancelled_on_twin": len(on_twin) if _dispatcher is not None else 0}


@app.get("/api/schedule")
def get_schedule():
    conn = new_conn()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT sj.job_submission_id AS id, js.label, js.job_type, sj.data_centre_name,
                       sj.start_time, sj.end_time, sj.duration_slots,
                       sj.carbon_total_g, sj.cost_total_p, sj.status, sj.scheduled_at,
                       sj.twin_site, sj.twin_job_id, sj.twin_state, sj.twin_error, sj.twin_sim_id,
                       sj.twin_dispatched_at, sj.twin_started_at, sj.twin_ended_at, sj.twin_power_w
                FROM scheduled_jobs sj
                JOIN job_submissions js ON js.id = sj.job_submission_id
                ORDER BY sj.start_time
            """)
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


@app.get("/api/grid")
def get_grid():
    conn = new_conn()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT ts, data_centre, carbon_intensity_g_per_kwh, electricity_price_p
                FROM grid_forecasts
                WHERE ts >= NOW() - INTERVAL '30 minutes'
                ORDER BY ts, data_centre
            """)
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


@app.get("/api/health")
def health():
    out = {"status": "ok", "twin_dispatch": _dispatcher is not None}
    if _dispatcher is not None:
        out["twin_mqtt_connected"] = _dispatcher.connected.is_set()
        with _dispatcher.lock:
            out["twin_sims"] = dict(_dispatcher.sim_running)

    return out


# Two demo-batch jobs get a schedulable window in the Swagger example, expressed
# as hours-from-now rather than a fixed date so the example stays usable no
# matter when /docs happens to be opened. app.openapi is left uncached (no
# assignment to app.openapi_schema) so this recomputes on every /openapi.json
# fetch -- i.e. every time the docs page is loaded, not just once at startup.
_EXAMPLE_WINDOWS_HOURS_FROM_NOW = {
    "Urgent CPU job — must start ASAP": (0, 1),
    "Overnight CPU batch — carbon-lean": (8, 16),
    "Overnight GPU batch — cost-lean": (10, 18),
}


def custom_openapi():
    prefix = _prefix.get()
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes,
                         servers=[{"url": prefix}] if prefix else None)
    try:
        examples = schema["paths"]["/api/jobs/batch"]["post"]["requestBody"]["content"] \
            ["application/json"]["examples"]
        example = copy.deepcopy(examples["demo_job_batch"]["value"])
    except KeyError:
        return schema

    now = datetime.now(timezone.utc)
    for job in example:
        offsets = _EXAMPLE_WINDOWS_HOURS_FROM_NOW.get(job.get("label"))
        if offsets:
            start_h, end_h = offsets
            job["window_start"] = (now + timedelta(hours=start_h)).isoformat()
            job["window_end"] = (now + timedelta(hours=end_h)).isoformat()
    examples["demo_job_batch"]["value"] = example
    return schema


app.openapi = custom_openapi