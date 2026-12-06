"""IPMI sensör modeli (results_exporter/bmc.py): değerler var olan verilerle tutarlı mı."""
import math
import os
import sys

import pytest

# results_exporter'ın da bir server.py'si var: yol yalnızca içe aktarırken eklenir (twin_mqtt/server.py testleriyle çakışmasın)
_RE = os.path.join(os.path.dirname(__file__), "..", "results_exporter")
sys.path.insert(0, _RE)
os.environ.setdefault("NETBOX_URL", "http://netbox.invalid")   # modül yüklenirken NetBox'a gidilmez
import bmc  # noqa: E402
import thermal  # noqa: E402
sys.path.remove(_RE)

ON = {"name": "K1-U11", "state": "on", "w": 609.0, "rated": 1100.0, "psus": ["PSU1", "PSU2"], "reason": ""}


def by_name(r):
    return {s["name"]: s for s in r["sensors"]}


def test_power_matches_netbox_and_splits_over_psus():
    s = by_name(bmc.readings(ON, 1_700_000_000, (19.2, 30.1)))
    assert s["System Power"]["value"] == 609                      # Power sekmesi / IT yüküyle aynı
    assert s["PSU1 Input Power"]["value"] + s["PSU2 Input Power"]["value"] == 609   # toplam aynen tutar
    for n in ("PSU1", "PSU2"):
        v, a = s[f"{n} Input Voltage"]["value"], s[f"{n} Input Current"]["value"]
        assert abs(v - 400 / math.sqrt(3)) <= bmc.V_SWING + 0.5     # 400 V üç fazın faz gerilimi
        assert a == pytest.approx(s[f"{n} Input Power"]["value"] / v, abs=0.01)              # akım = güç / gerilim


def test_temperatures_are_the_thermal_models_and_fans_follow_its_airflow_rule():
    s = by_name(bmc.readings(ON, 0, (19.2, 30.1)))
    assert (s["Inlet Temp"]["value"], s["Exhaust Temp"]["value"]) == (19.2, 30.1)
    assert (s["Inlet Temp"]["warn"], s["Inlet Temp"]["crit"]) == (thermal.LIMIT_REC, thermal.LIMIT_ALLOW)
    f = 609 / 1100
    assert s["Fan Speed"]["value"] == round(100 * (thermal.FLOW_IDLE + (1 - thermal.FLOW_IDLE) * f))
    assert bmc.fan_percent(0, 1100) == 40 and bmc.fan_percent(1100, 1100) == 100


def test_thresholds_set_the_status():
    s = by_name(bmc.readings(ON, 0, (28.0, 40.0)))
    assert s["Inlet Temp"]["status"] == "warning"
    assert by_name(bmc.readings(ON, 0, (33.0, 45.0)))["Inlet Temp"]["status"] == "critical"


def test_voltage_moves_slowly_and_is_repeatable():
    a = by_name(bmc.readings(ON, 1000, (19, 30)))["PSU1 Input Voltage"]["value"]
    assert a == by_name(bmc.readings(ON, 1000, (19, 30)))["PSU1 Input Voltage"]["value"]
    vals = {by_name(bmc.readings(ON, t, (19, 30)))["PSU1 Input Voltage"]["value"] for t in range(0, 7200, 60)}
    assert len(vals) > 1                                            # değişir


def test_off_and_failed_have_no_readings_and_failed_logs_the_netbox_reason():
    off = by_name(bmc.readings({**ON, "state": "off"}, 0, None))
    assert off["Power State"]["value"] == "Off" and off["System Power"]["value"] is None
    assert off["Inlet Temp"]["status"] == "na"
    r = bmc.readings({**ON, "state": "fault", "reason": "MEM0001 · Multi-bit ECC, DIMM A3"}, 0, None)
    s = by_name(r)
    assert s["System Health"]["value"] == "Critical" and s["PSU1 Input Power"]["value"] is None
    assert r["events"] == [{"sensor": "System Health", "text": "MEM0001 · Multi-bit ECC, DIMM A3", "status": "critical"}]


def test_redundancy_from_connected_psus():
    assert by_name(bmc.readings({**ON, "psus": ["PSU1"]}, 0, (19, 30)))["PSU Redundancy"]["value"] == "Not redundant"
    assert by_name(bmc.readings(ON, 0, (19, 30)))["PSU Redundancy"]["value"] == "Full"
