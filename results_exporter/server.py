"""Bitnet'in kayıtlı AI ve enerji sonuçları (Grafana panoları için), Prometheus metin biçiminde.

  GET /metrics        kayıtlı çalışma sonuçları (dosyalar değişirse yeniden kurulur)
  GET /room-metrics   odanın canlı sayıları (NetBox; 3B odanın üst bandıyla aynı hesap), bkz. room_metrics.py
  GET /thermal-metrics            canlı sıcaklık modeli (Prometheus), bkz. thermal.py
  GET /thermal/state              aynı modelin şu anki değerleri (JSON; 3B oda)
  GET /thermal/history?device=ID  bir cihazın son 24 saati (JSON; cihaz modalı), aynı modelden yeniden hesaplanır
  GET /thermal/bmc?device=ID      bir sunucunun IPMI sensörleri (JSON; cihaz modalının IPMI sekmesi), bkz. bmc.py
  GET /health

Sunucudaki SmartDC API'sinin /api/results/metrics ucunun bağımsız kopyasıdır; başka bir sunucuya bağlanmaz.
FPGA istasyonu (canlı) bu kopyada yoktur: bitnet_fpga_* seriler çıkmaz, o panolarda "veri yok" görünür.
"""
import http.server
import json
import urllib.parse

from config import RENEWABLE_ENGINE, RenewableEngineConfig
from results_metrics import results_metrics_text
import bmc
import room_metrics
import thermal

RENEWABLE = RenewableEngineConfig(**RENEWABLE_ENGINE)


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path.startswith("/thermal"):
            return self.thermal(path, urllib.parse.parse_qs(query))
        if self.path.split("?")[0] == "/metrics":
            body, ctype = results_metrics_text(RENEWABLE).encode("utf-8"), "text/plain; version=0.0.4; charset=utf-8"
        elif self.path.split("?")[0] == "/room-metrics":
            try:
                body, ctype = room_metrics.metrics_text().encode("utf-8"), "text/plain; version=0.0.4; charset=utf-8"
            except Exception as e:           # NetBox'a ulaşılamıyor: tarama başarısız sayılır, yanlış sayı yazılmaz
                self.send_error(503, "NetBox: %s" % type(e).__name__)
                return
        elif self.path == "/health":
            body, ctype = b"ok", "text/plain"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def thermal(self, path, q):
        try:
            if path == "/thermal-metrics":
                body, ctype = thermal.metrics_text().encode("utf-8"), "text/plain; version=0.0.4; charset=utf-8"
            elif path == "/thermal/state":
                body, ctype = json.dumps(thermal.state()).encode("utf-8"), "application/json"
            elif path == "/thermal/history":
                try:
                    dev = int(q.get("device", [""])[0])
                    hours = min(48.0, max(1.0, float(q.get("hours", ["24"])[0])))
                except ValueError:
                    return self.send_error(400, "device=<id>&hours=<1-48>")
                h = thermal.history(dev, hours=hours)
                if h is None:
                    return self.send_error(404, "device is off or has no power data")
                body, ctype = json.dumps(h).encode("utf-8"), "application/json"
            elif path == "/thermal/bmc":
                try:
                    dev = int(q.get("device", [""])[0])
                except ValueError:
                    return self.send_error(400, "device=<id>")
                b = bmc.state(dev)
                if b is None:
                    return self.send_error(404, "not a server")
                body, ctype = json.dumps(b, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8"
            else:
                return self.send_error(404)
        except Exception as e:               # NetBox'a ulaşılamıyor: yanlış sayı yazılmaz
            return self.send_error(503, "NetBox: %s" % type(e).__name__)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("0.0.0.0", 8300), Handler).serve_forever()
