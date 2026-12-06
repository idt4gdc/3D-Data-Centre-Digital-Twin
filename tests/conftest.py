"""Proje testleri. Çalıştırma (proje kökünden):

    python -m pytest -q

Gerekenler: pytest, pydantic>=2.7 (twin_mqtt/idt_contract.py), PyYAML (compose kontrolleri). Ağ, Docker ya da
veritabanı gerekmez: MQTT, NetBox ve zamanlayıcı yerine sahte girdiler/sunucular kullanılır.

Kaynak: twin-grafana-export/tests (test_exadigit.py, test_partner_forecast.py) bu depodaki düzene uyarlandı;
bizde olmayan kod (iş gönderme, ikize bağlanma/kopma, mosquitto) için olan durumlar çıkarıldı.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Servisler paket değil, düz modül olarak çalışır (Dockerfile'larda olduğu gibi); klasörleri yola eklenir.
for sub in ("twin_mqtt", "partner", "app"):
    p = str(ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)
