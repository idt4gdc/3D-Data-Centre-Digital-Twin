"""UK salonlarının (London, Reading, Edinburgh) canlı verisi: ortağın MQTT broker'ına bağlanır, her sistemin
EN SON durumunu bellekte tutar ve salt okunur JSON olarak verir. Geçmiş saklanmaz.

  GET /health
  GET /metrics               Prometheus: idt_location_up, idt_location_power_kw (yalnızca ikizin bildirdikleri)
  GET /locations/<id>/state   id: london | reading | edinburgh
  GET /locations/<id>/racks/<n>   bir kabinin ayrıntısı (3B salonda kabine tıklanınca): güç, CDU, işteki düğümler,
                                  sunucu listesi olan salonda (London) sunucular U sırasıyla

Broker adresi, kullanıcı ve şifre yalnızca ortam değişkenlerinden gelir (.env → docker-compose): MQTT_URL
(mqtts://host:8883), MQTT_USERNAME, MQTT_PASSWORD. Bu servis broker'dan yalnızca okur, hiçbir şey yayınlamaz,
ve compose ağı dışına port açmaz; tarayıcı ona twin3d sunucusunun /twin/ yolundan ulaşır.
"""

import http.server
import json
import logging
import os
import re
import threading
import time
from urllib.parse import urlparse

from exadigit import GPM_TO_LPM, NODES_PER_RACK, RACKS_PER_CDU, MqttTwin

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("twin_mqtt")

HERE = os.path.dirname(os.path.abspath(__file__))
LOCATIONS = {x["id"]: x for x in json.load(open(os.path.join(HERE, "locations.json"), encoding="utf-8"))}
URL = os.environ.get("MQTT_URL", "").strip()
USER = os.environ.get("MQTT_USERNAME", "").strip()
PASSWORD = os.environ.get("MQTT_PASSWORD", "")

TWINS = {i: MqttTwin(loc["system"]) for i, loc in LOCATIONS.items()}


def broker(url):
    p = urlparse(url)
    if p.scheme not in ("mqtt", "mqtts") or not p.hostname:
        raise ValueError("MQTT_URL must be mqtts://host:port or mqtt://host:port")
    tls = p.scheme == "mqtts"
    return p.hostname, p.port or (8883 if tls else 1883), tls


def start():
    """Her sistem için bir bağlantı (kendi iş parçacığında; kopunca paho yeniden dener)."""
    if not URL:
        log.warning("MQTT_URL is empty: no broker to connect to")
        return
    host, port, tls = broker(URL)
    log.info("MQTT broker %s:%s (tls=%s, user=%s)", host, port, tls, "set" if USER else "none")  # şifre yazılmaz
    for i, twin in TWINS.items():
        threading.Thread(target=twin.connect, args=(host, port, tls, USER, PASSWORD), daemon=True, name=i).start()


def state_of(loc_id):
    loc, twin = LOCATIONS[loc_id], TWINS[loc_id]
    st = twin.state
    out = {
        "id": loc_id, "name": loc["name"], "system": loc["system"], "broker": urlparse(URL).hostname if URL else None,
        "status": twin.status, "error": twin.error, "now": time.time(),
        "last_message": st.last_message, "sim_id": st.sim_id, "sim_state": st.sim.get("state"),
    }
    if not st.power:                       # güç mesajı gelene kadar kabin sayısı bilinmez
        out.update(racks=[], rack_count=0, cdus=0, kpis={})
        return out
    n = st.rack_count()
    running = st.rack_nodes_running()
    racks = []
    for r in range(n):
        info = st.rack_info(r, loc["gpu_cdus"])
        racks.append({"i": r, "name": info["name"], "cdu": r // RACKS_PER_CDU + 1, "gpu": bool(info["gpu"]),
                      # ortağın kabin konusundan (boştaki sunucular dahil); gelmediyse boş, tahmin edilmez
                      "power_kw": st.rack_power.get(r), "nodes_running": running.get(r, 0)})
    pumps = [c.get("pump_kw") for c in st.cdus.values() if isinstance(c.get("pump_kw"), (int, float))]
    s = st.summary(1)
    kpis = {
        "it_power_kw": s["it_power_kw"], "supply_temp_c": s["supply_temp_c"], "max_return_temp_c": s["max_return_temp_c"],
        "jobs_running": s["jobs_running"], "jobs_pending": s["jobs_pending"], "energy_mwh": s["energy_mwh"],
        "carbon_t": s["carbon_t"], "carbon_kg_per_hour": s["carbon_kg_per_hour"],
        "pumps_kw": sum(pumps) if pumps else None, "cdus_reporting": len(st.cdus),
    }
    for pool, gpu in (("cpu", False), ("gpu", True)):
        idx = [r["i"] for r in racks if r["gpu"] == gpu]
        kpis[f"{pool}_nodes_running"] = sum(running.get(i, 0) for i in idx)
        total = sum(len(st.rack_info(i, loc["gpu_cdus"])["servers"]) for i in idx) if st.hall else loc.get(f"{pool}_nodes")
        kpis[f"{pool}_nodes_total"] = total or None
    out.update(racks=racks, rack_count=n, cdus=n // RACKS_PER_CDU, kpis=kpis)
    return out


def rack_of(loc_id, r):
    """Tek kabin: state_of'taki satır + sunucu listesi (yalnızca salon dosyası olan London'da; Reading / Edinburgh
    için gönderilmedi). Düğüm n kabin n // 16'nın n % 16. yuvasıdır (ortağın düğüm sırası); işteki düğüm %100'de
    (kılavuz 2.4), diğerleri boşta. Güç kümesi yoksa ya da kabin numarası salonda yoksa None."""
    loc, st = LOCATIONS[loc_id], TWINS[loc_id].state
    if not st.power or not 0 <= r < st.rack_count():
        return None
    info = st.rack_info(r, loc["gpu_cdus"])
    running = st.running_nodes()
    servers = []
    for slot, srv in enumerate(info["servers"]):
        job = running.get(r * NODES_PER_RACK + slot)
        servers.append({"name": srv["name"], "u": srv["u"], "u_height": srv["u_height"], "model": srv["model"],
                        "busy": job is not None, "job": job[0] if job else None})
    return {"id": loc_id, "i": r, "name": info["name"], "cdu": r // RACKS_PER_CDU + 1, "gpu": bool(info["gpu"]),
            "u_height": info["u_height"], "power_kw": st.rack_power.get(r),
            "nodes_running": st.rack_nodes_running().get(r, 0), "nodes_total": len(servers) or None,
            "servers": sorted(servers, key=lambda x: -x["u"])}


STALE_S = 30   # bu kadar süredir mesaj gelmediyse konum "bağlı değil" sayılır


# Prometheus metrikleri: (ad, yardım metni). Hepsi ikizin gönderdiği değerlerdir; konumun kpis'i 3B salon bandıyla aynı
# state_of() hesabından gelir, böylece aynı büyüklük her yerde aynı sayıyı verir. Tesis gücü / hava soğutması
# gönderilmediği için PUE yazılmaz. Maliyet ve PFLOPS birimleri kılavuzda net olmadığı için yazılmaz.
LOC_METRICS = (
    ("idt_location_coolant_supply_celsius", "it_power", "supply_temp_c", "Coolant supply temperature as the twin sends it."),
    ("idt_location_coolant_return_max_celsius", "it_power", "max_return_temp_c", "Highest CDU coolant return temperature as the twin sends it."),
    ("idt_location_pump_power_kw", "kpis", "pumps_kw", "Sum of the CDU pump powers the twin sends."),
    ("idt_location_cdus_reporting", "kpis", "cdus_reporting", "CDUs that have sent a message."),
    ("idt_location_energy_mwh", "kpis", "energy_mwh", "Energy since the simulation started, as the twin sends it."),
    ("idt_location_carbon_tonnes", "kpis", "carbon_t", "Carbon since the simulation started, as the twin sends it."),
    ("idt_location_carbon_kg_per_hour", "kpis", "carbon_kg_per_hour", "Carbon rate from the change of the twin's carbon total (same as the 3D room band)."),
)
CDU_METRICS = (
    ("idt_cdu_power_kw", "power_kw", 1.0, "CDU power as the twin sends it."),
    ("idt_cdu_loss_kw", "loss_kw", 1.0, "CDU loss as the twin sends it."),
    ("idt_cdu_supply_celsius", "supply_temp_c", 1.0, "CDU coolant supply temperature as the twin sends it."),
    ("idt_cdu_return_celsius", "return_temp_c", 1.0, "CDU coolant return temperature as the twin sends it."),
    ("idt_cdu_flow_lpm", "flow_gpm", GPM_TO_LPM, "CDU coolant flow (sent in gal/min, written in L/min)."),
    ("idt_cdu_pump_kw", "pump_kw", 1.0, "CDU pump power as the twin sends it."),
)


def _isnum(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and v not in (float("inf"), float("-inf"))


def metrics_text():
    """Prometheus için: konum bağlı mı ve ikizin bildirdikleri (IT gücü, soğutucu sıcaklıkları, pompalar, işler, node'lar,
    enerji, karbon, CDU'lar). Bağlantı yoksa ya da 30 sn'dir mesaj gelmediyse o konum için yalnızca up=0 yazılır."""
    now = time.time()
    fams: dict[str, tuple[str, list[str]]] = {}

    def add(name, help_, labels, value):
        if _isnum(value):
            fams.setdefault(name, (help_, []))[1].append(f"{name}{{{labels}}} {float(value):.10g}")

    up = []
    for loc_id, loc in LOCATIONS.items():
        twin = TWINS[loc_id]
        st = twin.state
        ok = twin.status == "ok" and st.last_message is not None and now - st.last_message < STALE_S
        labels = f'location="{loc_id}",name="{loc["name"]}"'
        up.append(f"idt_location_up{{{labels}}} {1 if ok else 0}")
        if not ok:
            continue
        add("idt_location_power_kw", "Location IT power as the twin sends it (kind it).", labels + ',kind="it"',
            st.power.get("it_power_kw"))
        kpis = state_of(loc_id).get("kpis") or {}
        for name, src, key, help_ in LOC_METRICS:
            add(name, help_, labels, (st.power if src == "it_power" else kpis).get(key))
        for state in ("running", "pending", "completed"):
            add("idt_location_jobs", "Jobs on the twin by state, as it sends them.", labels + f',state="{state}"',
                st.system_stats.get(f"jobs_{state}"))
        for pool in ("cpu", "gpu"):
            add("idt_location_nodes_busy", "Nodes running a job (from the twin's rack messages).", labels + f',pool="{pool}"',
                kpis.get(f"{pool}_nodes_running"))
            add("idt_location_nodes_total", "Nodes in the hall.", labels + f',pool="{pool}"', kpis.get(f"{pool}_nodes_total"))
        for cdu, c in sorted(st.cdus.items()):
            for name, key, factor, help_ in CDU_METRICS:
                v = c.get(key)
                add(name, help_, labels + f',cdu="{cdu}"', v * factor if _isnum(v) else None)
    out = ["# HELP idt_location_up 1 when the live twin is connected and sent a message in the last 30 s",
           "# TYPE idt_location_up gauge", *up]
    for name, (help_, lines) in fams.items():
        out += [f"# HELP {name} {help_}", f"# TYPE {name} gauge", *lines]
    return "\n".join(out) + "\n"


class Handler(http.server.BaseHTTPRequestHandler):
    def reply(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/health":
            return self.reply(200, {"ok": True})
        if path == "/metrics":
            body = metrics_text().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        m = re.fullmatch(r"/locations/([a-z]+)/state", path)
        if m and m.group(1) in LOCATIONS:
            return self.reply(200, state_of(m.group(1)))
        m = re.fullmatch(r"/locations/([a-z]+)/racks/(\d{1,4})", path)
        if m and m.group(1) in LOCATIONS:
            rack = rack_of(m.group(1), int(m.group(2)))
            return self.reply(200, rack) if rack else self.reply(404, {"error": "rack not found"})
        self.reply(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        pass  # istek satırı bile gerekmiyor; hatalar log'a ayrıca yazılır


if __name__ == "__main__":
    start()
    http.server.ThreadingHTTPServer(("0.0.0.0", 8200), Handler).serve_forever()
