"""Loads the recorded results of the partner's solar PV forecaster (config/integrations/partner_forecast.json, one
offline run of their model on their data) into the partner's PostgreSQL table `forecast_generation`, so their
Forecasting dashboard shows the forecasts without their PyTorch service.

Their dashboard looks at "now − 2 years" (NOW() - INTERVAL '2 years', time range now-736d .. now-728d),
and their service moves the source dates there: the last day of a panel's data lands on
today − 2 years + 1 day (forecaster/app.py, prepare_panel). The same rule is used here, and the rows are
moved again every day just after 00:00 UTC (their service's RUN_HOUR), so the window keeps matching.

Runs in the partner's simulator image (Python + psycopg2), compose service `partner-forecast-replay`
(profile `partner`); standard library only besides psycopg2, so it does not import this repo.

    python -I forecast_replay.py <record.json>            # load now, then every day
    python -I forecast_replay.py <record.json> --once     # load once
"""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

log = logging.getLogger("forecast_replay")

Row = tuple[datetime, int, float, float | None, float | None, float | None]


def anchor_date(today: date) -> date:
    """Where the last day of a panel's data is shown: today − 2 years + 1 day (their pd.DateOffset(years=2),
    which turns 29 February into 28 February)."""
    try:
        two_years_ago = today.replace(year=today.year - 2)
    except ValueError:
        two_years_ago = today.replace(year=today.year - 2, day=28)
    return two_years_ago + timedelta(days=1)


def shifted_rows(record: dict[str, Any], today: date) -> list[Row]:
    rows: list[Row] = []
    for ss_id, panel in record["panels"].items():
        offset = anchor_date(today) - date.fromisoformat(panel["data_max"])
        for ts, forecast, actual, cloud, shortwave in panel["rows"]:
            source = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            rows.append((source + offset, int(ss_id), forecast, actual, cloud, shortwave))
    return rows


def load(conn: Any, record: dict[str, Any], today: date) -> int:
    from psycopg2.extras import execute_values

    rows = shifted_rows(record, today)
    ss_ids = [int(s) for s in record["panels"]]
    with conn.cursor() as cur:
        # Yesterday's placement is replaced, so the dashboard's day count stays that of the record.
        cur.execute("DELETE FROM forecast_generation WHERE ss_id = ANY(%s)", (ss_ids,))
        execute_values(
            cur,
            "INSERT INTO forecast_generation (ts, ss_id, forecast_wh, actual_wh, cloud_cover, shortwave_radiation)"
            " VALUES %s",
            rows,
        )
    conn.commit()
    return len(rows)


def seconds_to_next_day(now: datetime) -> float:
    tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=30, microsecond=0)
    return (tomorrow - now).total_seconds()


def connect(url: str) -> Any:
    import psycopg2

    while True:
        try:
            return psycopg2.connect(url)
        except psycopg2.OperationalError:
            log.info("waiting for the database")
            time.sleep(3)


def main(argv: list[str]) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    record = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    url = os.environ["DATABASE_URL"]
    while True:
        today = datetime.now(timezone.utc).date()
        conn = connect(url)
        try:
            count = load(conn, record, today)
        finally:
            conn.close()
        log.info("loaded %d recorded forecast rows, last data day shown as %s", count, anchor_date(today))
        if "--once" in argv:
            return
        time.sleep(seconds_to_next_day(datetime.now(timezone.utc)))


if __name__ == "__main__":
    main(sys.argv[1:])
