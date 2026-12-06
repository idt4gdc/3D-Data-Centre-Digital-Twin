# Sunucuların watt değerlerinde ufak bir sorun (düzeltildi, 25.11.2026)

## Kısaca

NetBox'taki her sunucunun "şu an kaç watt çekiyor" değeri (`power_draw_w`) ölçülmedi, biz hesaplayıp yazdık.
Hesapta her sunucu için bir **meşguliyet oranı** kullanıldı (sunucu yüzde kaç meşgul).

Bu oranlarda iki sorun vardı:

1. **GPU sunucularında oran yanlış hesaplanmıştı.** GPU sunucuları olduğundan daha meşgul, dolayısıyla daha çok watt
   çekiyor görünüyordu.
2. **CPU sunucularında oranlar gerçekçi değildi.** 42 açık CPU sunucusu tam %0, 5'i tam %100'dü ("ya hiç ya çok").

İkisi de düzeltildi. **Takım ile anlaşılan IT load (32,6 kW) korundu:** GPU düzeltmesi yükü düşürdü, CPU düzeltmesi
yükseltti; oranlar, toplam yine 32,6 kW çıkacak şekilde ayarlandı.

Depolama / switch / diğer cihazların oranlarına dokunulmadı (aşağıda "Açık kalan konu").

## Watt değeri nasıl hesaplanıyor?

Her sunucu için üç bilgiye bakılır:

- Boştayken kaç watt çeker (NetBox'ta cihaz tipinde yazıyor)
- Tam yükte en çok kaç watt çeker (NetBox'ta güç portunda yazıyor)
- Şu an yüzde kaç meşgul (meşguliyet oranı)

Sunucu boşsa boştaki watt'ı, tam doluysa en yüksek watt'ı çeker, arada ise oranına göre arada bir değer.
Örnek: boşta 200 W, en çok 1000 W, %50 meşgul → 600 W.

Hesabı yapan dosya: `simulations/netbox_tools/seed_power_demo.py`

## Sorun 1: GPU sunucularında oran yanlıştı

GPU sunucularının meşguliyeti, projedeki GPU hesabından alınıyor (`simulations/data/gpu_share.json`).
O dosyada yük **sunucunun tamamı için** değil, **kaç GPU dolusu iş olduğu** olarak yazıyor.
Örneğin "0,9" demek, "toplamda bir GPU'nun %90'ı kadar iş var" demek.

Hesapta bu sayı, sunucudaki GPU adedine bölünmeden doğrudan "sunucu %90 meşgul" diye kullanılmıştı.
4 GPU'lu bir sunucuda doğrusu 0,9 ÷ 4 = **%22**. Artık GPU adedine bölünüyor.

| Sunucu     | Model                          | GPU adedi | İş verilen GPU | Eski oran | Eski watt  | Yeni oran | Yeni watt  |
| ---------- | ------------------------------ | --------- | -------------- | --------- | ---------- | --------- | ---------- |
| K1-U11     | SYS-740GP-TNRT (4× A100)       | 4         | 3              | %90       | 1385 W     | %22       | 609 W      |
| K1-U15     | SYS-740GP-TNRT (4× A100)       | 4         | 3              | %90       | 1385 W     | %22       | 609 W      |
| K2-U01     | PowerEdge R760xa (2× L40S)     | 2         | 2              | %60       | 760 W      | %30       | 505 W      |
| K2-U03     | PowerEdge R760xa (2× L40S)     | 2         | 2              | %60       | 760 W      | %30       | 505 W      |
| K2-U05     | PowerEdge R760 (4× L4)         | 4         | 3              | %90       | 623 W      | %22       | 316 W      |
| K2-U16     | PowerEdge R760xa (2× L40S)     | 2         | 1              | %30       | 505 W      | %15       | 378 W      |
| K2-U18     | PowerEdge R760 (4× L4)         | 4         | 2              | %60       | 486 W      | %15       | 282 W      |
| K3-U06     | PowerEdge R760xa (2× H100 NVL) | 2         | 1              | %30       | 571 W      | %15       | 426 W      |
| K3-U14     | PowerEdge R760xa (2× L40S)     | 2         | 1              | %30       | 505 W      | %15       | 378 W      |
| K4-U12     | SYS-740GP-TNRT (4× A100)       | 4         | 2              | %60       | 1040 W     | %15       | 522 W      |
| **Toplam** |                                |           |                |           | **8020 W** |           | **4530 W** |

GPU Sharing sayfası bundan etkilenmez; o sayfa NetBox'tan değil kendi hesabından okur. Artık NetBox ile o sayfa
GPU sunucuları için aynı yükü gösteriyor.

## Sorun 2: CPU sunucularında oranlar gerçekçi değildi

CPU oranları, işlerin sunuculara rastgele dağıtıldığı bir hesaptan gelmişti. O hesap bazı sunucuları tamamen
doldurup kalanlara hiç iş vermemişti: 42 açık CPU sunucusu **%0**, 16'sı **%45–100** (5'i tam %100).

### İnternette ne bulundu?

| Kaynak | Ne diyor | Bizim için anlamı |
|---|---|---|
| Google araştırması (Barroso ve Hölzle, 2007; 5000'den fazla sunucu, 6 ay) | Sunucular zamanlarının çoğunu **%10 ile %50 arası** meşguliyette geçiriyor; tam boşta ya da tam dolu olmaları nadir. | Çalışan bir sunucunun %0 olması gerçekçi değil; sürekli %100 de nadir. |
| NRDC raporu (2014, ABD veri merkezleri) | Tipik kurumsal sunucu ortalamada **%12–18** meşgul. | Bir oda ortalaması örneği. |
| Koomey ve Anthesis (2015 ve 2017; 4000 ve 16000 sunucu) | Sunucuların **%25–30'u** aylardır hiç iş yapmadan açık duruyor ("zombi sunucu"). | Birkaç boşta sunucu gerçekçi, ama bizdeki %72 (58'de 42) çok fazlaydı. |

### Takımın kararı ve yapılan

- **İşi olmayan 42 sunucu:** %0 yerine **%20–40** arası (21 sunucu %20, 9 sunucu %25, 4'er sunucu %30, %35 ve %40).
  Hangi sunucunun hangi değeri aldığı ad sırasına göre dağıtıldı.
- **İşi olan 16 sunucu:** sıraları korundu, **en meşgul 2 sunucu %100**, kalanlar **%90'dan %60'a** doğru dağıtıldı.
- Oranlar, oda IT load'u **32,6 kW** kalacak şekilde ayarlandı.

| Sunucu | Model | Eski oran | Eski watt | Yeni oran | Yeni watt |
|---|---|---|---|---|---|
| K1-U33 | PowerEdge R740 | %100 | 488 W | %100 | 488 W |
| K3-U16 | PowerEdge R660 | %100 | 715 W | %100 | 715 W |
| K4-U18 | PowerEdge R660 | %100 | 715 W | %90 | 672 W |
| K4-U24 | PowerEdge R640 | %100 | 488 W | %88 | 453 W |
| K4-U36 | PowerEdge R740 | %100 | 488 W | %85 | 444 W |
| K2-U11 | PowerEdge R660 | %98 | 708 W | %83 | 642 W |
| K2-U21 | PowerEdge R660 | %95 | 695 W | %81 | 633 W |
| K2-U32 | PowerEdge R740 | %92 | 464 W | %78 | 424 W |
| K2-U34 | PowerEdge R740 | %92 | 464 W | %76 | 418 W |
| K2-U20 | PowerEdge R660 | %88 | 661 W | %74 | 603 W |
| K2-U10 | PowerEdge R660 | %86 | 655 W | %72 | 595 W |
| K4-U27 | PowerEdge R640 | %75 | 415 W | %69 | 397 W |
| K4-U02 | PowerEdge T640 (raf, 5U) | %69 | 581 W | %67 | 573 W |
| K3-U33 | PowerEdge FX2s + 4× FC630 | %64 | 814 W | %65 | 822 W |
| K1-U01 | PowerEdge R440 | %50 | 250 W | %62 | 276 W |
| K2-U25 | PowerEdge VRTX + 4× M630 | %45 | 961 W | %60 | 1087 W |

Kapalı (K2-U23, K3-U25) ve arızalı (K4-U22) sunucular boşta bırakıldı (%0); zaten IT load'a sayılmıyorlar.

## Sonuç

| | Önce | Sonra |
|---|---|---|
| GPU sunucuları (10) | 8,0 kW | 4,5 kW |
| Açık CPU sunucuları (58) | 19,5 kW | 23,0 kW |
| Açık CPU sunucularının ortalama meşguliyeti | %23 | %40 |
| **IT load (91 açık cihaz)** | **32,6 kW** | **32,6 kW** |
| Max draw (94 cihaz) | 54,8 kW | 54,8 kW (değişmez) |

- 3D odada değişen: sunucu bazında Power renkleri ve Utilization değerleri. Toplam IT load aynı.
- Simülasyon sayfaları değişmez; onlar NetBox'tan değil kendi dosyalarından okur.
- Utilization (`utilization_pct`) yeni watt değerlerinden yeniden hesaplandı (`simulations/netbox_tools/seed_utilization.py`),
  Power ile birebir uyumlu.

## Açık kalan konu

Depolama (12 cihaz, hepsi %35), switch (8, hepsi %50) ve diğer cihazlar (3, NetBotz / KVM / NVR, %27–33) için oranlar
kaynağı olmadan elle verilmiş sabit sayılar. Switch için "meşguliyet" işlemci değil ağ trafiği demektir; bu sayı onu
anlatmıyor. Kaynağı olan bir değer (üretici verisi, ölçüm) bulunursa bunlar da güncellenebilir; değiştirmek IT load'u değiştirir.

## Kaynaklar

- Barroso ve Hölzle, "The Case for Energy-Proportional Computing", IEEE Computer, 2007:
  https://research.google/pubs/the-case-for-energy-proportional-computing/
- NRDC, "America's Data Centers Consuming and Wasting Growing Amounts of Energy", 2014:
  https://www.nrdc.org/experts/pierre-delforge/new-study-americas-data-centers-consuming-and-wasting-growing-amounts-energy
- Koomey ve Taylor (Anthesis), "Comatose Servers Redux", 2017:
  https://info.anthesisgroup.com/hubfs/Website%20PDFs/Comatose-Servers-Redux.pdf
