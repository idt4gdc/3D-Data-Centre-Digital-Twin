"""Ortağın canlı ikizleri (MQTT): mesajları (entegrasyon kılavuzundaki gibi) salonun tamamına dönüşür (üç salon da
sunucusuz kabin olarak); eski simülasyonların mesajları atılır. twin_mqtt/server.py bu
durumu /locations/<id>/state ve /metrics olarak verir.

Kaynak: twin-grafana-export/tests/test_exadigit.py. Bizde olmayan kod için olan durumlar çıkarıldı: iş gönderme,
ikize bağlanma/kopma (Locations.connect), mosquitto yerine geçen yapı, kabin yerleşimi (twin_placement; bizde
hall.js'te). Onların yerine server.py'nin state_of / metrics_text / broker işlevleri test edilir."""

from __future__ import annotations

import json
import time

import pytest

import server
from exadigit import GPM_TO_LPM, NODES_PER_RACK, RACKS_PER_CDU, MqttTwin, TwinState, load_hall

SIM = "london-20261103T030020-20261104T030000"
P = "idt4gdc/london/"


def msg(twin: TwinState, path: str, sim_id: str = SIM, **payload) -> None:
    twin.feed(P + path, json.dumps({"sim_id": sim_id, "timestamp": "2026-11-03T13:20:31Z", **payload}))


def fed() -> TwinState:
    s = TwinState("london")
    msg(s, "sim", system="london", state="running")
    # The guide's example power message.
    msg(s, "power", it_power_kw=1739.4, cdus=17, max_return_temp_c=38.85, supply_temp_c=23.85)
    msg(s, "cdu/1", cdu=1, power_kw=120.0, loss_kw=1.8, supply_temp_c=23.85, return_temp_c=36.2, flow_gpm=100.0, pump_kw=0.8)
    msg(s, "cdu/2", cdu=2, power_kw=90.0, loss_kw=1.4, supply_temp_c=23.85, return_temp_c=33.0, flow_gpm=90.0, pump_kw=0.7)
    msg(s, "system", jobs_running=2, jobs_pending=0, jobs_completed=5, energy_mwh=10.0, carbon_t=4.0, cost=1200, p_flops=3.1)
    # A job on nodes 0-3 (rack 1) and 16-17 (rack 2); a baseline job on CDU 2's racks.
    msg(s, "jobs/a", job_id="a", state="RUNNING", node_count=6, nodes=[0, 1, 2, 3, 16, 17], time_submission="2026-11-03T13:19:00Z")
    msg(s, "jobs/a/power", job_id="a", power_w=6000.0)
    msg(s, "jobs/bg-1", job_id="bg-1", state="RUNNING", node_count=2, nodes=["node192", "node193"])
    msg(s, "jobs/bg-1/power", job_id="bg-1", power_w=1000.0)
    return s


def test_no_site_has_a_server_list():
    # Ortak sunucu listesi göndermiyor; kendi NetBox'ımızdan sunucu eklenmez (kullanıcı, 2026-12-03)
    assert all(load_hall(s) is None for s in ("london", "reading", "edinburgh", "data_hall_a"))


def test_london_racks_are_cabinets_without_servers():
    snap = fed().snapshot("london", "London", gpu_cdus=4)
    assert len(snap.racks) == 204 and not any(r.devices for r in snap.racks)  # every CDU's racks, no servers
    first, second = snap.racks[0], snap.racks[1]
    assert first.power_kw == pytest.approx(4.0) and second.power_kw == pytest.approx(2.0)  # 1 kW per node of job a
    assert snap.racks[12].power_kw == pytest.approx(1.0)  # nodes 192-193: CDU 2's first rack
    assert snap.racks[0].name.startswith("CDU 1 · Compute") and snap.racks[-1].name.startswith("CDU 17 · GPU")
    assert snap.facility.it_power_kw == 1739.4 and snap.facility.cooling_power_kw == pytest.approx(1.5)


def test_rack_power_comes_from_their_racks_topic():
    s = fed()
    msg(s, "racks/cdu02", cdu="cdu02", racks=[{"rack": 12, "first_node": "node0192", "last_node": "node0207",
                                               "power_kw": 12.1, "loss_kw": 0.9}])
    snap = s.snapshot("london", "London")
    assert snap.racks[12].power_kw == 12.1  # as sent (idle servers included), not the jobs' sum
    assert snap.racks[0].power_kw == pytest.approx(4.0)  # no rack message yet: its jobs


def test_without_a_server_list_the_racks_are_cabinets():
    s = TwinState("reading")
    s.feed("idt4gdc/reading/power", json.dumps({"sim_id": "r", "it_power_kw": 2175.0, "cdus": 24}))
    s.feed("idt4gdc/reading/racks/cdu24", json.dumps({"sim_id": "r", "racks": [{"rack": 287, "power_kw": 8.6}]}))
    snap = s.snapshot("reading", "Reading", gpu_cdus=6)
    assert len(snap.racks) == 288 and not any(r.devices for r in snap.racks)
    assert snap.racks[0].id == "C01-01" and snap.racks[215].id == "C18-12" and snap.racks[216].id == "G19-01"
    assert snap.racks[287].power_kw == 8.6 and snap.racks[0].power_kw == 0


def test_the_hall_and_cdu_figures_are_as_sent_flow_in_litres():
    s = fed()
    summary = s.summary(1)
    assert summary["it_power_kw"] == 1739.4 and summary["max_return_temp_c"] == 38.85
    assert summary["cdu_flow_lpm"] == pytest.approx(100 * GPM_TO_LPM)
    assert summary["jobs_running"] == 2 and summary["cdu_numbers"] == [1, 2]
    assert [j["job_id"] for j in summary["demo_jobs"]] == ["a"]  # baseline jobs (bg-...) are not listed


def test_a_new_simulation_drops_the_old_ones_messages():
    s = fed()
    msg(s, "jobs/old", sim_id="london-older", job_id="old", state="RUNNING", nodes=[5])
    assert "old" not in s.jobs  # a retained message of a finished simulation
    msg(s, "sim", sim_id="london-next", system="london", state="running")
    assert s.sim_id == "london-next" and not s.jobs and not s.power
    assert s.snapshot("london", "x") is None  # nothing until the new simulation's power arrives


def test_finished_jobs_stop_drawing_and_bad_messages_are_ignored():
    s = fed()
    msg(s, "jobs/a", job_id="a", state="COMPLETED", nodes=[0, 1, 2, 3, 16, 17])
    assert s.snapshot("london", "x").racks[0].power_kw == 0
    s.feed(P + "power", b"not json")
    s.feed("other/topic", b"{}")
    assert s.power["it_power_kw"] == 1739.4


def test_carbon_rate_from_their_counter():
    s = TwinState("london")
    s.feed(P + "system", json.dumps({"sim_id": SIM, "timestamp": "2026-11-03T13:00:00Z", "carbon_t": 4.0}))
    s.feed(P + "system", json.dumps({"sim_id": SIM, "timestamp": "2026-11-03T13:06:00Z", "carbon_t": 4.1}))
    assert s.carbon_rate_kg_h == pytest.approx(1000)  # 0.1 t in 6 min


def test_without_a_server_list_running_nodes_are_counted_by_rack():
    s = TwinState("reading")
    s.feed("idt4gdc/reading/jobs/j", json.dumps({"sim_id": "r", "job_id": "j", "state": "RUNNING", "nodes": [17, 18, 40]}))
    assert s.rack_nodes_running() == {1: 2, 2: 1}  # node n in rack n // 16


def test_our_copy_has_no_job_submission():
    # Bu servis yalnızca dinler: ortağın iş gönderme kodu kasıtlı olarak alınmadı.
    assert not hasattr(MqttTwin, "submit")


# --- twin_mqtt/server.py: broker address, /locations/<id>/state, /metrics


def test_broker_addresses():
    assert server.broker("mqtts://broker.example.org:8883") == (
        "broker.example.org", 8883, True)
    assert server.broker("mqtt://broker.example") == ("broker.example", 1883, False)
    assert server.broker("mqtts://broker.example") == ("broker.example", 8883, True)
    with pytest.raises(ValueError):
        server.broker("https://example.org")


def test_the_three_uk_locations():
    assert list(server.LOCATIONS) == ["london", "reading", "edinburgh"]
    assert [server.LOCATIONS[i]["gpu_cdus"] for i in server.LOCATIONS] == [4, 6, 2]


@pytest.fixture
def london(monkeypatch):
    twin = MqttTwin("london")
    twin.state, twin.status = fed(), "ok"
    twin.state.last_message = time.time()
    monkeypatch.setitem(server.TWINS, "london", twin)
    return twin


def test_state_before_any_power_message_has_no_racks(monkeypatch):
    twin = MqttTwin("reading")
    monkeypatch.setitem(server.TWINS, "reading", twin)
    out = server.state_of("reading")
    assert out["status"] == "disconnected" and out["racks"] == [] and out["rack_count"] == 0 and out["kpis"] == {}


def test_state_is_the_whole_hall_with_running_nodes_per_rack(london):
    out = server.state_of("london")
    assert out["status"] == "ok" and out["sim_id"] == SIM and out["sim_state"] == "running"
    assert out["rack_count"] == 204 and out["cdus"] == 17 and len(out["racks"]) == 204
    first, second, cdu2 = out["racks"][0], out["racks"][1], out["racks"][12]
    assert (first["nodes_running"], second["nodes_running"], cdu2["nodes_running"]) == (4, 2, 2)
    assert first["cdu"] == 1 and cdu2["cdu"] == 12 // RACKS_PER_CDU + 1 == 2
    assert first["power_kw"] is None  # no racks/<cdu> message: left empty, not guessed
    assert not first["gpu"] and out["racks"][-1]["gpu"]
    k = out["kpis"]
    assert k["it_power_kw"] == 1739.4 and k["jobs_running"] == 2 and k["cdus_reporting"] == 2
    assert k["pumps_kw"] == pytest.approx(1.5)
    # Pools (their guide, 2.2): CPU racks first, the 4 GPU CDUs (48 racks, 96 DGX) last.
    assert (k["cpu_nodes_running"], k["cpu_nodes_total"]) == (8, 1971)
    assert (k["gpu_nodes_running"], k["gpu_nodes_total"]) == (0, 96)
    assert "password" not in json.dumps(out).lower()


def test_state_takes_rack_power_as_sent(london):
    msg(london.state, "racks/cdu02", cdu="cdu02", racks=[{"rack": 12, "power_kw": 12.1}])
    assert server.state_of("london")["racks"][12]["power_kw"] == 12.1


def test_metrics_only_what_the_twin_sends(london):
    text = server.metrics_text()
    assert 'idt_location_up{location="london",name="London"} 1' in text
    assert 'idt_location_up{location="reading",name="Reading"} 0' in text
    assert 'idt_location_power_kw{location="london",name="London",kind="it"} 1739.4' in text
    assert 'location="reading"' not in text.split("idt_location_power_kw", 1)[1]
    assert "pue" not in text.lower()  # no facility power from the twin: no PUE


def test_metrics_carry_the_twins_hall_figures(london):
    text = server.metrics_text()
    L = 'location="london",name="London"'
    for line in (f"idt_location_coolant_supply_celsius{{{L}}} 23.85",
                 f"idt_location_coolant_return_max_celsius{{{L}}} 38.85",
                 f"idt_location_pump_power_kw{{{L}}} 1.5",
                 f"idt_location_cdus_reporting{{{L}}} 2",
                 f"idt_location_energy_mwh{{{L}}} 10",
                 f"idt_location_carbon_tonnes{{{L}}} 4",
                 f'idt_location_jobs{{{L},state="running"}} 2',
                 f'idt_location_jobs{{{L},state="completed"}} 5',
                 f'idt_location_nodes_busy{{{L},pool="cpu"}} 8',
                 f'idt_location_nodes_total{{{L},pool="gpu"}} 96',
                 f'idt_cdu_power_kw{{{L},cdu="1"}} 120',
                 f'idt_cdu_return_celsius{{{L},cdu="2"}} 33',
                 f'idt_cdu_flow_lpm{{{L},cdu="1"}} 378.5411784'):
        assert line in text, line
    # 3B salon bandıyla aynı hesap (state_of): aynı büyüklük aynı sayı
    k = server.state_of("london")["kpis"]
    assert f'idt_location_nodes_busy{{{L},pool="gpu"}} {k["gpu_nodes_running"]}' in text
    # Birimi belirsiz alanlar yazılmaz; konum metrikleri reading için yok (bağlı değil)
    assert "cost" not in text and "flops" not in text
    assert 'idt_cdu_power_kw{location="reading"' not in text
    # Her ailenin tek HELP/TYPE satırı olur
    assert text.count("# TYPE idt_cdu_power_kw gauge") == 1


def test_a_silent_twin_is_down(london):
    london.state.last_message = time.time() - server.STALE_S - 1
    text = server.metrics_text()
    assert 'idt_location_up{location="london",name="London"} 0' in text
    assert "idt_location_power_kw{" not in text
    assert "idt_cdu_" not in text and "idt_location_jobs{" not in text  # bayat veri hiç yazılmaz


# --- /locations/<id>/racks/<n>: 3B salonda kabine tıklanınca açılan panel


def test_rack_detail_in_london_has_no_server_list(london):
    msg(london.state, "racks/cdu01", cdu="cdu01", racks=[{"rack": 0, "power_kw": 9.5}])
    r = server.rack_of("london", 0)
    assert r["name"] == "C01-01" and r["cdu"] == 1 and not r["gpu"] and r["power_kw"] == 9.5
    assert r["nodes_running"] == 4 and r["nodes_total"] is None and r["servers"] == []  # job "a": nodes 0-3


def test_rack_detail_without_a_server_list_or_out_of_range(london, monkeypatch):
    assert server.rack_of("london", 204) is None and server.rack_of("london", -1) is None
    twin = MqttTwin("edinburgh")
    twin.state.feed("idt4gdc/edinburgh/power", json.dumps({"sim_id": "e", "it_power_kw": 500.0, "cdus": 8}))
    monkeypatch.setitem(server.TWINS, "edinburgh", twin)
    r = server.rack_of("edinburgh", 95)
    assert r["gpu"] and r["cdu"] == 8 and r["servers"] == [] and r["nodes_total"] is None and r["power_kw"] is None
    assert server.rack_of("reading", 0) is None  # no power message yet
