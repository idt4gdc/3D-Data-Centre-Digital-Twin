"""Ortağın tahmincisinin kayıtlı sonuçları (partner/partner_forecast.json → partner/forecast_replay.py → tablo
forecast_generation): Forecasting panosunun baktığı yere, kendi tarih kuralıyla yerleşir.
Kaynak: twin-grafana-export/tests/test_partner_forecast.py (yollar ve compose kontrolü bu depoya uyarlandı)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import pytest
import yaml

from conftest import ROOT
from forecast_replay import anchor_date, seconds_to_next_day, shifted_rows

RECORD = json.loads((ROOT / "partner" / "partner_forecast.json").read_text(encoding="utf-8"))


def test_the_record_holds_their_three_panels_and_eight_forecast_days() -> None:
    assert RECORD["schema"] == "bitnet-partner-forecast/1"
    assert set(RECORD["panels"]) == {"3625", "22794", "27152"}  # their compose SS_IDS
    for panel in RECORD["panels"].values():
        assert len(panel["forecast_dates"]) == RECORD["backfill_days"] + 1 == 8
        assert panel["forecast_dates"][-1] == panel["data_max"]
        rows = panel["rows"]
        assert len(rows) == 8 * 48  # half-hourly, 24 h ahead per forecast day
        stamps = [datetime.strptime(r[0], "%Y-%m-%dT%H:%M:%SZ") for r in rows]
        assert all(b - a == timedelta(minutes=30) for a, b in zip(stamps, stamps[1:]))
        # Their rule: the last forecast day (padded data) carries no actuals; every earlier slot does.
        last_day = date.fromisoformat(panel["data_max"])
        for stamp, row in zip(stamps, rows):
            in_last = stamp > datetime.combine(last_day, datetime.min.time())
            assert (row[2] is None) == in_last
            assert row[1] is not None


def test_anchor_follows_their_two_years_plus_one_day() -> None:
    assert anchor_date(date(2026, 11, 17)) == date(2024, 11, 18)
    assert anchor_date(date(2028, 2, 29)) == date(2026, 3, 1)  # pd.DateOffset(years=2): 29 Feb → 28 Feb


@pytest.mark.parametrize("today", [date(2026, 11, 17), date(2027, 1, 1), date(2028, 2, 29)])
def test_the_dashboard_window_always_has_forecasts(today: date) -> None:
    rows = shifted_rows(RECORD, today)
    assert len(rows) == 3 * 8 * 48
    two_years_ago = anchor_date(today) - timedelta(days=1)
    for ss_id in (3625, 22794, 27152):
        own = [r for r in rows if r[1] == ss_id]
        # "Peak Daily Forecast": the date of NOW() - 2 years has a full day of forecasts with actuals.
        day = [r for r in own if r[0].date() == two_years_ago]
        assert len(day) == 48 and all(r[3] is not None for r in day)
        # Their time range now-736d .. now-728d: the eight days end on the day after the anchor day.
        anchor = anchor_date(today)
        assert min(r[0] for r in own) == datetime.combine(anchor - timedelta(days=7), datetime.min.time(),
                                                          timezone.utc) + timedelta(minutes=30)
        assert max(r[0] for r in own) == datetime.combine(anchor + timedelta(days=1), datetime.min.time(),
                                                          timezone.utc)


def test_values_are_moved_not_changed() -> None:
    rows = shifted_rows(RECORD, date(2026, 11, 17))
    source = [(int(s), *r[1:]) for s, p in RECORD["panels"].items() for r in p["rows"]]
    assert [(r[1], *r[2:]) for r in rows] == source
    assert all(r[0].tzinfo is timezone.utc and r[0].minute in (0, 30) for r in rows)


def test_reload_waits_until_just_after_midnight_utc() -> None:
    now = datetime(2026, 11, 17, 23, 0, tzinfo=timezone.utc)
    assert seconds_to_next_day(now) == 3600 + 30


def test_compose_runs_the_replay_with_the_recorded_file() -> None:
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    replay = services["partner-forecast-replay"]
    assert replay["command"] == ["python", "-I", "/app/forecast_replay.py", "/app/partner_forecast.json"]
    assert "./partner/forecast_replay.py:/app/forecast_replay.py:ro" in replay["volumes"]
    assert "./partner/partner_forecast.json:/app/partner_forecast.json:ro" in replay["volumes"]
    assert "partner-forecaster" not in services  # their PyTorch service is not run here
