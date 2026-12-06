"""Serves the Bitnet 3D pages on localhost and proxies read-only NetBox API calls.

The NetBox token is read from the environment (NETBOX_TOKEN). It is never written to a
file and never sent to the browser: the browser calls /netbox/api/... on this server, and
this server adds the Authorization header when it forwards the request to NetBox.

Normally started by the docker-compose.yml in the project root (service "twin3d"), which sets
both variables from the root .env. To run it by hand instead:

    set NETBOX_TOKEN=nbt_<API_KEY>.<API_TOKEN>   (PowerShell: $env:NETBOX_TOKEN = "nbt_...")
    NetBox 4.x v2 token format: NETBOX_API_KEY and NETBOX_API_TOKEN from the root .env joined
    as above; the plain token alone is rejected with 403.
    set NETBOX_URL=http://127.0.0.1:8091     (optional, default below)
    python netbox_server.py --port 8100

Then open http://localhost:8100/twin3d/  (Bitnet salonu 3D, three.js)
"""

import argparse
import http.server
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
NETBOX = os.environ.get("NETBOX_URL", "http://127.0.0.1:8091").rstrip("/")
TOKEN = os.environ.get("NETBOX_TOKEN", "")
PROXY_PREFIX = "/netbox/"
# UK halls' live data (twin_mqtt service, read-only). Only the state and the rack detail of the three known locations are open.
TWIN = os.environ.get("TWIN_URL", "").rstrip("/")
TWIN_PREFIX = "/twin/"
TWIN_PATH = re.compile(r"/locations/(london|reading|edinburgh)/(state|racks/\d{1,4})")
# Bitnet odasının canlı sıcaklık modeli (results_exporter/thermal.py). Yalnızca iki salt okunur yol açık.
THERMAL = os.environ.get("THERMAL_URL", "").rstrip("/")
THERMAL_PREFIX = "/thermal/"
THERMAL_QUERY = re.compile(r"device=\d{1,9}(&hours=\d{1,2})?")
# Grafana (Forecasting / Scheduling panoları), alt yol /grafana/. Ziyaretçiler yalnızca izleyici: yönetim ve giriş yolları
# kapalı, POST yalnızca panoların veri sorgusu için açık (Grafana salt okunur veritabanı kullanıcısıyla bağlanır).
GRAFANA = os.environ.get("GRAFANA_URL", "").rstrip("/")
GRAFANA_PREFIX = "/grafana/"
GRAFANA_DENY = ("/grafana/login", "/grafana/logout", "/grafana/admin", "/grafana/api/admin", "/grafana/api/user",
                "/grafana/api/auth", "/grafana/api/serviceaccounts", "/grafana/api/access-control", "/grafana/api/org",
                "/grafana/api/teams", "/grafana/api/users", "/grafana/api/snapshots", "/grafana/api/live")
GRAFANA_POST = ("/grafana/api/ds/query",)
# Grafana'nın tarayıcı ölçümleri (telemetri): iletilmez, gövde okunup 204 dönülür; yoksa panoda "POST not allowed" uyarısı çıkar
GRAFANA_SINK = ("/grafana/api/frontend-metrics",)
GRAFANA_FWD = ("accept", "accept-language", "content-type", "if-none-match", "if-modified-since", "x-grafana-org-id",
               "x-dashboard-uid", "x-panel-id", "x-plugin-id", "x-datasource-uid", "x-grafana-device-id")
GRAFANA_BACK = ("content-type", "cache-control", "etag", "last-modified", "location", "content-disposition")


# Ortağın zamanlayıcısının REST API'si (partner/scheduler/app.py), alt yol /scheduler/ → SCHEDULER_URL/.
# Okumalar (GET) herkese açık; yazmalar (iş gönderme / silme) X-API-Key ister ve anahtarı zamanlayıcının kendisi
# doğrular. Zamanlayıcı anahtar boşken yazmaları HERKESE açar; bu yüzden SCHEDULER_WRITES boşsa (compose'da
# SCHEDULER_API_KEY tanımlı değilse) bu sunucu yazmaları hiç iletmez (kapalı varsayılan). Anahtarın kendisi bu
# konteynere gelmez, yalnızca "tanımlı mı" bilgisi gelir.
SCHEDULER = os.environ.get("SCHEDULER_URL", "").rstrip("/")
SCHEDULER_WRITES = bool(os.environ.get("SCHEDULER_WRITES", "").strip())
SCHEDULER_PREFIX = "/scheduler/"
# Tarayıcının gördüğü önek (uygulama bir alt yolda yayınlanıyorsa, ör. /bitnet/scheduler). Zamanlayıcı /docs ve
# openapi.json bağlantılarını bununla kurar; yönlendirme adresleri de bununla öneklenir.
def public_prefix(value):
    """"/bitnet/scheduler/" → "/bitnet/scheduler"; boş ya da güvensiz karakterli değer → "/scheduler"."""
    p = "/" + (value or "").strip().strip("/")
    return p if re.fullmatch(r"(/[A-Za-z0-9._-]+)+", p) and ".." not in p else "/scheduler"


SCHEDULER_PUBLIC_PREFIX = public_prefix(os.environ.get("SCHEDULER_PUBLIC_PREFIX", "/scheduler"))
# Açık yollar (öneki çıkarılmış hâliyle): GET için okuma uçları ve Swagger belgeleri, yazma için yalnızca iş uçları.
SCHEDULER_GET = re.compile(r"/api/(jobs|schedule|grid|health)|/docs|/docs/oauth2-redirect|/redoc|/openapi\.json")
SCHEDULER_WRITE = {"POST": ("/api/jobs", "/api/jobs/batch"), "DELETE": ("/api/jobs",)}
SCHEDULER_FWD = ("accept", "accept-language", "content-type", "x-api-key")
SCHEDULER_BACK = ("content-type", "cache-control", "location")
SCHEDULER_MAX_BODY = 256 * 1024   # nginx örneğindeki client_max_body_size 256k


def scheduler_route(method, path, writes_enabled):
    """/scheduler/... isteği için karar: (hedef yol, None) ya da (None, (HTTP kodu, hata metni)).
    Ağ yok; birim testleri bunu doğrudan çağırır."""
    if path == "/scheduler":
        path = "/scheduler/docs"
    rest = path[len(SCHEDULER_PREFIX) - 1:]
    if ".." in rest or "//" in rest or "\\" in rest or "%" in rest:
        return None, (404, "Path not open")
    if method == "GET":
        if SCHEDULER_GET.fullmatch(rest):
            return rest, None
        return None, (404, "Path not open")
    allowed = SCHEDULER_WRITE.get(method, ())
    if rest not in allowed:
        return None, (405, "%s not allowed on this path" % method)
    if not writes_enabled:
        # Zamanlayıcıda anahtar yok = yazmalar korumasız; dışarıdan gelen yazma iletilmez.
        return None, (403, "Writes are disabled: SCHEDULER_API_KEY is not set on this server")
    return rest, None


class RateLimiter:
    """Yalnızca yazmalar (POST / DELETE) için, anahtar denemelerine karşı. Okumalar sınırlanmaz: Docker köprüsü
    arkasında bütün istemciler aynı IP'den (172.18.0.1) görünür, okuma sınırı herkesi birden kilitlerdi.
    İstemci IP'si başına jeton kovası: dakikada `per_minute` istek, `burst` kadar ani istek (nginx limit_req
    rate=30r/m burst=20 nodelay benzeri). İş parçacığı güvenli; saat testler için dışarıdan verilebilir."""

    def __init__(self, per_minute=30, burst=20, clock=None, max_clients=10000):
        import threading
        import time
        self.rate = per_minute / 60.0
        self.capacity = float(burst + 1)
        self.clock = clock or time.monotonic
        self.max_clients = max_clients
        self.buckets = {}
        self.lock = threading.Lock()

    def allow(self, key):
        now = self.clock()
        with self.lock:
            if len(self.buckets) >= self.max_clients:   # bellek sınırı: dolmuş (boşta) kovaları at
                full = [k for k, (t, ts) in self.buckets.items()
                        if t + (now - ts) * self.rate >= self.capacity]
                for k in full:
                    del self.buckets[k]
                if len(self.buckets) >= self.max_clients:
                    self.buckets.clear()
            tokens, last = self.buckets.get(key, (self.capacity, now))
            tokens = min(self.capacity, tokens + (now - last) * self.rate)
            if tokens < 1.0:
                self.buckets[key] = (tokens, now)
                return False
            self.buckets[key] = (tokens - 1.0, now)
            return True


_scheduler_limit = RateLimiter()


def scheduler_location(value):
    """Zamanlayıcının yönlendirme adresi iç ağ adını (partner-scheduler:8080) dışarı sızdırmasın."""
    if not value:
        return None
    if SCHEDULER and value.startswith(SCHEDULER):
        return SCHEDULER_PUBLIC_PREFIX + value[len(SCHEDULER):]
    if value.startswith("/") and not value.startswith("//"):
        return SCHEDULER_PUBLIC_PREFIX + value   # zamanlayıcının kök yolu, dışarıdaki önekin altında
    if "://" in value or value.startswith("//"):
        return None    # başka bir mutlak adres: iletilmez
    return value


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_grafana_open = urllib.request.build_opener(_NoRedirect).open
# Only the read-only DCIM endpoints the 3D page needs.
ALLOWED_API = ("/api/dcim/racks/", "/api/dcim/devices/", "/api/dcim/device-types/", "/api/dcim/locations/",
               "/api/dcim/power-ports/")
# Only these folders are served; the rest of the project (data, config, .env-like files) is not.
SERVED_DIRS = ("/pages/", "/twin3d/")


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def guess_type(self, path):
        # Some pages have no <meta charset>; without a charset header the browser falls back to
        # windows-1252 and Turkish text breaks. All served text files are UTF-8.
        ctype = super().guess_type(path)
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            return ctype + "; charset=utf-8"
        return ctype

    def send_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":   # HEAD yanıtında gövde olmaz
            self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith(PROXY_PREFIX):
            return self.proxy()
        if path.startswith(TWIN_PREFIX):
            return self.twin_proxy(path[len(TWIN_PREFIX) - 1:])
        if path.startswith(THERMAL_PREFIX):
            return self.thermal_proxy(path[len(THERMAL_PREFIX) - 1:], urllib.parse.urlsplit(self.path).query)
        if path.startswith(GRAFANA_PREFIX) or path == "/grafana":
            return self.grafana_proxy("GET")
        if path.startswith(SCHEDULER_PREFIX) or path == "/scheduler":
            return self.scheduler_proxy("GET")
        if path in ("/", ""):
            self.send_response(302)
            self.send_header("Location", "twin3d/")  # göreli: alt yolda yayınlansa da doğru yere gider
            self.end_headers()
            return
        if not path.startswith(SERVED_DIRS):
            return self.send_error(404, "Not found")
        return super().do_GET()

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        if path.lower() in GRAFANA_SINK:
            n = int(self.headers.get("Content-Length") or 0)
            if 0 < n <= 65536:
                self.rfile.read(n)
            self.send_response(204)
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if path.startswith(GRAFANA_PREFIX):
            return self.grafana_proxy("POST")
        if path.startswith(SCHEDULER_PREFIX):
            return self.scheduler_proxy("POST")
        return self.send_json(405, {"error": "Only GET is allowed"})

    def do_DELETE(self):
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith(SCHEDULER_PREFIX):
            return self.scheduler_proxy("DELETE")
        return self.send_json(405, {"error": "Only GET is allowed"})

    def do_HEAD(self):
        return self.do_GET()

    def proxy(self):
        rest = self.path[len(PROXY_PREFIX) - 1:]  # keeps the leading "/api/..."
        parts = urllib.parse.urlsplit(rest)
        if not parts.path.startswith(ALLOWED_API):
            return self.send_json(404, {"error": "This API path is not open through the proxy"})
        if not TOKEN:
            return self.send_json(503, {
                "error": "NETBOX_TOKEN is not set. Restart the server with the token.",
            })
        req = urllib.request.Request(
            NETBOX + rest,
            headers={"Authorization": "Token " + TOKEN, "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                code, body = resp.status, resp.read()
        except urllib.error.HTTPError as err:
            code, body = err.code, err.read()
        except Exception as err:  # network failure; the token is not part of the message
            return self.send_json(502, {"error": "NetBox unreachable: %s" % type(err).__name__})
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def twin_proxy(self, rest):
        if not TWIN_PATH.fullmatch(rest):
            return self.send_json(404, {"error": "Path not open"})
        if not TWIN:
            return self.send_json(503, {"error": "TWIN_URL is not set"})
        try:
            with urllib.request.urlopen(TWIN + rest, timeout=8) as resp:
                code, body = resp.status, resp.read()
        except urllib.error.HTTPError as err:
            code, body = err.code, err.read()
        except Exception as err:
            return self.send_json(502, {"error": "Live data service unreachable: %s" % type(err).__name__})
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def thermal_proxy(self, rest, query):
        if rest == "/state" and not query:
            target = "/thermal/state"
        elif rest == "/history" and THERMAL_QUERY.fullmatch(query):
            target = "/thermal/history?" + query
        elif rest == "/bmc" and re.fullmatch(r"device=\d{1,9}", query):
            target = "/thermal/bmc?" + query
        else:
            return self.send_json(404, {"error": "Path not open"})
        if not THERMAL:
            return self.send_json(503, {"error": "THERMAL_URL is not set"})
        try:
            with urllib.request.urlopen(THERMAL + target, timeout=15) as resp:
                code, body = resp.status, resp.read()
        except urllib.error.HTTPError as err:
            code, body = err.code, json.dumps({"error": "HTTP %d" % err.code}).encode()
        except Exception as err:
            return self.send_json(502, {"error": "Thermal service unreachable: %s" % type(err).__name__})
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def grafana_proxy(self, method):
        parts = urllib.parse.urlsplit(self.path)
        path = parts.path
        if path == "/grafana":
            path = "/grafana/"
        low = path.lower()
        if not GRAFANA:
            return self.send_json(503, {"error": "GRAFANA_URL is not set"})
        if low.startswith(GRAFANA_DENY) or ".." in low:
            return self.send_json(403, {"error": "Path not open"})
        if method == "POST" and low not in GRAFANA_POST:
            return self.send_json(405, {"error": "POST not allowed on this path"})
        body = None
        if method == "POST":
            n = int(self.headers.get("Content-Length") or 0)
            if n > 1_000_000:
                return self.send_json(413, {"error": "Request too large"})
            body = self.rfile.read(n)
        headers = {k: v for k, v in self.headers.items() if k.lower() in GRAFANA_FWD}
        req = urllib.request.Request(GRAFANA + path + ("?" + parts.query if parts.query else ""), data=body,
                                     headers=headers, method=method)
        try:
            with _grafana_open(req, timeout=30) as resp:
                code, data, back = resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as err:   # 3xx / 4xx / 5xx de olduğu gibi iletilir
            code, data, back = err.code, err.read(), err.headers
        except Exception as err:
            return self.send_json(502, {"error": "Grafana unreachable: %s" % type(err).__name__})
        self.send_response(code)
        for k in GRAFANA_BACK:
            v = back.get(k)
            if v:
                if k == "location" and v.startswith(GRAFANA):
                    v = v[len(GRAFANA):]
                self.send_header(k.title(), v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def scheduler_proxy(self, method):
        parts = urllib.parse.urlsplit(self.path)
        # Gövde her durumda önce okunur: okunmadan kapatılan bağlantı istemcide yanıt yerine "bağlantı sıfırlandı"
        # hatası olarak görünür. Sınırı aşan gövde (en çok 2 MB'a kadar) okunup atılır, daha büyüğü okunmaz.
        body, body_err = None, None
        if method in ("POST", "DELETE"):
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n, body_err = 0, (400, "Invalid Content-Length")
            if self.headers.get("Transfer-Encoding"):
                body_err = (411, "Content-Length required")
                self.close_connection = True
            elif n < 0:
                body_err = (400, "Invalid Content-Length")
            elif n > SCHEDULER_MAX_BODY:
                body_err = (413, "Request body too large (max 256 KB)")
                if n <= 8 * SCHEDULER_MAX_BODY:
                    while n > 0:
                        chunk = self.rfile.read(min(n, 65536))
                        if not chunk:
                            break
                        n -= len(chunk)
                self.close_connection = True
            elif n:
                body = self.rfile.read(n)
            elif method == "POST":
                body = b""
        if not SCHEDULER:
            return self.send_json(503, {"error": "SCHEDULER_URL is not set"})
        # Yalnızca yazmalar sınırlanır. İstemci IP'si doğrudan bağlantıdan alınır; X-Forwarded-For istemcinin
        # elindedir, ona güvenilmez (sahte başlıkla yeni kova alınamaz).
        if method in ("POST", "DELETE") and not _scheduler_limit.allow(self.client_address[0]):
            data = json.dumps({"error": "Too many requests"}).encode()
            self.send_response(429)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Retry-After", "2")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
            return
        target, err = scheduler_route(method, parts.path, SCHEDULER_WRITES)
        if err or body_err:
            code, text = err or body_err
            return self.send_json(code, {"error": text})
        # Anahtarsız yazma zamanlayıcıya hiç gitmez (zamanlayıcı da 401 verirdi; burada erken kesilir).
        if method in ("POST", "DELETE") and not self.headers.get("X-API-Key"):
            return self.send_json(401, {"error": "missing X-API-Key"})
        headers = {k: v for k, v in self.headers.items() if k.lower() in SCHEDULER_FWD}
        # Zamanlayıcı /docs bağlantılarını bu önekle kurar (ForwardedPrefixMiddleware).
        headers["X-Forwarded-Prefix"] = SCHEDULER_PUBLIC_PREFIX
        req = urllib.request.Request(SCHEDULER + target + ("?" + parts.query if parts.query else ""), data=body,
                                     headers=headers, method=method)
        try:
            with _grafana_open(req, timeout=15) as resp:
                code, data, back = resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as err:   # 3xx / 4xx / 5xx olduğu gibi iletilir (yönlendirme izlenmez)
            code, data, back = err.code, err.read(), err.headers
        except Exception as err:
            return self.send_json(502, {"error": "Scheduler unreachable: %s" % type(err).__name__})
        self.send_response(code)
        for k in SCHEDULER_BACK:
            v = back.get(k)
            if k == "location":
                v = scheduler_location(v)
            if v:
                self.send_header(k.title(), v)
        if not back.get("cache-control"):
            self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def log_message(self, fmt, *args):
        # Never log headers; the request line alone is enough here.
        print("%s %s" % (self.address_string(), fmt % args))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8100)
    ap.add_argument("--bind", default="127.0.0.1")
    args = ap.parse_args()
    server = http.server.ThreadingHTTPServer((args.bind, args.port), Handler)
    print("Serving %s on http://%s:%d/twin3d/ (NetBox: %s, token: %s)"
          % (ROOT, args.bind, args.port, NETBOX, "set" if TOKEN else "MISSING"))
    server.serve_forever()


if __name__ == "__main__":
    main()
