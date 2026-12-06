"""AI Optimisation sayfasını (bitnet-ai.json) üretir: yalnızca Transformer sayfasındaki sonuçlar.

Kaynak: bitnet_transformer_v2.html ile aynı sayılar (Mariem, report_Section_10_5_Transformer_Benchmark.docx; Core 7 240H,
RTX 5060 Laptop; tek işlem ve 1.500'lük toplu iş). Veriyi results_exporter verir (bitnet_transformer_*,
data/device_selection.yaml `transformer_benchmark`). Eski bölümler (aisolutions, oda soğutma, D3.6 router) 2026-12-01'de
kaldırıldı (kullanıcı kararı). Sol menü sonradan bitnet_grafana_menu.py ile eklenir.

Kullanım:  python grafana/make_ai.py && python grafana/bitnet_grafana_menu.py
"""
import json
from pathlib import Path

import yaml

OUT = Path(__file__).parent / "bitnet-dashboards" / "bitnet-ai.json"
DS = {"type": "prometheus", "uid": "prometheus_ds"}
SPEC = yaml.safe_load((Path(__file__).parent.parent / "results_exporter" / "data" / "device_selection.yaml")
                      .read_text(encoding="utf-8"))["transformer_benchmark"]
# Kurulum renkleri Transformer sayfasıyla aynı (KCOL)
COLOUR = {"pc": "#0F766E", "oc": "#2DD4BF", "pg": "#6D28D9", "og": "#C084FC"}
SETUPS = [(s["id"], s["name"]) for s in SPEC["setups"]]


def key(v: float) -> str:
    """Grafana'nın değer eşlemesinde karşılaştırdığı metin (JS String(sayı)); dışa aktarım %.10g ile yazar."""
    v = float(f"{v:.10g}")
    return str(int(v)) if v.is_integer() else repr(v)


def mapping(values: list, dec: int) -> list:
    """Her değer → Transformer sayfasındaki metin (en-US ayırıcılar, sayfanın basamak sayısı); izleyicinin diline bağlı değil."""
    return [{"type": "value", "options": {key(v): {"text": f"{v:,.{dec}f}", "index": i} for i, v in enumerate(values)}}]


def targets(expr: str) -> list:
    """Kurulum başına bir sorgu: çubuklar sayfadaki satır sırasında kalır (Prometheus adları alfabetik sıralar)."""
    name, sel = expr.split("{", 1)
    return [{"datasource": DS, "refId": "ABCD"[i], "expr": f'max by (name) ({name}{{setup="{sid}",{sel})',
             "legendFormat": "{{name}}", "instant": True, "range": False, "format": "time_series"}
            for i, (sid, _) in enumerate(SETUPS)]


def bars(pid: int, grid: tuple, title: str, expr: str, values: list, dec: int, unit_text: str) -> dict:
    """Bir sütun = yatay çubuklar, bir çubuk = bir kurulum (sayfanın satır sırası ve renkleri)."""
    x, y, w, h = grid
    return {
        "id": pid, "type": "bargauge", "title": f"{title} ({unit_text})", "datasource": DS,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": targets(expr),
        "fieldConfig": {
            "defaults": {"unit": "none", "min": 0, "max": max(values) * 1.05, "mappings": mapping(values, dec),
                         "color": {"mode": "fixed", "fixedColor": "text"}},
            "overrides": [{"matcher": {"id": "byName", "options": name},
                           "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": COLOUR[sid]}}]}
                          for sid, name in SETUPS],
        },
        "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}, "orientation": "horizontal",
                    "displayMode": "basic", "valueMode": "color", "namePlacement": "left", "showUnfilled": True,
                    "sizing": "auto", "minVizWidth": 8, "minVizHeight": 16, "maxVizHeight": 300, "text": {"valueSize": 14}},
    }


def score(pid: int, grid: tuple, title: str, metric: str, text: str) -> dict:
    x, y, w, h = grid
    v = SPEC["test"][metric]
    return {
        "id": pid, "type": "stat", "title": title, "datasource": DS, "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": [{"datasource": DS, "refId": "A", "expr": f'max(bitnet_transformer_test_score{{metric="{metric}"}})',
                     "instant": True, "range": False}],
        "fieldConfig": {"defaults": {"unit": "none", "color": {"mode": "fixed", "fixedColor": "#0F766E"},
                                     "mappings": [{"type": "value", "options": {key(v): {"text": text, "index": 0}}}]},
                        "overrides": []},
        "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}, "orientation": "auto",
                    "textMode": "value", "colorMode": "value", "graphMode": "none", "justifyMode": "center",
                    "wideLayout": True, "showPercentChange": False},
    }


def col(part: str, field: str) -> list:
    return [s[part][field] for s in SPEC["setups"]]


def build() -> dict:
    X, W, H = 4, 10, 6
    B = SPEC["batch"]
    ppj = lambda part: [1e6 / v for v in col(part, "energy_uj")]       # sayfadaki gibi: 10⁶ ÷ µJ
    one = 'bitnet_transformer_{}{{{}}}'
    panels = [
        score(2, (X, 0, W, 4), "Accuracy", "accuracy", "97.60%"),
        score(3, (X + W, 0, W, 4), "ROC-AUC", "roc_auc", "0.978"),
        # Sol: tek işlem (sayfanın "1" düğmesi); sağ: 1.500'lük toplu iş — sayfadaki tablo sütunlarıyla aynı
        bars(4, (X, 4, W, H), "Single transaction · median time", one.format("latency_microseconds", 'quantile="0.5"'),
             col("one", "median_us"), 2, "µs"),
        bars(5, (X, 4 + H, W, H), "Single transaction · P99", one.format("latency_microseconds", 'quantile="0.99"'),
             col("one", "p99_us"), 2, "µs"),
        bars(6, (X, 4 + 2 * H, W, H), "Single transaction · energy", one.format("energy_microjoules", 'batch="1"'),
             col("one", "energy_uj"), 0, "µJ / pred."),
        bars(7, (X, 4 + 3 * H, W, H), "Single transaction · per joule", one.format("predictions_per_joule", 'batch="1"'),
             ppj("one"), 0, "pred. / J"),
        bars(8, (X + W, 4, W, H), "Batch of 1,500 · time", one.format("batch_milliseconds", f'batch="{B}"'),
             col("big", "median_ms"), 3, "ms"),
        bars(9, (X + W, 4 + H, W, H), "Batch of 1,500 · speed", one.format("predictions_per_second", f'batch="{B}"'),
             col("big", "per_second"), 0, "pred/s"),
        bars(10, (X + W, 4 + 2 * H, W, H), "Batch of 1,500 · energy", one.format("energy_microjoules", f'batch="{B}"'),
             col("big", "energy_uj"), 2, "µJ / pred."),
        bars(11, (X + W, 4 + 3 * H, W, H), "Batch of 1,500 · per joule",
             one.format("predictions_per_joule", f'batch="{B}"'), ppj("big"), 0, "pred. / J"),
    ]
    return {
        "uid": "bitnet-ai", "title": "AI Optimisation", "tags": ["bitnet", "bitnet-results"],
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
