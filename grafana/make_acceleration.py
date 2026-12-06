"""GPU-FPGA Acceleration sayfasını (bitnet-acceleration.json) üretir: yalnızca Device Selection sonuçları.

Kaynak: "XGBoost energy and cost efficiency" raporu v3, özet tablosu (Core 7 240H, RTX 5060 Laptop, KV260 kit; batch 1–10.000)
ve RD-FAXID'in Alveo U50'si (≈, batch 1.000 / 10.000). Veriyi results_exporter verir (bitnet_rdfaxid_*, data/device_selection.yaml).
D3.6 bölümleri bu sayfadan 2026-11-30'da kaldırıldı (kullanıcı kararı). Sol menü sonradan bitnet_grafana_menu.py ile eklenir.

Kullanım:  python grafana/make_acceleration.py && python grafana/bitnet_grafana_menu.py
"""
import json
from pathlib import Path

import yaml

OUT = Path(__file__).parent / "bitnet-dashboards" / "bitnet-acceleration.json"
DS = {"type": "prometheus", "uid": "prometheus_ds"}

# Cihazlar: rol → (görünen ad, renk); sıra = raporun özet tablosu sırası (CPU, GPU, KV260, U50). Renkler Device Selection sayfasıyla aynı.
DEVICES = [
    ("cpu", "Intel Core 7 240H", "#27B3A6"),
    ("gpu", "NVIDIA RTX 5060 Laptop", "#8B5CF6"),
    ("kv", "AMD Kria KV260 kit", "#E8930C"),
    ("fpga", "Alveo U50 (RD-FAXID) ≈", "#FF3D7F"),
]
BATCHES = ["1", "10", "100", "1000", "10000"]
BATCH_TEXT = {"1": "1", "10": "10", "100": "100", "1000": "1,000", "10000": "10,000"}

# Raporun sütunları: (metrik, başlık, rapordaki ondalık, U50'de ≈). Grafana'nın "locale" birimi izleyicinin işletim sistemi
# diline göre biçimler (Türkçe Windows'ta 5.978.925 / 21,18); tabloda bu yüzden her değer raporda yazıldığı gibi sabit metne
# eşlenir (değer eşlemesi), eksenlerde dile bağlı olmayan birimler kullanılır.
COLUMNS = [
    ("bitnet_rdfaxid_latency_milliseconds", "Median call latency (ms)", 6, True),
    ("bitnet_rdfaxid_predictions_per_second", "Throughput (predictions/s)", 0, True),
    ("bitnet_rdfaxid_power_watts", "Mean active power (W)", 3, False),
    ("bitnet_rdfaxid_energy_per_prediction_microjoules", "Total energy (µJ/prediction)", 4, True),
    ("bitnet_rdfaxid_predictions_per_second_per_watt", "Energy efficiency (predictions/s/W)", 0, True),
    ("bitnet_rdfaxid_predictions_per_second_per_usd", "Cost efficiency (predictions/s/US$)", 2, True),
]
WIDTH = [190, 200, 178, 205, 258, 256]        # Grafana 11.1 başlığı kaydırmaz: genişlik başlığın tamamı sığacak kadar
DATA = yaml.safe_load((Path(__file__).parent.parent / "results_exporter" / "data" / "device_selection.yaml")
                      .read_text(encoding="utf-8"))["rdfaxid"]["devices"]


def key(v) -> str:
    """Grafana'nın değer eşlemesinde karşılaştırdığı metin (JS String(sayı))."""
    return str(int(v)) if float(v).is_integer() else repr(float(v))


def column_mappings(i: int) -> list:
    """Bir sütunun her değeri → raporda yazıldığı metin (en-US ayırıcılar; U50 ≈ ve raporun yazdığı basamak)."""
    _, _, dec, approx = COLUMNS[i]
    opts, seen = {}, {}
    for role, d in DATA.items():
        paper = d["evidence"] == "literature"
        for row in d["runs"].values():
            v = row[i]
            txt = f"{v:,}" if paper else f"{v:,.{dec}f}"
            if paper and approx:
                txt = "≈" + txt
            k = key(v)
            assert seen.get(k, txt) == txt, (COLUMNS[i][1], k)    # aynı sayı iki farklı metne eşlenmesin
            seen[k] = txt
            opts[k] = {"text": txt, "index": len(opts)}
    return [{"type": "value", "options": opts}]


def labelled(expr: str) -> str:
    """Seriye görünen ad (d), batch metni (b) ve sıralama anahtarı (k = 5 haneli batch + cihaz sırası) ekler."""
    e = f"max by (batch, role) ({expr})"
    for role, name, _ in DEVICES:
        e = f'label_replace({e}, "d", "{name}", "role", "{role}")'
    for i, (role, _, _) in enumerate(DEVICES, 1):
        e = f'label_replace({e}, "o", "{i}", "role", "{role}")'
    for b in BATCHES:
        e = f'label_replace({e}, "p", "{int(b):05d}", "batch", "{b}")'
        e = f'label_replace({e}, "b", "{BATCH_TEXT[b]}", "batch", "{b}")'
    return f'label_join({e}, "k", "", "p", "o")'


def target(ref: str, expr: str) -> dict:
    return {"datasource": DS, "refId": ref, "expr": expr, "instant": True, "range": False, "format": "table"}


def text(pid: int, grid: tuple, content: str) -> dict:
    x, y, w, h = grid
    return {"id": pid, "type": "text", "title": "", "gridPos": {"x": x, "y": y, "w": w, "h": h},
            "options": {"mode": "markdown", "content": content}, "transparent": True}


def device_colours() -> list:
    return [{"matcher": {"id": "byName", "options": name},
             "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": col}}]} for _, name, col in DEVICES]


def barchart(pid: int, grid: tuple, title: str, metric: str, unit: str, axis: str, log: bool, desc: str = "") -> dict:
    """x = batch, bir çubuk = bir cihaz. Satırlar sayısal batch'e göre sıralanır (anahtar k), U50'nin olmayan batch'leri boş kalır."""
    x, y, w, h = grid
    order = {name: i + 1 for i, (_, name, _) in enumerate(DEVICES)}
    return {
        "id": pid, "type": "barchart", "title": title, "description": desc, "datasource": DS,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": [target("A", f'max by (p, b, d) ({labelled(metric)})')],
        "transformations": [
            {"id": "groupingToMatrix", "options": {"columnField": "d", "rowField": "p", "valueField": "Value", "emptyValue": "null"}},
            {"id": "sortBy", "options": {"sort": [{"field": "p\\d"}]}},
            {"id": "organize", "options": {"indexByName": {"p\\d": 0, **order}, "renameByName": {"p\\d": "Batch"}}},
        ],
        "fieldConfig": {
            "defaults": {
                "unit": unit,
                "color": {"mode": "palette-classic"},
                "custom": {"axisPlacement": "auto", "axisLabel": axis, "fillOpacity": 85, "gradientMode": "none", "lineWidth": 1,
                           "axisCenteredZero": False, "axisBorderShow": False,
                           "hideFrom": {"legend": False, "tooltip": False, "viz": False},
                           "scaleDistribution": {"type": "log", "log": 10} if log else {"type": "linear"}},
            },
            "overrides": device_colours() + [{
                "matcher": {"id": "byName", "options": "Batch"},
                "properties": [{"id": "unit", "value": "none"},
                               {"id": "mappings", "value": [{"type": "value", "options": {
                                   f"{int(b):05d}": {"text": BATCH_TEXT[b], "index": i} for i, b in enumerate(BATCHES)}}]}]}],
        },
        "options": {"orientation": "auto", "showValue": "never", "stacking": "none", "groupWidth": 0.8, "barWidth": 0.92,
                    "xTickLabelRotation": 0, "xTickLabelSpacing": 0, "fullHighlight": False, "xField": "Batch",
                    "legend": {"showLegend": True, "displayMode": "list", "placement": "bottom", "calcs": []},
                    "tooltip": {"mode": "multi", "sort": "none"}},
    }


def price_stat(pid: int, grid: tuple) -> dict:
    x, y, w, h = grid
    e = "max by (role) (bitnet_rdfaxid_price_usd)"
    for role, name, _ in DEVICES:
        e = f'label_replace({e}, "d", "{name}", "role", "{role}")'
    return {
        "id": pid, "type": "stat", "title": "Hardware price (US$)", "datasource": DS,
        "description": "The report's assumed prices: CPU and GPU components, KV260 kit. Alveo U50 implied by RD-FAXID's own IOPS/Cost.",
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": [dict(target("A", f"max by (d) ({e})"), legendFormat="{{d}}", format="time_series")],
        "fieldConfig": {"defaults": {"unit": "currencyUSD", "decimals": 0, "color": {"mode": "fixed", "fixedColor": "text"},
                                     "mappings": [{"type": "value", "options": {"2900": {"text": "≈ $2,900", "index": 0}}}]},
                        "overrides": device_colours()},
        "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}, "orientation": "horizontal",
                    "textMode": "value_and_name", "colorMode": "value", "graphMode": "none", "justifyMode": "auto",
                    "wideLayout": True, "showPercentChange": False, "text": {"titleSize": 12, "valueSize": 20}},
    }


def table(pid: int, grid: tuple) -> dict:
    x, y, w, h = grid
    refs = "ABCDEF"
    metrics = [c[0] for c in COLUMNS]
    targets = [target(refs[i], f"max by (k, b, d) ({labelled(m)})") for i, m in enumerate(metrics)]
    rename = {"b": "Batch", "d": "Device"}
    rename.update({f"Value #{refs[i]}": c[1] for i, c in enumerate(COLUMNS)})
    index = {"b": 0, "d": 1, **{f"Value #{refs[i]}": i + 2 for i in range(len(metrics))}}
    overrides = [{"matcher": {"id": "byName", "options": c[1]},
                  "properties": [{"id": "unit", "value": "none"}, {"id": "mappings", "value": column_mappings(i)},
                                 {"id": "custom.width", "value": WIDTH[i]}]}
                 for i, c in enumerate(COLUMNS)]
    overrides.append({"matcher": {"id": "byName", "options": "Device"},
                      "properties": [{"id": "custom.cellOptions", "value": {"type": "color-text"}},
                                     {"id": "mappings", "value": [{"type": "value", "options": {
                                         name: {"color": col, "index": i} for i, (_, name, col) in enumerate(DEVICES)}}]},
                                     ]})
    overrides.append({"matcher": {"id": "byName", "options": "Batch"},
                      "properties": [{"id": "custom.align", "value": "left"}, {"id": "custom.width", "value": 62}]})
    return {
        "id": pid, "type": "table", "title": "Summary of results", "datasource": DS,
        "description": "Measured: Core 7 240H, RTX 5060 Laptop, KV260 kit. Alveo U50 (≈): RD-FAXID, batches 1,000 and 10,000 only.",
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": targets,
        "transformations": [
            {"id": "merge", "options": {}},
            {"id": "sortBy", "options": {"sort": [{"field": "k"}]}},
            {"id": "organize", "options": {"excludeByName": {"Time": True, "k": True}, "indexByName": index, "renameByName": rename}},
        ],
        "fieldConfig": {"defaults": {"custom": {"align": "auto", "cellOptions": {"type": "auto"}, "inspect": False},
                                     "color": {"mode": "thresholds"},
                                     "thresholds": {"mode": "absolute", "steps": [{"color": "text", "value": None}]}},
                        "overrides": overrides},
        "options": {"showHeader": True, "cellHeight": "sm", "footer": {"show": False, "reducer": ["sum"], "fields": ""}},
    }


def build() -> dict:
    X = 4
    panels = [
        text(3, (X, 0, 20, 2),
             "#### XGBoost fraud detection: CPU, GPU and FPGA\n"
             "Source: XGBoost energy and cost efficiency report (30 Nov 2026) · Alveo U50 ≈ from RD-FAXID, batches 1,000 and 10,000"),
        barchart(4, (X, 2, 10, 9), "Throughput", COLUMNS[1][0], "sishort", "predictions/s", True),
        barchart(5, (14, 2, 10, 9), "Median call latency", COLUMNS[0][0], "ms", "ms", True,
                 "Median of 30 calls. GPU includes the copies to and from the host; KV260 is the C call to the accelerator."),
        barchart(6, (X, 11, 10, 9), "Total energy per prediction", COLUMNS[3][0], "none", "µJ/prediction", True,
                 "Idle power included. Power scope: CPU and GPU package, KV260 U14 rail, Alveo U50 RD-FAXID design power."),
        barchart(7, (14, 11, 10, 9), "Energy efficiency", COLUMNS[4][0], "sishort", "predictions/s/W", True,
                 "10⁶ ÷ total energy in µJ per prediction."),
        barchart(8, (X, 20, 7, 9), "Mean active power", COLUMNS[2][0], "watt", "W", False,
                 "CPU and GPU package, KV260 U14 rail, Alveo U50 RD-FAXID design power."),
        barchart(9, (11, 20, 9, 9), "Cost efficiency", COLUMNS[5][0], "none", "predictions/s/US$", True,
                 "Throughput ÷ hardware price."),
        price_stat(10, (20, 20, 4, 9)),
        table(11, (X, 29, 20, 19)),
    ]
    return {
        "uid": "bitnet-acceleration", "title": "GPU-FPGA Acceleration", "tags": ["bitnet", "bitnet-results"],
        "editable": False, "schemaVersion": 39, "version": 1, "graphTooltip": 1,
        "time": {"from": "now-1h", "to": "now"}, "refresh": "", "timepicker": {}, "templating": {"list": []},
        "annotations": {"list": [{"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"}, "enable": False,
                                  "hide": True, "iconColor": "rgba(0, 211, 255, 1)", "name": "Annotations & Alerts",
                                  "type": "dashboard"}]},
        "links": [], "panels": panels,
    }


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", OUT)
