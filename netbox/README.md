# NetBox verisi

NetBox 4.7.2'nin veritabanı yedeği. Kökteki `docker-compose.yml`, `postgres`, `redis` ve `netbox` servislerini buradan kurar.

**Sürümler:**
- v1 = gönderilen 20.11.2026 yedeği (3 site, 72 rack, 1.899 cihaz; git'te `old/netbox.dump`, ayrıca `backup/` altında).
- v2 (24.11.2026): v1'den yalnızca Bitnet odası (`idt-bitnet`) bırakıldı; "Bitnet salonu" (64 rack) ve "Bitnet GPU salonu" silindi, istenen durum/arıza/güç alanları eklendi. İlk hali `old/netbox_v2.dump`.
- v3 (25.11.2026): v2 + `utilization_pct` alanı + düzeltilmiş güç oranları (IT load 32,6 kW). Artık `old/netbox_v3.dump`.
- v4 (25.11.2026, artık `old/netbox_v4.dump`): v3 + "Bitnet odası" lokasyonuna 4 enerji alanı (PUE ve karbon hesabı için): `co2_kg_per_kwh` 0,469, `cooling_cop` 3,0, `ups_efficiency` 0,95, `fixed_overhead_kw` 10,9 (`simulations/netbox_tools/seed_pue.py`). Başka hiçbir değer değişmedi; PUE 1,72, IT load 32,6 kW.
- **v5 = `netbox_v5.dump` (güncel, 27.11.2026):** v4 + cihaz tiplerinin donanım alanlarındaki (`cpu_model`, `storage`, `network`, `accelerator`) Türkçe metinlerin İngilizceye çevrilmesi, 43 değer / 30 cihaz tipi (`simulations/netbox_tools/translate_hardware_en.py`; `çekirdek` → `cores`, `kasada` → `in the chassis`, `1,2 TB` → `1.2 TB`). Sayılar, modeller, güç değerleri ve model adları değişmedi; IT load 32,6 kW. Öncesinin yedeği: `backup/netbox-before-translate-20261127.dump`.

| Dosya | İçerik |
|---|---|
| `netbox_v5.dump` | Git'te. Veritabanı (`pg_dump -Fc --no-owner`), 25.11.2026. Yalnızca gönderilen Bitnet odası: site `idt-bitnet`, konum `Bitnet odası`, K1–K4, 110 cihaz (8 PDU ve 8 blade dahil; güç portu olan 94 cihaz); gönderilen 20 Kasım yedeğiyle aynı. Üzerine eklenenler: K2-U23 ve K3-U25 `offline`, K4-U22 `failed` (açıklamada arıza nedeni), `power_draw_w` alanı (`simulations/netbox_tools/seed_power_demo.py`), `utilization_pct` alanı (25.11.2026, `power_draw_w`'dan geri hesap: `simulations/netbox_tools/seed_utilization.py`); 25.11.2026'da GPU oranı düzeltildi ve CPU oranları gerçekçi dağıtıldı, IT load 32,6 kW korundu (`docs/issue_guc_oranlari.md`); lokasyonda PUE/karbon girdileri (v4, `simulations/netbox_tools/seed_pue.py`). |
| `old/` | Git'te. Eski sürümler: `netbox.dump` (v1, gönderilen tam yedek: 3 site, 72 rack), `netbox_v2.dump` (v2'nin 24.11.2026 tarihli ilk hali), `netbox_v3.dump` (v3), `netbox_v4.dump` (v4). Dump'ların git'te durması sorun değil (25.11.2026). |
| `backup/` | Git'e girmez. `netbox-before-cleanup-20261124.dump`: gönderilen yedeğin tamamı + 24.11 öncesi değişikliklerimiz (3 site, 72 rack). `netbox-salonu-only-20261124.dump`: denenip geri alınan "yalnızca Bitnet salonu" hali. |
| `restore.sh` | Postgres boş bir volume ile ilk kez açıldığında `netbox_v5.dump`'ı yükler (`docker-compose.yml`'deki bağlama). |

- **İlk açılış:** Veritabanı bu yedekten yüklenir. Sonraki açılışlar Docker volume'ündeki (`bitnet_postgres-data`) veriyle devam eder.
- **NetBox'ta yapılan değişiklikler:** Volume'de kalır. Yedeği güncellemek için:
  `docker compose exec postgres pg_dump -U netbox -d netbox -Fc --no-owner -f /tmp/netbox.dump` ve
  `docker compose cp postgres:/tmp/netbox.dump netbox/netbox_v5.dump`
- **Yedeğe geri dönmek** (volume silinir): `docker compose down -v`, ardından `docker compose up -d`
- **Giriş:** http://localhost:8091, kullanıcı `admin`, parola kökteki `.env` dosyasındaki `NETBOX_SUPERUSER_PASSWORD`.
- **Gizlilik:** Dump iç envanter, parola ve token içerir. Paylaşmayın.
