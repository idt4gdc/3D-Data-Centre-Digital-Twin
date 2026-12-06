"""app/netbox_server.py içindeki /scheduler/ yolu: ortağın zamanlayıcı API'sine giden dar, güvenli geçit.
Ağdaki gerçek zamanlayıcıya dokunulmaz; yerine aynı süreçte sahte bir HTTP sunucusu çalışır."""

from __future__ import annotations

import http.server
import json
import re
import socket
import threading
import urllib.error
import urllib.request

import pytest
import yaml

import netbox_server as ns
from conftest import ROOT


# --- yönlendirme kararları (ağ yok)


@pytest.mark.parametrize("path,target", [
    ("/scheduler/api/health", "/api/health"),
    ("/scheduler/api/jobs", "/api/jobs"),
    ("/scheduler/api/schedule", "/api/schedule"),
    ("/scheduler/api/grid", "/api/grid"),
    ("/scheduler/docs", "/docs"),
    ("/scheduler/docs/oauth2-redirect", "/docs/oauth2-redirect"),
    ("/scheduler/redoc", "/redoc"),
    ("/scheduler/openapi.json", "/openapi.json"),
    ("/scheduler", "/docs"),
])
def test_reads_are_open_and_the_prefix_is_stripped(path, target):
    assert ns.scheduler_route("GET", path, writes_enabled=False) == (target, None)


@pytest.mark.parametrize("path", [
    "/scheduler/", "/scheduler/admin", "/scheduler/api/jobs/batch", "/scheduler/api/../docs",
    "/scheduler//api/jobs", "/scheduler/api/jobs%2F..", "/scheduler/api\\jobs", "/scheduler/api/healthx",
])
def test_other_paths_are_closed(path):
    target, err = ns.scheduler_route("GET", path, writes_enabled=True)
    assert target is None and err[0] == 404


@pytest.mark.parametrize("method,path", [
    ("POST", "/scheduler/api/jobs"), ("POST", "/scheduler/api/jobs/batch"), ("DELETE", "/scheduler/api/jobs"),
])
def test_writes_need_the_key_to_be_configured(method, path):
    # Anahtar boşken zamanlayıcı yazmaları herkese açar: geçit bu durumda kapalı kalmalı.
    target, err = ns.scheduler_route(method, path, writes_enabled=False)
    assert target is None and err[0] == 403
    assert ns.scheduler_route(method, path, writes_enabled=True) == (path[len("/scheduler"):], None)


@pytest.mark.parametrize("method,path", [
    ("POST", "/scheduler/api/health"), ("POST", "/scheduler/docs"), ("DELETE", "/scheduler/api/jobs/batch"),
    ("PUT", "/scheduler/api/jobs"), ("PATCH", "/scheduler/api/jobs"),
])
def test_writes_only_to_the_job_endpoints(method, path):
    target, err = ns.scheduler_route(method, path, writes_enabled=True)
    assert target is None and err[0] == 405


@pytest.mark.parametrize("value,expected", [
    ("/scheduler", "/scheduler"), ("bitnet/scheduler/", "/bitnet/scheduler"), ("/a/b/c", "/a/b/c"),
    ("", "/scheduler"), ("/", "/scheduler"), ("/x y", "/scheduler"), ("/a/../b", "/scheduler"),
    ('/x"onload', "/scheduler"),
])
def test_public_prefix_is_normalised(value, expected):
    assert ns.public_prefix(value) == expected


def test_redirects_do_not_leak_the_internal_host(monkeypatch):
    monkeypatch.setattr(ns, "SCHEDULER", "http://partner-scheduler:8080")
    monkeypatch.setattr(ns, "SCHEDULER_PUBLIC_PREFIX", "/scheduler")
    assert ns.scheduler_location("http://partner-scheduler:8080/api/jobs/") == "/scheduler/api/jobs/"
    assert ns.scheduler_location("/docs") == "/scheduler/docs"  # kök yol, dışarıdaki önekin altına
    assert ns.scheduler_location("http://evil.example/x") is None
    assert ns.scheduler_location("//evil.example/x") is None  # şemasız mutlak adres
    assert ns.scheduler_location("docs") == "docs"  # göreli: olduğu gibi
    assert ns.scheduler_location(None) is None


def test_redirects_follow_the_public_prefix(monkeypatch):
    monkeypatch.setattr(ns, "SCHEDULER", "http://partner-scheduler:8080")
    monkeypatch.setattr(ns, "SCHEDULER_PUBLIC_PREFIX", "/bitnet/scheduler")
    assert ns.scheduler_location("http://partner-scheduler:8080/api/jobs") == "/bitnet/scheduler/api/jobs"
    assert ns.scheduler_location("/docs") == "/bitnet/scheduler/docs"


def test_rate_limit_is_per_client_with_a_burst():
    now = [0.0]
    limit = ns.RateLimiter(per_minute=30, burst=20, clock=lambda: now[0])
    assert all(limit.allow("1.1.1.1") for _ in range(21))  # burst=20 nodelay: bir anda 21 istek
    assert not limit.allow("1.1.1.1")
    assert limit.allow("2.2.2.2")  # başka istemcinin kendi kovası var
    now[0] += 2.0  # dakikada 30 = 2 saniyede bir
    assert limit.allow("1.1.1.1") and not limit.allow("1.1.1.1")


def test_rate_limit_memory_is_bounded():
    now = [0.0]
    limit = ns.RateLimiter(per_minute=30, burst=1, clock=lambda: now[0], max_clients=100)
    for i in range(1000):
        limit.allow(f"10.0.{i // 256}.{i % 256}")
    assert len(limit.buckets) <= 100


# --- uçtan uca: gerçek işleyici, önünde sahte bir zamanlayıcı


class FakeScheduler(http.server.BaseHTTPRequestHandler):
    seen: list[dict] = []

    def _answer(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        FakeScheduler.seen.append({"method": self.command, "path": self.path,
                                   "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
        if self.path.startswith("/api/jobs/"):  # sondaki eğik çizgi: FastAPI gibi iç adresle yönlendirme
            self.send_response(307)
            self.send_header("Location", "http://%s:%d/api/jobs" % self.server.server_address)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        out = json.dumps({"ok": True, "path": self.path}).encode()
        self.send_response(201 if self.command == "POST" else 200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Set-Cookie", "internal=1")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    do_GET = do_POST = do_DELETE = _answer

    def log_message(self, *a):
        pass


def _serve(handler):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    return srv


class _Quiet(ns.Handler):
    def log_message(self, *a):
        pass


@pytest.fixture
def proxy(monkeypatch):
    upstream = _serve(FakeScheduler)
    FakeScheduler.seen = []
    monkeypatch.setattr(ns, "SCHEDULER", "http://127.0.0.1:%d" % upstream.server_address[1])
    monkeypatch.setattr(ns, "SCHEDULER_WRITES", True)
    monkeypatch.setattr(ns, "SCHEDULER_PUBLIC_PREFIX", "/scheduler")
    monkeypatch.setattr(ns, "_scheduler_limit", ns.RateLimiter(per_minute=6000, burst=1000))
    front = _serve(_Quiet)
    base = "http://127.0.0.1:%d" % front.server_address[1]
    yield base
    front.shutdown()
    upstream.shutdown()


def call(url, method="GET", body=None, headers=None):
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    opener = urllib.request.build_opener(ns._NoRedirect)
    try:
        with opener.open(req, timeout=10) as r:
            return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers


def raw(base, request: bytes) -> bytes:
    """Ham HTTP/1.0 isteği; yanıtın tamamı (başlık + gövde) bayt olarak döner."""
    host, port = base.rsplit("/", 1)[-1].split(":")
    with socket.create_connection((host, int(port)), timeout=10) as sock:
        sock.sendall(request)
        out = b""
        while chunk := sock.recv(65536):
            out += chunk
    return out


def test_get_is_forwarded_with_the_prefix_header_only(proxy):
    code, body, headers = call(proxy + "/scheduler/api/jobs?limit=5",
                               headers={"Cookie": "a=b", "Authorization": "Basic x", "X-Forwarded-Prefix": "/evil"})
    assert code == 200 and json.loads(body)["path"] == "/api/jobs?limit=5"
    seen = FakeScheduler.seen[-1]["headers"]
    assert seen["x-forwarded-prefix"] == "/scheduler"  # bizim değerimiz, istemcininki değil
    assert "cookie" not in seen and "authorization" not in seen
    assert headers.get("Set-Cookie") is None and headers.get("Cache-Control") == "no-store"


def test_the_public_prefix_is_sent_to_the_scheduler(proxy, monkeypatch):
    monkeypatch.setattr(ns, "SCHEDULER_PUBLIC_PREFIX", "/bitnet/scheduler")
    assert call(proxy + "/scheduler/docs")[0] == 200
    assert FakeScheduler.seen[-1]["headers"]["x-forwarded-prefix"] == "/bitnet/scheduler"


def test_post_passes_the_key_through(proxy):
    code, body, _ = call(proxy + "/scheduler/api/jobs", "POST", b'{"label":"t"}',
                         {"Content-Type": "application/json", "X-API-Key": "k1"})
    assert code == 201
    seen = FakeScheduler.seen[-1]
    assert seen["method"] == "POST" and seen["path"] == "/api/jobs" and seen["body"] == b'{"label":"t"}'
    assert seen["headers"]["x-api-key"] == "k1"


def test_delete_is_forwarded(proxy):
    code, _, _ = call(proxy + "/scheduler/api/jobs", "DELETE", headers={"X-API-Key": "k1"})
    assert code == 200 and FakeScheduler.seen[-1]["method"] == "DELETE"


def test_a_write_without_a_key_never_reaches_the_scheduler(proxy):
    code, _, _ = call(proxy + "/scheduler/api/jobs", "POST", b"{}", {"Content-Type": "application/json"})
    assert code == 401 and FakeScheduler.seen == []


def test_writes_are_refused_when_no_key_is_configured(proxy, monkeypatch):
    monkeypatch.setattr(ns, "SCHEDULER_WRITES", False)
    for method in ("POST", "DELETE"):
        code, body, _ = call(proxy + "/scheduler/api/jobs", method, b"{}", {"X-API-Key": "anything"})
        assert code == 403 and b"SCHEDULER_API_KEY" in body
    assert FakeScheduler.seen == []
    assert call(proxy + "/scheduler/api/health")[0] == 200  # okumalar açık kalır


def test_body_is_capped_at_256_kb(proxy):
    big = b"x" * (256 * 1024 + 1)
    code, _, _ = call(proxy + "/scheduler/api/jobs/batch", "POST", big, {"X-API-Key": "k1"})
    assert code == 413 and FakeScheduler.seen == []


def test_an_unlisted_trailing_slash_path_is_closed(proxy):
    assert call(proxy + "/scheduler/api/jobs/")[0] == 404 and FakeScheduler.seen == []


def test_upstream_redirect_location_is_rewritten(proxy, monkeypatch):
    monkeypatch.setattr(ns, "SCHEDULER_GET", re.compile(r"/api/jobs/"))
    code, _, headers = call(proxy + "/scheduler/api/jobs/")
    assert code == 307 and headers["Location"] == "/scheduler/api/jobs"
    assert len(FakeScheduler.seen) == 1  # izlenmedi


def test_reads_are_not_rate_limited(proxy, monkeypatch):
    # Docker köprüsü arkasında herkes aynı IP'den gelir: okuma sınırı herkesi birden kilitlerdi.
    monkeypatch.setattr(ns, "_scheduler_limit", ns.RateLimiter(per_minute=30, burst=2))
    assert all(call(proxy + "/scheduler/api/health")[0] == 200 for _ in range(30))


def test_writes_are_rate_limited(proxy, monkeypatch):
    monkeypatch.setattr(ns, "_scheduler_limit", ns.RateLimiter(per_minute=30, burst=2))
    codes = [call(proxy + "/scheduler/api/jobs", "POST", b"{}", {"X-API-Key": "k"})[0] for _ in range(5)]
    assert codes[:3] == [201, 201, 201] and codes[3:] == [429, 429]
    assert len(FakeScheduler.seen) == 3


def test_a_spoofed_forwarded_for_gets_no_fresh_bucket(proxy, monkeypatch):
    monkeypatch.setattr(ns, "_scheduler_limit", ns.RateLimiter(per_minute=30, burst=2))
    codes = [call(proxy + "/scheduler/api/jobs", "POST", b"{}",
                  {"X-API-Key": "k", "X-Forwarded-For": "203.0.113.%d" % i, "X-Real-IP": "198.51.100.%d" % i})[0]
             for i in range(5)]
    assert codes[3:] == [429, 429]
    assert list(ns._scheduler_limit.buckets) == ["127.0.0.1"]  # yalnızca soketin adresi


def test_head_replies_carry_no_body(proxy):
    out = raw(proxy, b"HEAD /scheduler/admin HTTP/1.0\r\n\r\n")
    assert out.startswith(b"HTTP/1.0 404") and out.endswith(b"\r\n\r\n")
    out = raw(proxy, b"HEAD /scheduler/api/health HTTP/1.0\r\n\r\n")
    assert out.startswith(b"HTTP/1.0 200") and out.endswith(b"\r\n\r\n")


def test_unconfigured_scheduler_is_503(proxy, monkeypatch):
    monkeypatch.setattr(ns, "SCHEDULER", "")
    assert call(proxy + "/scheduler/api/health")[0] == 503


def test_other_post_and_delete_paths_stay_closed(proxy):
    assert call(proxy + "/netbox/api/dcim/devices/", "DELETE")[0] == 405
    assert call(proxy + "/twin3d/", "POST", b"")[0] == 405


def test_client_facing_errors_are_english():
    # Tarayıcıya giden hata metinleri İngilizce (arayüz dili); Türkçe karakter içermez.
    src = (ROOT / "app" / "netbox_server.py").read_text(encoding="utf-8")
    texts = re.findall(r'"error":\s*"([^"]*)"', src) + re.findall(r'\(\d{3}, "([^"]*)"', src)
    assert texts and not [t for t in texts if re.search("[çğıöşüÇĞİÖŞÜ]", t)]


# --- compose bağlantıları ve UK sayfaları


def test_compose_wiring_keeps_the_key_out_of_twin3d_and_dispatch_from_env():
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    sched, front = services["partner-scheduler"]["environment"], services["twin3d"]["environment"]
    assert sched["SCHEDULER_API_KEY"] == "${SCHEDULER_API_KEY:-}"
    # İkize gönderim yalnızca .env'den açılır (eski SmartDC ile aynı adlar); compose'ta sabit bir broker yazılmaz
    assert sched["TWIN_MQTT_HOST"] == "${TWIN_MQTT_HOST:-}"
    assert sched["TWIN_MQTT_USERNAME"] == "${TWIN_MQTT_USERNAME:-scheduler}"
    assert sched["TWIN_MQTT_TLS"] == "${TWIN_MQTT_TLS:-false}"
    assert services["prometheus"]["ports"] == ["127.0.0.1:${PROMETHEUS_PORT:-9091}:9090"]   # yalnızca sunucudan
    assert "ports" not in services["partner-scheduler"]
    assert front["SCHEDULER_URL"] == "http://partner-scheduler:8080"
    assert front["SCHEDULER_WRITES"] == "${SCHEDULER_API_KEY:+on}"
    assert front["SCHEDULER_PUBLIC_PREFIX"] == "${SCHEDULER_PUBLIC_PREFIX:-/scheduler}"
    assert "SCHEDULER_API_KEY" not in front
    assert "SCHEDULER_API_KEY=\n" in (ROOT / ".env.example").read_text(encoding="utf-8")


def test_uk_pages_hide_the_frame_while_hidden():
    for name in ("uk_forecasting.html", "uk_scheduling.html"):
        html = (ROOT / "app" / "pages" / name).read_text(encoding="utf-8")
        assert ".gf-frame[hidden]{display:none}" in html


def test_twin_proxy_opens_only_state_and_rack_detail():
    ok = ["/locations/london/state", "/locations/reading/racks/0", "/locations/edinburgh/racks/95"]
    bad = ["/locations/paris/state", "/locations/london/racks/x", "/locations/london/racks/12345",
           "/locations/london/racks/1/extra", "/metrics", "/locations/london/jobs"]
    assert all(ns.TWIN_PATH.fullmatch(p) for p in ok)
    assert not any(ns.TWIN_PATH.fullmatch(p) for p in bad)
