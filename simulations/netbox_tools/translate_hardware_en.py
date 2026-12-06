"""Cihaz tiplerinin donanım alanlarındaki Türkçe metinleri İngilizceye çevirir (cihaz modalı İngilizce gösterir).

Yalnızca şu cihaz tipi alanlarına dokunur: cpu_model, storage, network, accelerator.
Sayılar, markalar ve modeller aynı kalır; yalnızca "çekirdek", "kasada", "yönetim ağı" gibi Türkçe sözcükler çevrilir.
Model adlarına, güç değerlerine, hardware_source ve spec_note alanlarına DOKUNMAZ.
Çeviri sonrası hâlâ Türkçe kalan değer olursa yazmaz, "ELLE BAKILACAK" diye listeler.

Kullanım (kök dizindeki yığın açıkken):
    python translate_hardware_en.py --dry-run   # yalnızca eski -> yeni listesi, hiçbir şey yazmaz
    python translate_hardware_en.py             # yazar (önce yedek alın: netbox/README.md)
"""
import json, os, re, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
env_path = Path(os.environ.get("NETBOX_ENV", HERE.parent.parent / ".env"))
env = {}
for line in env_path.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1); env[k.strip()] = v.strip()
URL = os.environ.get("NETBOX_URL", f"http://localhost:{env.get('NETBOX_PORT', '8091')}").rstrip("/")
TOKEN = f"nbt_{env['NETBOX_API_KEY']}.{env['NETBOX_API_TOKEN']}"
DRY = "--dry-run" in sys.argv
FIELDS = ["cpu_model", "storage", "network", "accelerator"]

# Sıra önemli: özel kalıplar önce, genel olanlar sonra
RULES = [
    (r"\((\d+) Arm çekirdeği\)", r"(\1 Arm cores)"),
    (r"\((\d+) çekirdek\)", r"(\1 cores)"),
    (r"\(çekirdek\)", "(core)"),                                   # Z9264F-ON: "core switch", işlemci çekirdeği değil
    (r"^blade başına (.+)$", r"\1 per blade"),
    (r"^kasada (\d+×) (.+?) geçiş modülü$", r"\1 \2 pass-through modules in the chassis"),
    (r"^kasada (\d+×) (.+?) anahtar$", r"\1 \2 switches in the chassis"),
    (r"^kasada (.+?) \(paylaşımlı\)$", r"\1 in the chassis (shared)"),
    (r"\(yönetim ağı\)", "(management network)"),
    (r"(\d+) port analog KVM \+ (.+) yönetim$", r"\1-port analog KVM + \2 management"),
    (r"sıcaklık, nem, kapı ve kamera sensörleri", "temperature, humidity, door and camera sensors"),
    (r"(\d+) IP kamera kanalı", r"\1 IP camera channels"),
    (r"\((\d+ TB) kullanılabilir\)", r"(\1 usable)"),
    (r"\(kayıt\)", "(recording)"),
    (r"en çok (\d+ W)", r"up to \1"),
    (r"(\d),(\d) TB", r"\1.\2 TB"),                                 # ondalık virgül -> nokta
]
TURKISH = re.compile(r"[çğıöşüÇĞİÖŞÜ]|\b(kasa\w*|başına|ağ|yönetim|kullanılabilir|paylaşımlı|kayıt|adet)\b")


def call(method, path, body=None):
    req = urllib.request.Request(URL + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + TOKEN, "Accept": "application/json", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r) if r.status != 204 else None


def translate(s):
    for pat, rep in RULES:
        s = re.sub(pat, rep, s)
    return s


types, url = [], "/api/dcim/device-types/?limit=500"
while url:
    page = call("GET", url); types += page["results"]
    url = page["next"].replace(URL, "") if page.get("next") else None

changes, manual = [], []
for t in types:
    cf = t.get("custom_fields") or {}
    patch = {}
    for k in FIELDS:
        old = cf.get(k)
        if not isinstance(old, str):
            continue
        new = translate(old)
        if TURKISH.search(new):
            manual.append((t["model"], k, old, new))
        elif new != old:
            patch[k] = new
            changes.append((t["model"], k, old, new))
    if patch and not DRY:
        call("PATCH", f"/api/dcim/device-types/{t['id']}/", {"custom_fields": patch})

for model, k, old, new in changes:
    print(f"{model} | {k}\n   {old}\n-> {new}")
print(f"\n{len(changes)} değer {'değişecek (dry-run, yazılmadı)' if DRY else 'yazıldı'}, {len({c[0] for c in changes})} cihaz tipi.")
if manual:
    print("\nELLE BAKILACAK (çeviri sonrası hâlâ Türkçe):")
    for model, k, old, new in manual:
        print(f"  {model} | {k}: {old}  ->  {new}")
