# Kaynak: SmartDC (Kodlar/Bitnet/smartdc, v1.0.15, 26 Kasım 2026) kopyası. Değişen yalnızca içe aktarma yolları ve veri klasörü;
# hesap ve sayılar aynıdır (sunucudaki /api/results/metrics çıktısıyla birebir karşılaştırılır).
"""Bitnet's recorded AI and energy results as Prometheus series (GET /api/results/metrics).

Prometheus is the only TSDB, so the offline results (the room cooling and GPU sharing studies, D3.6
device selection, RD-FAXID, aisolutions, the D3.4 renewable study) reach Grafana the same way as the live
telemetry: the API publishes them in the text format and the `bitnet-results` scrape job stores
them. The values are constant until a study is regenerated; every sample carries `evidence` (what
kind of number it is) and `source` (the table or study it comes from). The naming contract is
docs/grafana-metrikleri.md; METRICS below is its machine-readable half (a test keeps the two equal).

The D3.6 and RD-FAXID values are exported in the unit their table or sentence prints (µs, ms, nJ, µJ,
M/s), unchanged, so Grafana shows them with a fixed unit and the printed digits instead of rescaling
them; nothing on those panels is computed from them. The simulation studies use base units.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Optional

import yaml

import renewables
from config import RenewableEngineConfig
from studies import COOLING_FILE, GPU_FILE, GPU_MODES, load_gpu_sharing, load_room_cooling

INTEGRATIONS = Path(__file__).resolve().parent / "data"
SELECTION = INTEGRATIONS / "device_selection.yaml"
AISOLUTIONS = INTEGRATIONS / "aisolutions_results.json"
FILES = (COOLING_FILE, GPU_FILE, SELECTION, AISOLUTIONS)

# The `evidence` label values. device_selection.yaml's classes plus the three the other studies need.
EVIDENCE = ("measured", "post_route", "post_route_driver", "sil", "rtl_sim", "cpp_sim", "literature", "text",
            "derived", "operational", "simulation", "assumption")

# name -> help. Every exported family is here; docs/grafana-metrikleri.md lists the same names.
METRICS: dict[str, str] = {
    "bitnet_results_info": "One series per recorded study: its file and how it is regenerated.",
    # aisolutions (energy of AI algorithms, perun / RAPL) and battery SoH
    "bitnet_ai_energy_joules": "Training + prediction energy of an AI algorithm on 1/2/4 cores (perun, RAPL).",
    "bitnet_ai_accuracy_percent": "Accuracy (100 - MAPE) of an AI algorithm on 1/2/4 cores.",
    "bitnet_ai_cpu_cycles": "CPU cycles of an AI algorithm run on 1/2/4 cores.",
    "bitnet_ai_soh_rmse": "Battery state-of-health prediction RMSE (SoH percentage points) on the test set.",
    "bitnet_ai_soh_r2": "Battery state-of-health prediction R² on the test set.",
    "bitnet_ai_soh_prediction_seconds": "Battery state-of-health prediction time.",
    # D3.6 §10.8, the text under Figure 22
    "bitnet_d36_figure22_kpi": "D3.6 §10.8 text under Figure 22 (another pipeline, KIO10); unit in the label.",
    # D3.6 Table 16 (consolidated) and Table 18
    "bitnet_d36_target_single_latency_microseconds": "D3.6 Table 16: latency of a single prediction (µs).",
    "bitnet_d36_target_throughput_millions_per_second": "D3.6 Table 16: batch throughput (M predictions/s).",
    "bitnet_d36_target_power_watts": "D3.6 Table 16: power while running (W).",
    "bitnet_d36_target_energy_per_prediction_nanojoules": "D3.6 Table 16: energy per prediction (nJ).",
    "bitnet_d36_predictions_per_joule_millions": "D3.6 Table 18: predictions per joule (M).",
    # D3.6 Table 17a/b/c and §6.3
    "bitnet_d36_driver_added_milliseconds": "D3.6 Table 17a: ARM-side call time added to the KV260 accelerator (ms).",
    "bitnet_d36_call_latency_milliseconds": "D3.6 Table 17b: latency of one service call of n samples (ms).",
    "bitnet_d36_call_energy_per_prediction_microjoules": "D3.6 Table 17b: energy per prediction of a call of n "
                                                         "samples (µJ).",
    "bitnet_d36_batch_iops_millions": "D3.6 §6.3: M IOPS at a batch of n samples.",
    "bitnet_d36_batch_kiops_per_watt": "D3.6 §6.3: Kio/s per watt at a batch of n samples.",
    "bitnet_d36_router_deadline_milliseconds": "Deadline of the energy-aware router (Table 17c limit, ms).",
    "bitnet_d36_router_sil_p99_milliseconds": "D3.6 Table 17c router simulation: p99 latency per KV260 call path (ms).",
    "bitnet_d36_router_sil_over_limit_percent": "D3.6 Table 17c router simulation: requests over the deadline.",
    "bitnet_d36_router_sil_energy_per_prediction_nanojoules": "D3.6 Table 17c router simulation: energy per "
                                                              "prediction (nJ).",
    "bitnet_d36_router_sil_split_percent": "D3.6 Table 17c router simulation: share of requests per target.",
    "bitnet_d36_router_choice_info": "D3.6 Table 28: model-aware device selection, one row per workload.",
    # D3.6 Table 17f (KV260: Transformer vs XGBoost) and Tables 24 / 27 (five-token ONNX Transformer)
    "bitnet_d36_kv260_accuracy_percent": "D3.6 Table 17f: accuracy on the full test set.",
    "bitnet_d36_kv260_latency_microseconds": "D3.6 Table 17f: latency of one accelerator call (µs).",
    "bitnet_d36_kv260_throughput_per_second": "D3.6 Table 17f: pipelined throughput.",
    "bitnet_d36_kv260_power_watts": "D3.6 Table 17f: whole-chip power (Vivado).",
    "bitnet_d36_kv260_energy_per_prediction_microjoules": "D3.6 Table 17f: energy per prediction, pipelined (µJ).",
    "bitnet_d36_kv260_transaction_energy_microjoules": "D3.6 Table 17f: energy of one transaction with the 12 µs C "
                                                       "driver (µJ).",
    "bitnet_d36_kv260_resource_used": "D3.6 Table 17f: programmable-logic resources used (post-route).",
    "bitnet_d36_kv260_lut_percent": "D3.6 Table 17f: LUT share of the device, as printed.",
    "bitnet_d36_onnx_single_latency_microseconds": "D3.6 Table 27: single-request latency of the five-token "
                                                   "Transformer (µs).",
    "bitnet_d36_onnx_batch_latency_milliseconds": "D3.6 Table 27: median latency of a batch of 1,500 (ms).",
    "bitnet_d36_onnx_throughput_per_second": "D3.6 Table 27: inferences per second at a batch of 1,500.",
    "bitnet_d36_onnx_test_score": "D3.6 Table 24: test-set score of the five-token Transformer.",
    # Device Selection (Fraud, 112 features, 200 trees): report v3 summary table; Alveo U50 from RD-FAXID (≈)
    "bitnet_rdfaxid_latency_milliseconds": "Device Selection: median call latency (ms).",
    "bitnet_rdfaxid_predictions_per_second": "Device Selection: throughput (predictions/s).",
    "bitnet_rdfaxid_power_watts": "Device Selection: mean active power (W).",
    "bitnet_rdfaxid_energy_per_prediction_microjoules": "Device Selection: total energy (µJ/prediction).",
    "bitnet_rdfaxid_predictions_per_second_per_watt": "Device Selection: energy efficiency (predictions/s/W).",
    "bitnet_rdfaxid_predictions_per_second_per_usd": "Device Selection: cost efficiency (predictions/s/US$).",
    "bitnet_rdfaxid_price_usd": "Device Selection: assumed hardware price (US$).",
    # Room cooling study (simulation): Base against Optimised, per CPU load
    "bitnet_transformer_latency_microseconds": "Transformer benchmark: single-transaction latency (µs), median or p99.",
    "bitnet_transformer_batch_milliseconds": "Transformer benchmark: median time of a batch of 1,500 (ms).",
    "bitnet_transformer_predictions_per_second": "Transformer benchmark: predictions per second at a batch of 1,500.",
    "bitnet_transformer_energy_microjoules": "Transformer benchmark: gross energy per prediction (µJ, idle included).",
    "bitnet_transformer_predictions_per_joule": "Transformer benchmark: predictions per joule (10^6 / µJ per prediction).",
    "bitnet_transformer_test_score": "Transformer benchmark: test-set score of the five-token Transformer.",

    "bitnet_cooling_power_watts": "Room cooling study: IT, cooling (chiller + cooler fans) and total power of a setting.",
    "bitnet_cooling_supply_celsius": "Room cooling study: supply air temperature of a setting.",
    "bitnet_cooling_coolers_on": "Room cooling study: InRow coolers running.",
    "bitnet_cooling_cop": "Room cooling study: chiller COP of a setting.",
    "bitnet_cooling_rack_inlet_celsius": "Room cooling study: hottest inlet of a cabinet.",
    "bitnet_cooling_max_inlet_celsius": "Room cooling study: hottest cabinet inlet in the room.",
    "bitnet_cooling_inlet_limit_celsius": "Room cooling study: top of the ASHRAE recommended inlet range.",
    "bitnet_cooling_change_percent": "Room cooling study: Optimised against Base (IT, cooling, total power).",
    # GPU sharing study (simulation): Base, idle servers off, realistic sharing, per number of jobs
    "bitnet_gpu_sharing_power_watts": "GPU sharing study: power of the GPU servers in a mode.",
    "bitnet_gpu_sharing_servers_on": "GPU sharing study: GPU servers on.",
    "bitnet_gpu_sharing_servers_total": "GPU sharing study: GPU servers in the room.",
    "bitnet_gpu_sharing_gpus_in_use": "GPU sharing study: GPUs holding at least one job.",
    "bitnet_gpu_sharing_gpu_use_percent": "GPU sharing study: real use of the GPUs in use.",
    "bitnet_gpu_sharing_runtime_change_percent": "GPU sharing study: longer runtime of shared jobs.",
    "bitnet_gpu_sharing_power_change_percent": "GPU sharing study: power against Base.",
    "bitnet_gpu_sharing_energy_change_percent": "GPU sharing study: energy against Base (power × runtime).",
    "bitnet_gpu_sharing_server_power_watts": "GPU sharing study: power of each GPU server.",
    # D3.4 renewable study (simulation)
    "bitnet_d34_energy_mwh": "D3.4 S0-S3: annual energy of a part (grid, renewable, surplus, shifted, battery).",
    "bitnet_d34_ref_percent": "D3.4 S0-S3: renewable energy factor (REF).",
    "bitnet_d34_co2_tonnes": "D3.4 S0-S3: annual CO₂ of the grid energy.",
    "bitnet_d34_co2_saving_tonnes": "D3.4 S0-S3: annual CO₂ saved against S0.",
    # FPGA station (live, only when it has reported)
    "bitnet_fpga_station_online": "FPGA station agent online (1) or not (0); absent when no token is set.",
    "bitnet_fpga_live_throughput_per_second": "FPGA station: latest live run, predictions per second.",
    "bitnet_fpga_live_latency_seconds": "FPGA station: latest live run, batch latency quantile.",
    "bitnet_fpga_live_accuracy_percent": "FPGA station: latest live run, accuracy against the labels.",
}

SRC_AISOL = "aisolutions recorded results (1/2/4-core charts)"
SRC_SOH = "aisolutions battery SoH notebooks"


def _esc(value: object) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


class _Out:
    def __init__(self) -> None:
        self.series: dict[str, list[str]] = {}

    def add(self, metric: str, value: Optional[float], evidence: str, source: str, /, **labels: object) -> None:
        if value is None:
            return
        assert metric in METRICS and evidence in EVIDENCE, (metric, evidence)
        pairs = {**labels, "evidence": evidence, "source": source}
        text = ",".join(f'{k}="{_esc(v)}"' for k, v in pairs.items())
        self.series.setdefault(metric, []).append(f"{metric}{{{text}}} {float(value):.10g}")

    def text(self) -> str:
        lines: list[str] = []
        for name, samples in self.series.items():
            lines += [f"# HELP {name} {METRICS[name]}", f"# TYPE {name} gauge", *samples]
        return "\n".join(lines) + "\n"


def _aisolutions(out: _Out) -> None:
    data = json.loads(AISOLUTIONS.read_text(encoding="utf-8"))
    for algo in data["energy_study"]["algorithms"]:
        for run in algo["runs"]:
            labels = {"model": algo["name"], "cores": run["cores"]}
            out.add("bitnet_ai_energy_joules", run["energy_j"], "measured", SRC_AISOL, **labels)
            out.add("bitnet_ai_accuracy_percent", run["accuracy_pct"], "measured", SRC_AISOL, **labels)
            out.add("bitnet_ai_cpu_cycles", run["cpu_cycles"], "measured", SRC_AISOL, **labels)
    for model in data["battery_soh"]["models"]:
        out.add("bitnet_ai_soh_rmse", model["rmse"], "measured", SRC_SOH, model=model["name"])
        out.add("bitnet_ai_soh_r2", model["r2"], "measured", SRC_SOH, model=model["name"])
        out.add("bitnet_ai_soh_prediction_seconds", model["predict_s"], "measured", SRC_SOH, model=model["name"])


def _d36(out: _Out) -> None:
    cfg = yaml.safe_load(SELECTION.read_text(encoding="utf-8"))
    # D3.6 §10.8 prints these as text under Figure 22; the screenshot's success and failure rates are not
    # printed as numbers, so they are not exported.
    fig22 = cfg["figure22_text"]
    for k in fig22["kpis"]:
        out.add("bitnet_d36_figure22_kpi", k["value"], "operational", fig22["source"], kpi=k["kpi"],
                label=k["label"], unit=k["unit"])

    src = cfg["consolidated"]["source"]["en"]
    for row in cfg["consolidated"]["rows"]:
        labels = {"target": row["id"], "name": row["name"]["en"], "kind": row["kind"]}
        out.add("bitnet_d36_target_single_latency_microseconds", row["single_us"], row["evidence"], src, **labels)
        out.add("bitnet_d36_target_throughput_millions_per_second", row["throughput_m"], row["evidence"], src,
                **labels)
        out.add("bitnet_d36_target_power_watts", row["power_w"], row["evidence"], src, **labels)
        out.add("bitnet_d36_target_energy_per_prediction_nanojoules", row["energy_nj"], row["evidence"], src,
                **labels)
    src = cfg["energy_saving"]["source"]["en"]
    for row in cfg["energy_saving"]["rows"]:
        out.add("bitnet_d36_predictions_per_joule_millions", row["per_joule_m"], row["evidence"], src,
                target=row["id"], name=row["name"]["en"], kind=row["kind"])

    devices = cfg["devices"]
    drivers = {s["id"]: s for s in cfg["call_scenarios"]}
    for sid, s in drivers.items():
        out.add("bitnet_d36_driver_added_milliseconds", s["added_ms"], s["evidence"], "D3.6 Table 17a", driver=sid,
                label=s["label"]["en"])
    src = cfg["calls"]["source"]["en"]
    for row in cfg["calls"]["rows"]:
        cells = [("cpu", "-", row["cpu"], "measured"), ("gpu", "-", row["gpu"], "measured")]
        cells += [("kv260", sid, row["kv260"][sid], drivers[sid]["evidence"]) for sid in drivers]
        for device, driver, (ms, uj), evidence in cells:
            labels = {"n": row["n"], "device": device, "name": devices[device]["name"], "driver": driver}
            out.add("bitnet_d36_call_latency_milliseconds", ms, evidence, src, **labels)
            out.add("bitnet_d36_call_energy_per_prediction_microjoules", uj, evidence, src, **labels)

    text = cfg["batch_text"]
    src = text["source"]["en"]
    for n, values in text["iops_m"].items():
        for device, iops_m in values.items():
            labels = {"n": n, "device": device, "name": devices[device]["name"]}
            out.add("bitnet_d36_batch_iops_millions", iops_m, "text", src, **labels)
            out.add("bitnet_d36_batch_kiops_per_watt", text["iops_per_watt_k"][n][device], "text", src, **labels)

    sil = cfg["sil"]
    src = sil["source"]["en"]
    out.add("bitnet_d36_router_deadline_milliseconds", cfg["router"]["deadline_ms"], "sil", src)
    for row in sil["rows"]:
        sid = row["scenario"]
        labels = {"driver": sid, "label": drivers[sid]["label"]["en"]}
        out.add("bitnet_d36_router_sil_p99_milliseconds", row["p99_ms"], "sil", src, **labels)
        out.add("bitnet_d36_router_sil_over_limit_percent", row["over_limit_percent"], "sil", src, **labels)
        out.add("bitnet_d36_router_sil_energy_per_prediction_nanojoules", row["energy_nj"], "sil", src, **labels)
        for target, share in row["split"].items():
            # Table 17c prints only the non-zero shares ("100% FPGA", "98% CPU").
            if share:
                out.add("bitnet_d36_router_sil_split_percent", share, "sil", src, target=target, **labels)
    for i, row in enumerate(cfg["router_table"], start=1):
        out.add("bitnet_d36_router_choice_info", 1, row["evidence"], "D3.6 Table 28", order=i,
                workload=row["workload"]["en"], eligible=row["eligible"]["en"], target=row["target"]["en"],
                kind=row["kind"], why=row["why"]["en"])

    kv = cfg["transformer_kv260"]
    src = "D3.6 Table 17f"
    keys = {"accuracy_percent": "bitnet_d36_kv260_accuracy_percent",
            "latency_us": "bitnet_d36_kv260_latency_microseconds",
            "throughput": "bitnet_d36_kv260_throughput_per_second",
            "power_w": "bitnet_d36_kv260_power_watts",
            "energy_uj": "bitnet_d36_kv260_energy_per_prediction_microjoules",
            "transaction_uj": "bitnet_d36_kv260_transaction_energy_microjoules"}
    for row in kv["rows"]:
        for key, name in keys.items():
            if key in row:
                for model, value in zip(("transformer", "xgboost"), row[key]):
                    out.add(name, value, row["evidence"], src, model=model)
    res = kv["resources"]
    for model in ("transformer", "xgboost"):
        for resource in ("lut", "dsp", "bram"):
            out.add("bitnet_d36_kv260_resource_used", res[model][resource], res["evidence"], src, model=model,
                    resource=resource)
        out.add("bitnet_d36_kv260_lut_percent", res[model]["lut_pct"], res["evidence"], src, model=model)

    onnx = cfg["transformer_onnx"]
    src = "D3.6 Table 27"
    for rt in onnx["runtimes"]:
        labels = {"runtime": rt["id"], "name": rt["name"], "kind": rt["kind"]}
        out.add("bitnet_d36_onnx_single_latency_microseconds", rt["single_us"], "measured", src, quantile="0.5",
                **labels)
        out.add("bitnet_d36_onnx_single_latency_microseconds", rt["p99_us"], "measured", src, quantile="0.99",
                **labels)
        out.add("bitnet_d36_onnx_batch_latency_milliseconds", rt["batch_ms"], "measured", src, batch=onnx["batch"],
                **labels)
        out.add("bitnet_d36_onnx_throughput_per_second", rt["throughput"], "measured", src, batch=onnx["batch"],
                **labels)
    for metric, value in onnx["test"].items():
        out.add("bitnet_d36_onnx_test_score", value, "measured", "D3.6 Table 24", metric=metric)

    _rdfaxid(out, cfg)


# Device Selection sütunları (raporun özet tablosu sırasıyla)
DEVSEL_COLUMNS = ("bitnet_rdfaxid_latency_milliseconds", "bitnet_rdfaxid_predictions_per_second",
                  "bitnet_rdfaxid_power_watts", "bitnet_rdfaxid_energy_per_prediction_microjoules",
                  "bitnet_rdfaxid_predictions_per_second_per_watt", "bitnet_rdfaxid_predictions_per_second_per_usd")


def _rdfaxid(out: _Out, cfg: dict) -> None:
    """Device Selection: rapor v3 özet tablosu (Core 7 240H, RTX 5060 Laptop, KV260 kit; 5 batch) ve RD-FAXID'in Alveo U50'si
    (≈, yalnızca 1.000 / 10.000). Değerler yazıldığı gibi; hiçbiri burada hesaplanmaz."""
    spec = cfg["rdfaxid"]
    for role, d in spec["devices"].items():
        paper = d["evidence"] == "literature"
        src = spec["paper_source"] if paper else spec["source"]
        for batch, row in d["runs"].items():
            labels = {"set": "RD-FAXID" if paper else "Measurement", "role": role, "device": d["name"],
                      "scope": d["scope"], "batch": batch}
            for metric, value in zip(DEVSEL_COLUMNS, row):
                out.add(metric, value, d["evidence"], src, **labels)
            out.add("bitnet_rdfaxid_price_usd", d["price_usd"], "text", src, **labels)


def _transformer(out: _Out) -> None:
    """Transformer sayfasıyla aynı sayılar (Mariem'in Section 10.5 raporu; Core 7 240H, RTX 5060 Laptop). Yalnızca
    tahmin/J hesaplanır (10⁶ ÷ µJ, sayfanın kullandığı ters çevirme)."""
    spec = yaml.safe_load(SELECTION.read_text(encoding="utf-8"))["transformer_benchmark"]
    src, big = spec["source"], str(spec["batch"])
    for st in spec["setups"]:
        labels = {"setup": st["id"], "name": st["name"], "device": st["device"], "runtime": st["runtime"]}
        one, many = st["one"], st["big"]
        out.add("bitnet_transformer_latency_microseconds", one["median_us"], "measured", src, quantile="0.5", **labels)
        out.add("bitnet_transformer_latency_microseconds", one["p99_us"], "measured", src, quantile="0.99", **labels)
        out.add("bitnet_transformer_batch_milliseconds", many["median_ms"], "measured", src, batch=big, **labels)
        out.add("bitnet_transformer_predictions_per_second", many["per_second"], "measured", src, batch=big, **labels)
        for batch, row in (("1", one), (big, many)):
            out.add("bitnet_transformer_energy_microjoules", row["energy_uj"], "measured", src, batch=batch, **labels)
            out.add("bitnet_transformer_predictions_per_joule", 1e6 / row["energy_uj"], "derived", src, batch=batch,
                    **labels)
    for metric, value in spec["test"].items():
        out.add("bitnet_transformer_test_score", value, "measured", src, metric=metric)


COOLING_PARTS = {"it": "it_kw", "cooling": "cooling_kw", "total": "total_kw"}
COOLING_SETTINGS = ("base", "optimised")


def _cooling(out: _Out) -> None:
    study = load_room_cooling()
    src = study.source
    out.add("bitnet_cooling_inlet_limit_celsius", study.inlet_limit_c, "literature", "ASHRAE recommended inlet range")
    for cores, load in study.loads.items():
        for name in COOLING_SETTINGS:
            s = getattr(load, name)
            labels = {"cores": cores, "setting": name}
            for part, key in COOLING_PARTS.items():
                out.add("bitnet_cooling_power_watts", 1000 * getattr(s, key), "simulation", src, part=part, **labels)
            out.add("bitnet_cooling_supply_celsius", s.supply_c, "simulation", src, **labels)
            out.add("bitnet_cooling_coolers_on", s.coolers_on, "simulation", src, **labels)
            out.add("bitnet_cooling_cop", s.cop, "simulation", src, **labels)
            out.add("bitnet_cooling_max_inlet_celsius", s.max_inlet_c, "simulation", src, **labels)
            for rack, inlet in s.rack_inlet_c.items():
                out.add("bitnet_cooling_rack_inlet_celsius", inlet, "simulation", src, rack=rack, **labels)
        for part in COOLING_PARTS:
            out.add("bitnet_cooling_change_percent", getattr(study.changes[cores], part), "derived", src, cores=cores,
                    part=part)


def _gpu_sharing(out: _Out) -> None:
    study = load_gpu_sharing()
    src = study.source
    out.add("bitnet_gpu_sharing_servers_total", len(study.servers), "simulation", src)
    for jobs, modes in study.runs.items():
        for mode in GPU_MODES:
            run = modes[mode]
            labels = {"jobs": jobs, "mode": mode}
            out.add("bitnet_gpu_sharing_power_watts", 1000 * run.power_kw, "simulation", src, **labels)
            out.add("bitnet_gpu_sharing_servers_on", run.servers_on, "simulation", src, **labels)
            out.add("bitnet_gpu_sharing_gpus_in_use", run.gpus_in_use, "simulation", src, **labels)
            out.add("bitnet_gpu_sharing_gpu_use_percent", run.gpu_use_percent, "simulation", src, **labels)
            out.add("bitnet_gpu_sharing_runtime_change_percent", run.runtime_change_percent, "simulation", src,
                    **labels)
            change = study.changes[jobs][mode]
            # Base is the reference: 0 % against itself, as the page's "Energy vs Base" figure shows it.
            out.add("bitnet_gpu_sharing_power_change_percent", change.power if change else 0.0, "derived", src, **labels)
            out.add("bitnet_gpu_sharing_energy_change_percent", change.energy if change else 0.0, "derived", src, **labels)
            for server, r in zip(study.servers, run.servers):
                out.add("bitnet_gpu_sharing_server_power_watts", r.power_w, "simulation", src,
                        server=f"{server.rack} U{server.u:02d}", rack=server.rack, gpus=server.gpus, **labels)


def _d34(out: _Out, cfg: RenewableEngineConfig) -> None:
    """D3.4 Table 5 as published. (SmartDC'nin aynı girdilerle kendi koşusu ve aylık serisi çıkarıldı: Grafana yalnızca
    D3.4 sonuçlarını gösterir, Sustainability sayfasıyla aynı.)"""
    runs = [("D3.4 Table 5", "D3.4 Table 5", s, row) for s, row in renewables.D34_TABLE5.items()]
    s0 = {"D3.4 Table 5": renewables.D34_TABLE5["S0"]["co2_t"]}
    for run, src, scenario, row in runs:
        labels = {"run": run, "scenario": scenario}
        for part in ("grid", "renewable", "surplus", "shifted", "battery"):
            out.add("bitnet_d34_energy_mwh", row.get(f"{part}_mwh"), "simulation", src, part=part, **labels)
        out.add("bitnet_d34_ref_percent", row["ref_percent"], "simulation", src, **labels)
        out.add("bitnet_d34_co2_tonnes", row["co2_t"], "simulation", src, **labels)
        out.add("bitnet_d34_co2_saving_tonnes", s0[run] - row["co2_t"], "derived", src, **labels)


def _info(out: _Out) -> None:
    rows = [("room_cooling", COOLING_FILE, "room cooling study (recorded)", "simulation"),
            ("gpu_sharing", GPU_FILE, "GPU sharing study (recorded)", "simulation"),
            ("device_selection", SELECTION, "D3.6 V1.8, measurement report v3 and RD-FAXID, as printed (edited by hand)", "text"),
            ("aisolutions", AISOLUTIONS, "aisolutions repository (recorded)", "measured")]
    for study, path, how, evidence in rows:
        out.add("bitnet_results_info", 1, evidence, path.name, study=study, generated_by=how)
    out.add("bitnet_results_info", 1, "simulation", "D3.4 Table 5", study="d34_renewables",
            generated_by="D3.4 as published")


@lru_cache(maxsize=4)
def _static_text(stamp: tuple[float, ...], renewable_json: Optional[str]) -> str:
    out = _Out()
    _info(out)
    _aisolutions(out)
    _d36(out)
    _transformer(out)
    _cooling(out)
    _gpu_sharing(out)
    if renewable_json is not None:
        _d34(out, RenewableEngineConfig.model_validate_json(renewable_json))
    return out.text()


def _live_text(live: Optional[object]) -> str:
    if live is None or not live.configured:
        return ""
    out = _Out()
    src = "FPGA station live run"
    out.add("bitnet_fpga_station_online", 1.0 if live.agent and live.agent.online else 0.0, "measured", src)
    for target, run in live.latest.items():
        labels = {"target": target, "device": run.device, "batch": run.batch_size}
        out.add("bitnet_fpga_live_throughput_per_second", run.throughput_samples_s, "measured", src, **labels)
        out.add("bitnet_fpga_live_accuracy_percent", run.accuracy_pct, "measured", src, **labels)
        for q, value in (("0.5", run.latency_ms.median), ("0.95", run.latency_ms.p95), ("0.99", run.latency_ms.p99)):
            out.add("bitnet_fpga_live_latency_seconds", value * 1e-3, "measured", src, quantile=q, **labels)
    return out.text()


def results_metrics_text(renewable: Optional[RenewableEngineConfig], live: Optional[object] = None) -> str:
    """The whole exposition. The recorded part is rebuilt only when one of its files changes."""
    stamp = tuple(p.stat().st_mtime for p in FILES)
    return _static_text(stamp, renewable.model_dump_json() if renewable else None) + _live_text(live)
