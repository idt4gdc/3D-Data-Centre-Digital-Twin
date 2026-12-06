# Project KPIs panosunu (bitnet-kpis) üretir: yalnızca odanın canlı modelinden yapılabilen KPI'lar (3B oda ve Overview ile aynı
# seriler; eski "Project Studies" içeriği 2026-12-01'de kullanıcının isteğiyle kaldırıldı). Değişken/zaman ayarları mevcut dosyadan
# korunur. Sonra bitnet_grafana_menu.py çalıştırılır:
#   python grafana/make_kpis.py && python grafana/bitnet_grafana_menu.py
import json, copy
from pathlib import Path
HERE = Path(__file__).resolve().parent / "bitnet-dashboards"
src = json.load(open(HERE / "bitnet-kpis.json", encoding="utf-8"))
DS = {"type": "prometheus", "uid": "prometheus_ds"}
D = '{dc="$dc"}'
pid = [3]
def nid():
    pid[0] += 1; return pid[0]
def text(md, y):
    return {"id": nid(), "type": "text", "title": "", "transparent": True, "gridPos": {"h": 2, "w": 20, "x": 4, "y": y},
            "options": {"mode": "markdown", "content": md}}
def stat(title, exprs, x, y, w, unit, color, dec, desc, h=4, legend=None, graph="area", thresholds=None, textmode="value"):
    fc = {"defaults": {"unit": unit, "decimals": dec, "color": {"mode": "fixed", "fixedColor": color}}, "overrides": []}
    if thresholds:
        fc["defaults"]["color"] = {"mode": "thresholds"}
        fc["defaults"]["thresholds"] = {"mode": "absolute", "steps": thresholds}
    tg = [{"refId": chr(65 + i), "datasource": DS, "expr": e, "legendFormat": (legend or [""] * len(exprs))[i]} for i, e in enumerate(exprs)]
    return {"id": nid(), "type": "stat", "title": title, "description": desc, "datasource": DS,
            "gridPos": {"h": h, "w": w, "x": x, "y": y}, "fieldConfig": fc, "targets": tg,
            "options": {"colorMode": "value", "graphMode": graph, "textMode": textmode, "justifyMode": "center", "orientation": "auto",
                        "wideLayout": True, "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}}}
PUE24 = f'avg_over_time(dc:pue:ratio{D}[24h])'
CO2 = f'dc:carbon_emissions_kg_per_hour:sum{D}'
INLET = f'dc_device_inlet_temp_celsius{D}'
panels = [
    text("#### Energy & carbon", 2),
    stat("PUE · 24 h", [PUE24], 4, 4, 5, "none", "#22d3ee", 2,
         "Power usage effectiveness (ISO/IEC 30134-2): facility power ÷ IT power, mean of the last 24 h. Same model as the 3D room."),
    stat("DCiE · 24 h", [f'100 / {PUE24}'], 9, 4, 5, "percent", "#38bdf8", 1,
         "Data centre infrastructure efficiency: IT power ÷ facility power = 1 ÷ PUE, mean of the last 24 h."),
    stat("CUE · 24 h", [f'sum by (dc) (avg_over_time({CO2}[24h])) / sum by (dc) (avg_over_time(dc_it_power_kw{D}[24h]))'], 14, 4, 5, "suffix: kg CO₂/kWh", "#a78bfa", 3,
         "Carbon usage effectiveness (ISO/IEC 30134-8): CO₂ of the facility ÷ IT energy, last 24 h.", graph="none"),
    stat("CEF", [f'dc:grid_carbon_intensity_kg_per_kwh:avg{D}'], 19, 4, 5, "suffix: kg CO₂/kWh", "#94a3b8", 3,
         "Carbon emission factor of the grid electricity (Türkiye, NetBox location field co2_kg_per_kwh).", graph="none"),
    stat("CO₂ rate", [CO2], 4, 8, 7, "suffix: kg/h", "#f59e0b", 1,
         "Facility power × grid emission factor, now. Same number as the 3D room's Carbon band."),
    stat("CO₂ per day", [f'{CO2} * 24'], 11, 8, 7, "suffix: kg", "#f59e0b", 0,
         "CO₂ rate × 24 h at the current load (as the 3D room's Carbon band)."),
    stat("CO₂ per year", [f'{CO2} * 8.76'], 18, 8, 6, "suffix: t", "#f59e0b", 1,
         "CO₂ rate × 8,760 h at the current load (as the 3D room's Carbon band)."),
    text("#### IT capacity", 12),
    stat("Average utilization", [f'avg(dc_device_utilization_percent{D})'], 4, 14, 5, "percent", "#2dd4bf", 0,
         "Mean NetBox utilization_pct of the devices that are on (same scope as the 3D Utilization filter)."),
    stat("Power capacity used", [f'100 * sum(dc_it_power_kw{D}) / sum(dc_max_draw_kw{D})'], 9, 14, 5, "percent", "#73BF69", 1,
         "IT load of the devices that are on ÷ max draw (NetBox maximum_draw) of all installed devices."),
    stat("Devices", [f'sum(dc_devices{{dc="$dc",state="{s}"}})' for s in ("on", "off", "out_of_service")], 14, 14, 10, "none", "#d7dee9", 0,
         "Devices with a rated power, by NetBox status (same scope as the 3D room band).", legend=["On", "Off", "Out of service"],
         graph="none", textmode="value_and_name"),
    text("#### Cooling", 18),
    stat("RCI HI", [f'100 * (1 - sum(clamp_min({INLET} - 27, 0)) / (count({INLET}) * (32 - 27)))'], 4, 20, 5, "percent", "#22c55e", 1,
         "Rack Cooling Index, high side (Herrlin): inlet air above the ASHRAE recommended 27 °C, scaled to the allowable 32 °C. 100 % = no device above 27 °C.", graph="none"),
    stat("RCI LO", [f'100 * (1 - sum(clamp_min(18 - {INLET}, 0)) / (count({INLET}) * (18 - 15)))'], 9, 20, 5, "percent", "#22c55e", 1,
         "Rack Cooling Index, low side (Herrlin): inlet air below the ASHRAE recommended 18 °C, scaled to the allowable 15 °C. 100 % = no device below 18 °C.", graph="none"),
    stat("Max inlet", [f'max({INLET})'], 14, 20, 5, "celsius", "#22c55e", 1,
         "Hottest device inlet air (live thermal model). ASHRAE recommended limit 27 °C.",
         thresholds=[{"color": "#22c55e", "value": None}, {"color": "#f59e0b", "value": 27}, {"color": "#ef4444", "value": 32}], graph="none"),
]
dt = {"id": nid(), "type": "bargauge", "title": "Rack ΔT", "description": "Mean exhaust minus mean inlet of each rack's running devices (live thermal model).",
      "datasource": DS, "gridPos": {"h": 4, "w": 5, "x": 19, "y": 20},
      "targets": [{"refId": "A", "datasource": DS, "expr": f'dc_rack_delta_t_celsius{D}', "legendFormat": "{{rack}}"}],
      "fieldConfig": {"defaults": {"unit": "celsius", "decimals": 1, "min": 0, "max": 15, "color": {"mode": "fixed", "fixedColor": "#fb923c"}}, "overrides": []},
      "options": {"orientation": "horizontal", "displayMode": "basic", "showUnfilled": True, "valueMode": "color", "namePlacement": "left",
                  "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}}}
panels.append(dt)
SITE_BAR = {"id": 3, "type": "text", "title": "", "transparent": True, "gridPos": {"h": 2, "w": 20, "x": 4, "y": 0},
            "options": {"mode": "html", "content": ""}}   # içeriğini bitnet_grafana_menu.py yazar (Site çubuğu)
MENU = [p for p in src["panels"] if p["id"] == 1]


def write(uid, body, templating):
    d = {k: copy.deepcopy(v) for k, v in src.items() if k != "panels"}
    d["uid"] = uid
    d["templating"] = templating
    d["panels"] = MENU + [copy.deepcopy(SITE_BAR)] + body
    open(HERE / f"{uid}.json", "w", encoding="utf-8").write(json.dumps(d, indent=2, ensure_ascii=False) + "\n")


BITNET_TPL = {"list": [{"name": "dc", "label": "Site", "type": "custom", "hide": 2, "query": "IDT-bitnet room : idt-bitnet",
                        "current": {"selected": True, "text": "IDT-bitnet room", "value": "idt-bitnet"},
                        "options": [{"selected": True, "text": "IDT-bitnet room", "value": "idt-bitnet"}],
                        "includeAll": False, "multi": False, "skipUrlSync": False}]}
write("bitnet-kpis", panels, BITNET_TPL)

# UK konumları: ortağın canlı ikizinin gönderdiklerinden yapılabilen KPI'lar (twin_mqtt /metrics, Overview'un UK panolarıyla aynı seriler).
# Tesis gücü, hava sıcaklığı ve rack anma gücü gönderilmediği için PUE / DCiE / CUE / RCI / kapasite kullanımı YOK.
# Düğüm ve iş sayıları Scheduler API'ye gönderilen işlerle değişir; boşta 0 görünür (hepsinde aynı kutular).
L = '{location="$location"}'
def lp(extra):
    return '{location="$location",' + extra + '}'
def uk_panels():
    pid[0] = 3
    nv = "Not connected"
    def st(*a, **k):
        p = stat(*a, **k); p["fieldConfig"]["defaults"]["noValue"] = nv; return p
    IT = "idt_location_power_kw" + lp('kind="it"')
    CO2H = f'idt_location_carbon_kg_per_hour{L}'
    def util(pool):
        sel = lp(f'pool="{pool}"')
        return f"100 * idt_location_nodes_busy{sel} / idt_location_nodes_total{sel}"
    return [
        text("#### Energy & carbon", 2),
        st("IT power", [IT], 4, 4, 5, "suffix: kW", "#22d3ee", 1, "IT power of the hall: sum of the rack powers sent by the live twin."),
        st("Carbon rate", [CO2H], 9, 4, 5, "suffix: kg/h", "#f59e0b", 1, "CO₂ per hour, as sent by the live twin."),
        st("Carbon intensity", [f'sum({CO2H}) / sum({IT})'], 14, 4, 5, "suffix: kg CO₂/kWh", "#a78bfa", 3,
           "CO₂ per hour ÷ IT power (live twin). The twin sends no facility power, so this is per IT kWh.", graph="none"),
        st("Energy", [f'idt_location_energy_mwh{L}'], 19, 4, 5, "suffix: MWh", "#38bdf8", 2, "Energy counter sent by the live twin.", graph="none"),
        st("Carbon", [f'idt_location_carbon_tonnes{L}'], 4, 8, 20, "suffix: t CO₂", "#f59e0b", 2, "Carbon counter sent by the live twin.", graph="none"),
        text("#### IT capacity", 12),
        st("CPU nodes busy", [util("cpu")], 4, 14, 5, "percent", "#2dd4bf", 1, "Busy CPU nodes ÷ CPU nodes in the hall (live twin; changes with the jobs sent through the scheduler)."),
        st("GPU nodes busy", [util("gpu")], 9, 14, 5, "percent", "#73BF69", 1, "Busy GPU nodes ÷ GPU nodes in the hall (live twin; changes with the jobs sent through the scheduler)."),
        st("Jobs", ["idt_location_jobs" + lp('state="running"'), "idt_location_jobs" + lp('state="pending"')], 14, 14, 10, "none", "#d7dee9", 0,
           "Jobs in the hall by state (live twin; jobs are sent through the scheduler).", legend=["Running", "Pending"], graph="none", textmode="value_and_name"),
        text("#### Cooling", 18),
        st("Coolant supply", [f'idt_location_coolant_supply_celsius{L}'], 4, 20, 7, "celsius", "#3b82f6", 1, "Coolant supply temperature (live twin)."),
        st("Coolant ΔT", [f'sum(idt_location_coolant_return_max_celsius{L}) - sum(idt_location_coolant_supply_celsius{L})'], 11, 20, 7, "celsius", "#fb923c", 1,
           "Highest coolant return minus supply temperature (live twin)."),
        st("Pump share", [f'100 * sum(idt_location_pump_power_kw{L}) / sum({IT})'], 18, 20, 6, "percent", "#94a3b8", 2,
           "CDU pump power ÷ IT power (live twin). Only the pumps: the twin sends no other cooling power."),
    ]

for site in ("london", "reading", "edinburgh"):
    tpl = {"list": [{"name": "location", "type": "constant", "hide": 2, "query": site, "label": "",
                     "current": {"text": site, "value": site}, "options": [{"selected": True, "text": site, "value": site}], "skipUrlSync": True}]}
    write(f"bitnet-kpis-{site}", uk_panels(), tpl)
