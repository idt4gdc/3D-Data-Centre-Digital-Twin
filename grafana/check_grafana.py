"""Uygulamanın kullandığı Grafana'yı (yerel ya da uzak sunucudaki) yalnızca OKUYARAK kontrol eder.

    python grafana/check_grafana.py http://<host>:<port> [kullanıcı:parola]

Bakılanlar (her biri uygulamanın bağlandığı bir nokta):
  1. /grafana/api/health yanıt veriyor mu
  2. UK sayfalarının kullandığı iki pano (uid) var mı, panel sayıları bizdeki kopyayla (grafana/dashboards-embed) aynı mı
     (karşı taraf bir paneli ekleyip çıkarırsa burada görünür)
  3. veri kaynağı uid'si (postgres-ops) var mı
Hiçbir şey yazmaz, silmez, sorgu çalıştırmaz. Çıkış kodu: 0 hepsi tamam, 1 en az bir fark. Yalnızca standart kütüphane.
"""
import base64
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
UIDS = {"idt4-forecasting-embed": "forecasting.json", "idt4-scheduler-embed": "scheduler.json"}


def count(panels):
    return sum(1 + count(p.get("panels", [])) for p in panels)


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    base = sys.argv[1].rstrip("/") + "/grafana"
    headers = {"Accept": "application/json"}
    if len(sys.argv) > 2:
        headers["Authorization"] = "Basic " + base64.b64encode(sys.argv[2].encode()).decode()

    def get(path):
        try:
            with urllib.request.urlopen(urllib.request.Request(base + path, headers=headers), timeout=15) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, None
        except Exception as e:
            return 0, str(e)

    bad = 0
    code, body = get("/api/health")
    print(f"[{'tamam' if code == 200 else 'SORUN'}] health: HTTP {code}" + (f" · Grafana {body.get('version')}" if code == 200 else ""))
    bad += code != 200
    if code != 200:
        return 1
    for uid, local in UIDS.items():
        code, body = get(f"/api/dashboards/uid/{uid}")
        if code != 200:
            print(f"[SORUN] pano {uid}: HTTP {code} (yeniden adlandırılmış, silinmiş ya da erişim kapalı olabilir)")
            bad += 1
            continue
        remote = count(body["dashboard"].get("panels", []))
        mine = count(json.loads((HERE / "dashboards-embed" / local).read_text(encoding="utf-8")).get("panels", []))
        same = remote == mine
        print(f"[{'tamam' if same else 'FARK '}] pano {uid}: karşıda {remote} panel, bizde {mine}")
        bad += not same
    code, _ = get("/api/datasources/uid/postgres-ops")
    print(f"[{'tamam' if code == 200 else 'SORUN'}] veri kaynağı postgres-ops: HTTP {code}")
    bad += code != 200
    print("Sonuç:", "hepsi tamam" if not bad else f"{bad} sorun / fark var")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
