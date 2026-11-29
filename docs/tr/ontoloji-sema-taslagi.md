# IDT ontolojisi — şema taslağı (v0.2)

Bu belge, `ontoloji-veri-envanteri.md` (bundan sonra **envanter**) üzerinden kurulan ontoloji şemasının taslağıdır.
Envanterin yerini almaz: envanter "hangi veri var" sorusunu, bu taslak "o veri hangi sınıf, ilişki ve öznitelikle
ifade edilir" sorusunu yanıtlar.

**Temel kural korunuyor:** Taslaktaki her sınıf, ilişki ve öznitelik envanterdeki bir satıra dayanır; dayanağı
"Kaynak §" sütununda yazılıdır. Envanterde açıkça adı geçmeyen ama envanterdeki verinin zorunlu kıldığı birkaç kavram
(ör. kabin sırası, uyarı kuralı, kuruluşlar) **(yeni)** diye işaretlendi ve dayandığı satır gösterildi.

**Sürüm:** v0.2. Diğer veri merkezi ontolojileriyle karşılaştırmadan gelen eklemeler §16'dadır (Mapped,
WattSchema, devops-infra, Unified ODA).

**Durum:** Taslak. Bütün standart hizalamaları (Brick, SOSA, QUDT, PROV-O, ML-Schema) **aday** niteliğindedir;
kullanılacak sürümlere göre IRI'leri doğrulanmalıdır (§14).

---

## 0. Envantere göre başlıca değişiklikler

| # | Envanterde | Taslakta | Neden |
|---|---|---|---|
| 1 | Telemetri, kabin ve cihaz öznitelikleri olarak listeleniyor (§6.2, §7.3, §8) | Hepsi `Observation` + **gözlenebilir özellik kataloğu** (§6) | Envanterin kendi §1 kuralı |
| 2 | Üç ayrı kanıt listesi (§1, §15.2, §15.3) ve listede olmayan değerler | Tek bir SKOS kavram şeması, eski kodlardan eşlemeyle (§3.1) | Tutarlılık |
| 3 | Birimli değerler düz sayı | Birimli her değer bir `qudt:QuantityValue` düğümü; kanıt türü ve kökeni bu düğümde (§2.2) | Birim ve köken değer başına taşınabilsin |
| 4 | D3.6 tablo yapıları sınıf yapılmış (RatioRow, DesignTable, IopsPoint …) | `PerformanceMeasurement` ve `ModelEvaluation` gözlemleri; türetilmiş tablolar saklanmaz (§8) | Belge yapısı alan sınıfı değildir |
| 5 | Aynı kavrama birden çok sınıf (ComputeTarget / Target / Platform / Runtime / Worker …) | `ComputePlatform` → `Processor` → `ExecutionConfiguration` (§8.2) | Tekilleştirme |
| 6 | Yabancı anahtarlar string (`roomId`, `pdu`, `rack`, `target`, `cdu`) | Nesne ilişkileri (§5) | Graf sorgulanabilsin |
| 7 | Çok taraflı ilişkiler düz ilişki (`mountedIn (+uPosition)`, `assignedTo (+kesir)`, `hasPlacement → (x,y,z)`) | `Mounting`, `Placement`, `GpuAssignment` ara sınıfları (§2.3) | n-li ilişki kalıbı |
| 8 | Ajan ve etkinlik yok | `Organization`, `SoftwareAgent`, `SimulationRun`, `RecordedRun` (§4.7) | PROV-O'yu gerçekten uygulayabilmek |
| 9 | Gerçek / simüle / varsayımsal varlık ayrımı yok | `realizationKind` ve `representsReal` (§2.4) | GPU salonu, soğutma çalışmasının kopya odası, GES |
| 10 | Motor ve KPI girdileri tek bir "girdi" sınıfında | Ait oldukları varlıklara dağıtıldı: PV sistemi, batarya, şebeke, emisyon faktörü, referans tesis (§9) | Değer, ait olduğu şeyin özniteliğidir |
| 11 | (v0.2) Zaman serisi kimliği, sayaç, yedeklilik, havuz, iş enerjisi, ağ, saat dilimi yok | `TimeseriesPoint`, `EnergyMeter`, `PowerPath` / `RedundancyGroup` / `FailureDomain`, `ComputePool`, `WorkloadAllocation` + iş başına enerji, `NetworkInterface`, OWL-Time (§16) | Diğer ontolojilerle karşılaştırma |

---

## 1. Yetkinlik soruları (competency questions)

Ontoloji bu soruları yanıtlayabilmelidir. Yanıtlayamadığı her soru bir eksiktir; hiçbir soruya hizmet etmeyen her
öğe çıkarılmaya adaydır.

| No | Soru | Envanter § |
|---|---|---|
| CQ1 | Bir cihaz hangi kabinde, hangi U'da, hangi odada ve hangi sitede? | 6, 7 |
| CQ2 | K3'te giriş sıcaklığı uyarı eşiğini aşan cihazlar hangi beslemeye ve PDU'ya bağlı? | 6.3, 7.3, 10 |
| CQ3 | Bir beslemenin yükü kapasitesinin yüzde kaçı; cihazın PSU yedekliliği sağlanıyor mu? | 6.3, 9.1 |
| CQ4 | Belirli bir anda sitenin PUE'si ne, hangi zaman tabanıyla ve hangi kanıtla? | 11 |
| CQ5 | Bir değer ölçülen mi, modellenen mi, varsayım mı; dayandığı belge ve tablo hangisi? | 1, 18 |
| CQ6 | Soğutucu hangi kabinlere hizmet veriyor, kullanım oranı ne? | 8 |
| CQ7 | Bir BMC sensörü hangi bileşeni izliyor, eşikleri ne, son durum değişiklikleri neler? | 9 |
| CQ8 | Bir uyarıyı hangi kural, hangi gözlemle ve hangi pencerede üretti? | 10 |
| CQ9 | Hangi yenilenebilir senaryoda yıllık CO₂ en düşük; hangi girdiler ve hangi emisyon faktörüyle? | 12 |
| CQ10 | Bir model hangi algoritmaya dayanır, hangi veri setiyle eğitildi, hangi platformda hangi doğruluğu verir? | 14, 15 |
| CQ11 | 4 ms süre sınırını karşılayan hedefler içinde enerjisi en düşük olan hangisi (D3.6)? | 15.2 |
| CQ12 | AutoRouter koşusunda bir istek neden o hedefe gitti; adaylar ve dışlanma nedenleri neler? | 15.3 |
| CQ13 | Bir enerji ya da güç değerinin ölçüm sınırı ne (bütün çip, K26 modülü, NVML)? | 14, 15.4 |
| CQ14 | Bir çalışmadaki varlık, gerçek odadaki hangi varlığın kopyası? | 15.1, 15.5 |
| CQ15 | Bir ortak lokasyonun son geçerli verisi ne zaman geldi; hangi kabinler ve cihazlar raporlandı? | 13 |
| CQ16 | A besleme yolu devre dışı kalırsa hangi cihazlar enerjisiz kalır? (v0.2, §16.3) | 3, 6.3 |
| CQ17 | Bir işin enerji ve karbon payı ne; hangi emisyon faktörüyle hesaplandı? (v0.2, §16.5) | 13.3, 15.5 |
| CQ18 | K1'in üst giriş sıcaklığı serisi hangi depoda, hangi örnekleme aralığıyla tutuluyor? (v0.2, §16.1) | 6.2, 9 |
| CQ19 | 24 sa PUE hangi sayaçlardan ve son sayaç sıfırlamasından sonra hangi pencereyle hesaplandı? (v0.2, §16.2) | 11, 17 |
| CQ20 | Bir hesap havuzunda şu an kaç düğüm meşgul? (v0.2, §16.4) | 13.3, 15.5 |

---

## 2. Modelleme kalıpları

### 2.1 Ad alanları ve adlandırma

| Önek | IRI (öneri) | İçerik |
|---|---|---|
| `idt:` | `https://w3id.org/idt4gdc/ontology#` | Sınıflar ve özellikler (şema) |
| `idtv:` | `https://w3id.org/idt4gdc/vocab/` | SKOS kavram şemaları (kanıt türü, durum, rol …) |
| `idtd:` | `https://w3id.org/idt4gdc/data/` | Örnekler (veriden üretilir) |
| `doc:` | `https://w3id.org/idt4gdc/doc/` | Köken hedefi belgeler (§10) |
| `sosa:`, `ssn:` | `http://www.w3.org/ns/sosa/`, `http://www.w3.org/ns/ssn/` | Gözlem |
| `qudt:`, `unit:`, `qk:` | `http://qudt.org/schema/qudt/`, `http://qudt.org/vocab/unit/`, `http://qudt.org/vocab/quantitykind/` | Nicelik ve birim |
| `prov:` | `http://www.w3.org/ns/prov#` | Köken |
| `brick:` | `https://brickschema.org/schema/Brick#` | Bina, alan, ekipman |
| `mls:` | `http://www.w3.org/ns/mls#` | Makine öğrenmesi |
| `skos:`, `dcterms:` | standart | Sözlük, belge üst verisi |

`w3id.org` adresi kayıt gerektirir; kalıcı ad alanı ekip kararıdır (§14).

**Yazım kuralları:**
- Sınıflar `PascalCase`, özellikler `lowerCamelCase`, SKOS kavramları `idtv:<şema>/<kod>`.
- Her öğede `rdfs:label` hem `@tr` hem `@en` olarak bulunur; ayrıca bir `skos:definition` taşır. Formüller de
  `skos:definition` ya da `rdfs:comment` içinde yazılır; ontoloji formülü hesaplamaz.
- Öznitelik adına birim, istatistik, faz, yükseklik ya da indeks yazılmaz. Bunlar gözlemin niteleyicisidir.
  Örnek: `inletTempTop` yerine `InletAirTemperature` + `heightLevel = top`; `gpu<i>Power` yerine FOI `Gpu`;
  `p99Ms` yerine `Latency` + `statistic = p99`.
- Örnek IRI kalıbı: `idtd:idt-bitnet/rack/K1`, `idtd:idt-bitnet/device/K4-U25`,
  `idtd:idt-bitnet/device/K4-U25/component/CPU1`. Cihaz adının yalnızca kabin içinde tekil olduğu durumda da IRI
  site düzeyinde tekildir.

### 2.2 Birimli değerler ve değer başına köken

Birimi olan her değer bir `qudt:QuantityValue` düğümüdür:

- `qudt:numericValue` (xsd:decimal ya da xsd:double),
- `qudt:unit` (zorunlu),
- `idt:evidenceKind` (zorunlu, §3.1),
- `prov:wasDerivedFrom` (kanıt türü referans ya da varsayım ise zorunlu) ve `idt:sourceLocator`
  (ör. `"Tablo 17b"`).

Birimsiz envanter değerleri (ad, U konumu, sayılar, durum) düz literal ya da SKOS kavramıdır. Bunların kanıt türü
varsayılan olarak **envanter**dir.

Sıcaklık **farkları** (ΔT, pay, yaklaşma) `unit:K` ile, mutlak sıcaklıklar `unit:DEG_C` ile tutulur.

### 2.3 n-li ilişkiler (ara sınıflar)

| Ara sınıf | Bağladığı | Taşıdığı değerler | Envanterdeki karşılığı |
|---|---|---|---|
| `Mounting` | Device → Rack ya da BladeEnclosure | `uPosition`, `bay` | `mountedIn (+uPosition, uHeight)`, `inBay` |
| `Placement` | Rack / CoolingUnit / BuildingElement → konum | `x`, `y`, `z` (m), `yaw` (°) | `hasPlacement → (x, y, z, yaw)` |
| `GpuAssignment` | BatchJob → Gpu | `gpuFraction` | `assignedTo (+ GPU kesri)` |
| `ServerSetting` | CoolingSetting → Device | `fanDuty` | `servers.duty[]` |
| `RoutingCandidate` | InferenceRequest → ExecutionConfiguration | bekleme, tahmin, uygunluk, puan | `Candidate` |
| `ScenarioOutcome` | SimulationRun × bir ya da daha çok Scenario | sonuç değerleri | `belongsTo Outcome → DemandTest × Mode × park × eğri` |

`uHeight` montajın değil cihaz tipinin özniteliğidir (`DeviceType.uHeight`); montajda tekrar yazılmaz.

### 2.4 Gerçek, simüle, varsayımsal ve ortak varlıklar

- `idt:realizationKind` (SKOS, `idtv:realization/`): `physical` (Bitnet odası, kabinleri, cihazları),
  `simulated` (soğutma çalışmasının kopya odası, Run:ai GPU salonu, MQTT ortak ikizi), `hypothetical`
  (referans tesis, varsayılan GES ve batarya; §14'te doğrulanacak), `partner` (REST ortak sitesi).
  Site ve Equipment üzerinde bulunur; değer yoksa `physical` kabul edilir.
- `idt:representsReal` (simüle → gerçek): Soğutma çalışmasındaki `K1` gerçek `K1`'in kopyasıdır.
  `owl:sameAs` **kullanılmaz**, çünkü kopyanın öznitelikleri farklıdır (ör. ölçeklenmiş güç).
- `Site.dataSourceMode` (envanterdeki `sourceKind`: simulated / replay / hybrid / partner), verinin besleme
  biçimidir; `realizationKind` ile karıştırılmamalıdır.

### 2.5 Telemetri (SOSA)

Her `idt:Observation` (⊑ `sosa:Observation`) şunları taşır:

| Özellik | Zorunluluk | Açıklama |
|---|---|---|
| `sosa:hasFeatureOfInterest` | 1 | Site, Room, Rack, Device, Component, CoolingUnit, Cdu, PowerFeed, ExecutionConfiguration … |
| `sosa:observedProperty` | 1 | §6'daki katalogdan bir `idt:ObservableProperty` |
| `sosa:hasResult` | 1 | `qudt:QuantityValue` ya da SKOS kavramı (durum gözlemlerinde) |
| `sosa:resultTime` | 1 | xsd:dateTime (envanterdeki `float s (unix)` alanların yerine) |
| `sosa:phenomenonTime` | 0..1 | Pencere ya da aralık (24 sa KPI, 10 dk DCMI) |
| `sosa:madeBySensor` **ya da** `sosa:usedProcedure` | tam olarak biri | Gerçek ya da sanal BMC sensörü veya modelleme yordamı (§4.5) |
| `idt:evidenceKind` | 1 | §3.1 |
| Niteleyiciler | 0..* | `idt:heightLevel`, `idt:phase`, `idt:statistic`, `idt:aggregation`, `idt:timeWindow` (xsd:duration), `idt:batchSize`, `idt:measurementBoundary` |

**v0.2 notu:** Gözlemler kalıcı bir ölçüm kanalına (`TimeseriesPoint`) `fromPoint` ile bağlanabilir. O durumda yukarıdaki
alanların çoğu noktadan alınır (§16.1).

**Uygulama notu:** Zaman serileri Prometheus'ta kalır. Ontoloji gözlemin anlamını tanımlar; RDF'e her ölçümü
aktarmak yerine eşleme tablosu (§11) üzerinden sanal graf (ör. OBDA) ya da yalnızca anlık görüntü önerilir.

---

## 3. Kontrollü sözlükler (SKOS)

### 3.1 Kanıt türü — `idtv:evidence/` (tek şema)

v0.2 eki: `idt:EvidenceKind` sınıfı bu şemanın kavramlarını adlandırır (`skos:Concept` alt sınıfı; tanımı
"`skos:inScheme idtv:evidence` olan kavram"). `idt:evidenceKind` ilişkisinin değer aralığı bu sınıftır. Bu bir sınıf
ağacı değildir; yalnızca değer listesini ilişkinin hedefi olarak adlandırır.

| Üst kavram | Alt kavramlar (`skos:narrower`) | Envanterdeki karşılıkları |
|---|---|---|
| `Measured` (ölçülen) | `MeasuredRun`, `MeasuredProfile`, `MeasuredStartup` | ölçülen; measured; measured_run; measured_profile; measured_startup |
| `PartnerReported` (ortaktan canlı) | — | ortak (canlı) |
| `Modelled` (modellenen) | `Simulation`, `RtlSimulation`, `CppSimulation`, `SoftwareInTheLoop`, `PostRoute`, `PostRouteDriver`, `Prediction` | modellenen; rtl_sim; cpp_sim; sil; post_route; post_route_driver; prediction |
| `Derived` (türetilmiş) | `Parity` (anlamı doğrulanmalı) | türetilmiş; derived; parity |
| `Assumed` (varsayım) | — | varsayım |
| `Reference` (referans) | `Literature`, `Datasheet`, `DocumentText` | referans; literature; datasheet; text |
| `Inventory` (envanter) | — | envanter |
| `Design` (tasarım / yapılandırma) | `Configuration` | tasarım; config |
| `ControlState` (kontrol durumu) | `Logical` | "kontrol durumu" (§8); logical (§15.3) |
| `NotMeasured` | — | not_measured; `energyJ` "hep boş"; `energyUj` "ölçülmedi" |

Envanterdeki düzeltilecek kullanımlar:
- "köken" bir kanıt türü değildir. `inventorySource`, `source` ve `hardwareSource` alanları PROV ilişkilerine dönüşür.
- "envanter + varsayım" gibi bileşik değerler kullanılmaz; değer başına ayrılır. Örnek: kabinin varlığı
  `Inventory`, içeriği `Assumed`.
- `NotMeasured` değerli bir sonuç değildir. Gözlem üretilmez; gerekirse ölçülmediği `idt:measurementStatus` ile not edilir.

### 3.2 Diğer kavram şemaları

| Şema | Değerler | Envanter § |
|---|---|---|
| `deviceRole` | gpu-server, compute-server, storage-server, network-switch, appliance | 7.2 |
| `integrationRole` | fpga, fpga-host, ai-host | 4, 7.1 |
| `deviceStatus` | active, offline, planned | 7.1 |
| `operationalState` | running (0), protective-shutdown (3) | 7.3 |
| `sensorState` / `alertSeverity` | nominal, warning, critical / ok, warning, critical | 6.2, 9.2, 10 |
| `sensorKind` | temperature, fan, voltage, power, current, status | 9.2 |
| `bmcEventSource` | sensor, chassis, runtime | 9.4 |
| `containmentType` | open, cold, hot | 5.2 |
| `feedSide` | A, B | 6.3 |
| `formFactor` | in_row | 8 |
| `heightLevel` | top (1,75 m), middle (1,0 m), bottom (0,3 m) | 6.2 |
| `phase` | L1 (A), L2 (B), L3 (C) | 6.2 |
| `statistic` | single, mean, median, p95, p99, min, max, current | 9.1, 14, 15 |
| `aggregation` | min-over-window, count-over-window, energy-ratio, sum, mean | 10, 11 |
| `measurementBoundary` | whole-chip, k26-module (INA260), gpu-board (NVML), host, not-measured | 14, 15.4 |
| `processorKind` | cpu, gpu, fpga | 15.2 |
| `realization` | physical, simulated, hypothetical, partner | (yeni, §2.4) |
| `dataSourceMode` | simulated, replay, hybrid, partner | 4 |
| `buildingElementKind` | wall, floor_tile, slab, window, door, containment_door, containment_roof, cable_tray, cable_route, panel_stand, wall_panel, desk | 5.1 (etkin ekipmanlar çıkarıldı, §4.2) |
| `shiftRecommendation` | run_now, defer, no_shift | 12.3 |
| `connectionProtocol` / `connectionStatus` | rest, mqtt / disconnected, ok, error | 13.1 |
| `requestStatus` | completed, rejected | 15.3 |
| `candidateExclusion` | disabled, no_exact_batch_profile | 15.3 |
| `routerEventType` | worker_ready, request_received, decision, enqueued, execution_started, request_completed, request_rejected, administrative_disable, administrative_enable | 15.3 |
| `routingObjective` | min-energy-within-deadline, weighted-latency-queue | 15.2, 15.3 |
| `callPath` | c, pynq, pynq_dma | 15.2 |
| `artifactFormat` | fpga-bitstream, fixed-point-16-6, int8, onnx, pytorch | 14, 15 |

---

## 4. Sınıf hiyerarşisi

Sütunlar: **Sınıf** · **Üst sınıf** · **Hizalama adayı** · **Kaynak §** · **Not**.

### 4.1 Mekân

| Sınıf | Üst | Hizalama | § | Not |
|---|---|---|---|---|
| `Site` | — | `brick:Site` | 0, 4 | `realizationKind`, `dataSourceMode` |
| `Building` | — | `brick:Building` | 5.1 | |
| `Room` | — | `brick:Room` | 5.2 | |
| `Aisle` (yeni) | — | `brick:Space` | 5.1 ("sıcak koridor 1,0 m, kapalı"), 5.2 `containment` | Kapatma bilgisi odadan koridora taşındı |
| `WorkArea` | — | `brick:Space` | 2 (Office) | İstasyon masasının alanı; Room'un parçası |
| `RackRow` (yeni) | — | — | 6 ("K1, K2, soğutucu, K3, K4") | Sıra ve komşuluk sorgusu için |

### 4.2 Ekipman

| Sınıf | Üst | Hizalama | § | Not |
|---|---|---|---|---|
| `Equipment` | — | `brick:Equipment` | 2 | |
| `Rack` | Equipment | yerel (Brick'te karşılığı doğrulanmalı) | 6 | |
| `Device` | Equipment | yerel | 7 | BT cihazı; rol `DeviceType` üzerinden SKOS ile verilir, alt sınıf açılmaz |
| `BladeEnclosure` | Device | yerel | 7.1 | Yapısal fark olduğu için alt sınıf |
| `Blade` | Device | yerel | 7.1 | |
| `Component` | Equipment | yerel | 2, 9.5 | |
| `Cpu`, `Gpu`, `MemoryModule`, `Fan`, `PowerSupplyUnit`, `Drive`, `AcceleratorCard` | Component | `brick:Fan` (Fan için) | 7.3, 9.5 | GPU başına gözlemler artık `Gpu` bileşenine bağlanır |
| `Bmc` | Component | `sosa:Platform` | 9.1 | Sensörleri barındırır |
| `PowerFeed` | Equipment | `brick:Electrical_Equipment` | 6.3 | |
| `Pdu` | Equipment | `brick:Electrical_Equipment` | 6.3 | |
| `Ups` | Equipment | Brick UPS sınıfı (adı doğrulanmalı) | 5.1 (`ups`) | BuildingElement'ten taşındı |
| `UpsBattery` | Equipment | `brick:Battery` | 5.1 (`battery`) | `StorageBattery` ile karıştırılmamalı |
| `PowerPanel` | Equipment | `brick:Panelboard` (aday) | 5.1 (`power_panel`) | |
| `Luminaire` | Equipment | Brick aydınlatma sınıfı | 5.1 (`light`), 11 (aydınlatma 1,5 kW) | |
| `FireSuppressionSystem` | Equipment | Brick yangın güvenliği sınıfı | 5.1 | |
| `CoolingUnit` | Equipment | `brick:HVAC_Equipment` (aday: `brick:CRAC`) | 8 | |
| `Cdu` | Equipment | `brick:HVAC_Equipment` | 13.3 | |
| `DevelopmentEquipment` | Equipment | — | 2, 14 | |
| `Notebook`, `FpgaBoard` | DevelopmentEquipment | — | 14 | `BuildingElement.kind` içindeki `notebook` ve `fpga_board` kaldırıldı |
| `BuildingElement` | — | Brick ya da BOT yapı öğesi | 5.1 | Yalnızca pasif öğeler; türü `buildingElementKind` |
| `DeviceType` | — | yerel (ürün modeli) | 7.2 | Cihaz, bileşen, kart ve soğutucu modelleri; `Equipment hasType DeviceType` |

### 4.3 Enerji ve emisyon

| Sınıf | Üst | Hizalama | § | Not |
|---|---|---|---|---|
| `EnergySystem` | Equipment | — | 2 | |
| `PvSystem` | EnergySystem | Brick PV sınıfı (aday) | 11, 12.1 | `realizationKind` açık soru (§14) |
| `StorageBattery` | EnergySystem | `brick:Battery` | 12.1 | S3 senaryosu bataryası |
| `GridConnection` | EnergySystem | — | 11 | |
| `EmissionFactor` (yeni) | — | `qudt:QuantityValue` + üst veri | 11, 12.1 | 0,474 (ETKB 2022), 0,431 (D3.4), doğalgaz 0,202 ayrı örnekler |

### 4.4 Gözlem, olay ve uyarı

| Sınıf | Üst | Hizalama | § |
|---|---|---|---|
| `Observation` | — | `sosa:Observation` | 1, 6–13 |
| `ObservableProperty` | — | `sosa:ObservableProperty` | 6 (katalog) |
| `BmcSensor` | — | `sosa:Sensor` | 9.2 |
| `ModellingProcedure` | — | `sosa:Procedure` | 6.2, 7.3, 8 (oda ısıl modeli, güç modeli, Magnus vb.) |
| `StateChangeEvent` | — | `prov:Activity` (anlık) | 9.4 |
| `BmcEvent` | StateChangeEvent | — | 9.4 |
| `AlertRule` (yeni) | — | — | 10 (kural tablosu) |
| `Alert` | — | `prov:Entity` | 10 |

### 4.5 Senaryo, çalışma ve sonuç

| Sınıf | Üst | Hizalama | § | Not |
|---|---|---|---|---|
| `Scenario` | — | — | 12, 15 | |
| `LoadScenario` | Scenario | — | 12.1 (`loadMode`, referans havuzu), 15.1 (Test, WS1), 15.5 (DemandTest) | |
| `OperatingStrategy` | Scenario | — | 12.2 (S0–S3), 15.1 (baseline / xgboost / joint / optimum), 15.5 (Mode A–E, park) | |
| `ClimateScenario` | Scenario | — | 15.1 (Climate) | |
| `SimulationAssumptionSet` | Scenario | — | 15.5 (PowerCurveRun: concave / linear, gamma) | |
| `ReferenceFacility` | Site (`hypothetical`) | — | 11 (referans tesis) | |
| `Study` | — | `mls:Study`, `prov:Activity` | 15 | |
| `CoolingStudy`, `GpuShareStudy`, `DeviceSelectionStudy`, `RenewableStudy` | Study | — | 15.1, 15.5, 15.2, 12 | |
| `SimulationRun` | — | `prov:Activity`, `mls:Run` | 12, 13.3 (`simId`), 15.1, 15.5 | |
| `RecordedRun` | — | `prov:Activity` | 14, 15.3 | FPGA paketi, AutoRouter koşusu |
| `RouterRun` | RecordedRun | — | 15.3 | |
| `ScenarioOutcome` | — | `prov:Entity` | 12.2, 15.1 (CoolingRun), 15.5 (Outcome) | |
| `CoolingSetting` | — | — | 3, 15.1 | `tSup` + sunucu başına fan oranı |

### 4.6 Yapay zekâ ve hesaplama

| Sınıf | Üst | Hizalama | § | Envanterde yerini aldığı |
|---|---|---|---|---|
| `Algorithm` (yeni) | — | `mls:Algorithm` | 15.6 | (XGBoost, Transformer örnekleri) |
| `Task` | — | `mls:Task` | 14 (Application) | Application |
| `Model` | — | `mls:Model` | 14, 15 | Model (üç ayrı tanım birleşti) |
| `ModelArtifact` (yeni) | — | `prov:Entity` | 14 (bitstream fraud112), 15.3 (`sha256`), 15.4 (`fileKb`) | Modelin konuşlanabilir dosyası |
| `HyperParameterSetting` | — | `mls:HyperParameterSetting` | 14, 15 | ağaç, derinlik, öğrenme hızı … |
| `Dataset` | — | `mls:Dataset` | 15.2, 15.6 | Dataset |
| `Feature`, `FeatureGroup` | — | `mls:Feature` | 15.1 (`features_ext`), 15.4 (Token) | Token → FeatureGroup |
| `ModelEvaluation` | — | `mls:ModelEvaluation` | 14, 15 | QualityRow, TestResult, ModelMetrics, Validation (FPGA), Request.quality |
| `EvaluationMeasure` | — | `mls:EvaluationMeasure` | 14, 15 | doğruluk, F1, RMSE … |
| `ComputePlatform` | Equipment | — | 14, 15.2–15.5 | Platform, Notebook (hesap yönü), ServerSpec |
| `Processor` | Component | — | 15.2 | ComputeTarget |
| `Software` | — | `mls:Software`, `prov:SoftwareAgent` | 15.4 (Tablo 26) | PyTorch, ONNX Runtime, WSL2 Ubuntu |
| `CallScenario` | — | — | 15.2 | CallScenario |
| `ExecutionConfiguration` | — | — | 15.2–15.4 | Target, Runtime, Worker |
| `PerformanceMeasurement` | Observation | `sosa:Observation` | 14, 15 | Benchmark, BenchmarkRun, EnergyReading, Run, RdfaxidRun, EngineResult, IopsPoint, Profile, SilStudy, DesignTable (post-route) |
| `RoutingPolicy` | — | — | 15.2, 15.3 | RouterRule, Policy |
| `PlacementRule` | — | — | 15.2 (Tablo 28) | PlacementRule |
| `Workload` | — | — | 15 | |
| `InferenceRequest` | Workload | — | 15.3 | Request |
| `BatchJob` | Workload | — | 13.3 (`demoJobs`), 15.5 (Job) | Job |
| `ExecutionAttempt` | — | `prov:Activity` | 15.3 | Attempt |
| `RouterEvent` | StateChangeEvent | — | 15.3 | Event |

### 4.7 Ajan ve köken

| Sınıf | Üst | Hizalama | § | Örnekler |
|---|---|---|---|---|
| `Organization` (yeni) | — | `prov:Organization` | 0, 14, 18 | Bitnet, SmartDC, FPGA ekibi, ortak kuruluşlar, Manufacturer |
| `Manufacturer` | Organization | — | 7.2 | Dell, HPE, Supermicro, Fujitsu, AMD, NVIDIA, Intel, APC |
| `SoftwareAgent` | — | `prov:SoftwareAgent` | 4, 9 | IDT simülatörü, NetBox, AutoRouter v1, yenilenebilir motoru |
| `SourceDocument` | — | `prov:Entity`, `dcterms:BibliographicResource` | 18 | d32, d34, d36 … |
| `PartnerConnection` | — | — | 13.1 | PartnerLocation (bağlantı yönü) |

---

## 5. Nesne ilişkileri

Kısaltmalar: **F** fonksiyonel (en çok bir değer), **T** geçişli, **S** simetrik, **inv** ters ilişki.

### 5.1 Mekân ve yerleşim

| İlişki | Alan → Hedef | Kardinalite | Nitelik | Hizalama | § |
|---|---|---|---|---|---|
| `hasPart` / `isPartOf` | Mekân → Mekân | 0..* | T, inv | `brick:hasPart` | 3 |
| `hasBuilding` | Site → Building | 0..* | ⊑ hasPart | | 3, 4 |
| `hasRoom` | Site → Room **ve** Building → Room | 0..* | ⊑ hasPart | | 3 (Building bağı yeni) |
| `hasAisle` | Room → Aisle | 0..* | ⊑ hasPart | | 5.1 |
| `hasWorkArea` | Room → WorkArea | 0..* | ⊑ hasPart | | 2 |
| `locatedIn` / `isLocationOf` | Equipment → Mekân | 0..1 | F, inv | `brick:hasLocation` | 3 |
| `hasMounting` | Device → Mounting | 0..1 | F | | 3, 7.1 |
| `mountedIn` | Device → Rack | 0..1 | zincir: `hasMounting ∘ inRack` | | 3, 7.1 (v0.2 eki: diyagram yansısındaki Device → Rack oku için doğrudan yüklem) |
| `inRack` | Mounting → Rack | 1 | F | | 3 |
| `inEnclosure` | Mounting → BladeEnclosure | 0..1 | F | | 3 (`inBay`) |
| `hasPlacement` | Equipment / BuildingElement → Placement | 0..1 | F | | 3, 6.1, 8 |
| `inRow` | Rack / CoolingUnit → RackRow | 0..1 | F | | 6 |
| `representsReal` | Equipment / Site → Equipment / Site | 0..1 | F | | 2.4 (yeni) |

Özellik zincirleri: `hasMounting ∘ inRack ⊑ mountedIn` ve `mountedIn ∘ locatedIn ⊑ locatedIn`. Bir cihazın kabini ve
odası ayrıca yazılmaz, çıkarılır (CQ1).

### 5.2 Yapı ve tip

| İlişki | Alan → Hedef | Kardinalite | Nitelik | § |
|---|---|---|---|---|
| `hasType` | Equipment → DeviceType | 1 (Device), 0..1 (diğer) | F | 3 |
| `madeBy` | DeviceType → Manufacturer | 0..1 | F | 3 |
| `hasRole` | DeviceType → `idtv:deviceRole` | 0..1 | F | 3 (hedef artık SKOS kavramı) |
| `hasComponent` | Device → Component | 0..* | ⊑ hasPart | 3 (`contains`) |
| `hasComponentType` | DeviceType → DeviceType | 0..* | | 7.2 (`cpuModel`, `gpuModel`, `accelerator`, `bladeModel` serbest metinlerinin yerine) |
| `hasBmc` | Device → Bmc | 0..1 | F, ⊑ hasComponent | 3 |
| `cabledTo` | Equipment ↔ Equipment | 0..* | S | 3, 14 (zincir iki ayrı bağa bölündü) |

### 5.3 Güç zinciri

| İlişki | Alan → Hedef | Kardinalite | Nitelik | Hizalama | § |
|---|---|---|---|---|---|
| `feeds` / `isFedBy` | elektrik ekipmanı → elektrik ekipmanı | 0..* | inv | `brick:feeds` | 3 |
| `hasPowerFeed` | Rack → PowerFeed | 0..* (Bitnet'te 2) | | | 3 |
| `installedIn` | Pdu → Rack | 1 | F | | 6.3 |

Zincir: `Ups → PowerPanel → PowerFeed → Pdu → PowerSupplyUnit`. Envanter yalnızca `PowerFeed → Pdu` ve
`PSU → PowerFeed (tek → A, çift → B)` bağlarını veriyor. `Ups → PowerPanel → PowerFeed` adımı envanterde **açık
değil**, doğrulanmalı (§14). PSU'nun beslemesi `Pdu feeds PowerSupplyUnit` olarak yazılır; A/B tarafı PDU'dan
çıkarılır.

### 5.4 Soğutma

| İlişki | Alan → Hedef | Kardinalite | Hizalama | § |
|---|---|---|---|---|
| `serves` | CoolingUnit → Room / Rack | 1..* | `brick:feeds` (hava) | 3 |
| `servesRack` | Cdu → Rack | 0..* | | 13.3 (Rack `cdu: int` yerine) |
| `hasCdu` | Site → Cdu | 0..* | ⊑ hasPart | 3 |

### 5.5 İzleme ve uyarı

| İlişki | Alan → Hedef | Kardinalite | Hizalama | § |
|---|---|---|---|---|
| `hosts` | Bmc → BmcSensor | 0..* | `sosa:hosts` | 3 (`hasSensor`) |
| `monitorsComponent` | BmcSensor → Component / Device | 1 | | 3 (`monitors`) |
| `observes` | BmcSensor → ObservableProperty | 1 | `sosa:observes` | 9.2 |
| `madeBySensor` | Observation → BmcSensor | 0..1 | `sosa:madeBySensor` | 9 (yeni bağ) |
| `usedProcedure` | Observation → ModellingProcedure | 0..1 | `sosa:usedProcedure` | 6–8 |
| `onSensor` | BmcEvent → BmcSensor | 0..1 | | 9.4 (yeni bağ) |
| `onBmc` | BmcEvent → Bmc | 1 | | 9.4 (yeni bağ) |
| `triggeredByRule` | Alert → AlertRule | 1 | | 10 (yeni) |
| `raisedFor` | Alert → Equipment | 1 | | 3 |
| `basedOnObservation` | Alert → Observation | 0..* | `prov:wasDerivedFrom` | 10 (yeni) |
| `ruleProperty` | AlertRule → ObservableProperty | 1 | | 10 |

### 5.6 Enerji ve senaryo

| İlişki | Alan → Hedef | Kardinalite | § |
|---|---|---|---|
| `hasEnergySystem` | Site → EnergySystem | 0..* | 2 (yeni bağ) |
| `usesEmissionFactor` | GridConnection / ScenarioOutcome / Observation → EmissionFactor | 0..1 | 11, 12 |
| `hasScenario` | Site → Scenario | 0..* | 3 |
| `comparedAgainst` | Site → ReferenceFacility | 0..1 | 11 (`co2Savings24h`) |
| `forScenario` | ScenarioOutcome → Scenario | 1..* | 3 (`belongsTo`) |
| `baselineScenario` | ScenarioOutcome → Scenario | 0..1 | 12.2 (S0'a göre) |
| `prov:wasGeneratedBy` | ScenarioOutcome → SimulationRun | 1 | |
| `partOfStudy` | SimulationRun → Study | 0..1 | 15 |
| `proposedBy` | CoolingSetting → Model | 0..1 | 3 |
| `verifiedBy` | CoolingSetting → ModellingProcedure (fizik modeli) | 0..1 | 3 (hedef sınıf netleşti) |
| `hasServerSetting` | CoolingSetting → ServerSetting | 0..* | 15.1 |

### 5.7 Yapay zekâ ve hesaplama

| İlişki | Alan → Hedef | Kardinalite | Hizalama | § |
|---|---|---|---|---|
| `basedOnAlgorithm` | Model → Algorithm | 1 | (`mls:` zinciri üzerinden kısayol) | 15.6 |
| `addressesTask` | Model → Task | 1..* | `mls:` | 14 |
| `trainedOn` | Model → Dataset | 0..* | `mls:hasInput` (eğitim koşusu) | 3 |
| `hasHyperParameterSetting` | Model → HyperParameterSetting | 0..* | | 14, 15 |
| `usesFeature` | Model → Feature / FeatureGroup | 0..* | | 15.1, 15.4 |
| `hasArtifact` | Model → ModelArtifact | 0..* | | 14, 15 |
| `deployedOn` | ModelArtifact → Processor / ComputePlatform | 0..* | | 3 |
| `evaluatesModel` | ModelEvaluation → Model | 1 | | 14, 15 |
| `onDataset` | ModelEvaluation → Dataset | 0..1 | | 15.2, 15.4 |
| `onConfiguration` | ModelEvaluation / PerformanceMeasurement → ExecutionConfiguration | 0..1 | | 15.2 (`device`, `side`) |
| `mls:specifiedBy` | ModelEvaluation → EvaluationMeasure | 1 | `mls:specifiedBy` | |
| `onProcessor` | ExecutionConfiguration → Processor | 1 | | 15.2 |
| `usesRuntime` | ExecutionConfiguration → Software | 0..* | | 15.4 |
| `viaCallPath` | ExecutionConfiguration → CallScenario | 0..1 | | 15.2 |
| `hasProcessor` | ComputePlatform → Processor | 1..* | ⊑ hasComponent | 15.6 |
| `forModel` | PerformanceMeasurement → Model | 0..1 | | 14, 15 |
| `usesModel` | InferenceRequest / Study / OperatingStrategy → Model | 0..* | | 3 (`uses`) |
| `hasCandidate` | InferenceRequest → RoutingCandidate | 0..* | | 3 |
| `candidateConfiguration` | RoutingCandidate → ExecutionConfiguration | 1 | | 15.3 |
| `assignedTo` | InferenceRequest → ExecutionConfiguration | 0..1 | F | 3 |
| `hasAttempt` | InferenceRequest → ExecutionAttempt | 0..* | | 15.3 |
| `executedOn` | ExecutionAttempt → ExecutionConfiguration | 1 | | 3 |
| `partOfRun` | InferenceRequest / RouterEvent → RouterRun | 1 | | 15.3 |
| `refersToRequest`, `refersToConfiguration` | RouterEvent → InferenceRequest / ExecutionConfiguration | 0..1 | | 15.3 (`refersTo`) |
| `governedBy` | RouterRun / DeviceSelectionStudy → RoutingPolicy | 1 | | 15.2, 15.3 |
| `onPlatform` | RouterRun / RecordedRun → ComputePlatform | 1..* | | 15.3 |
| `hasGpuAssignment` | BatchJob → GpuAssignment | 0..* | | 3, 15.5 |
| `toGpu` | GpuAssignment → Gpu | 1 | | 15.5 |
| `eligibleProcessorKind` | PlacementRule → `idtv:processorKind` | 1..* | | 15.2 |

### 5.8 Köken

| İlişki | Alan → Hedef | Hizalama |
|---|---|---|
| `prov:wasDerivedFrom` | QuantityValue / Observation / Entity → SourceDocument ya da başka bir Entity | PROV-O |
| `idt:sourceLocator` (veri özniteliği) | QuantityValue / Observation → xsd:string ("Tablo 17b", "§6.3") | |
| `prov:wasGeneratedBy` | Entity → Activity (SimulationRun, RecordedRun) | PROV-O |
| `prov:wasAttributedTo` | Entity → Organization | PROV-O |
| `prov:wasAssociatedWith` | Activity → Agent | PROV-O |
| `operatedBy` | Site → Organization | (yeni) |

---

## 6. Gözlenebilir özellik kataloğu

Bu katalog envanterin §5.2, §6.2, §6.3, §7.3, §8, §9, §11, §12.2–12.3 ve §13 tablolarının yerini alır.
Formüller `skos:definition` notudur. Birimler QUDT adayıdır.

### 6.1 Kabin (FOI: Rack), 5 sn

| ObservableProperty | Birim | Niteleyici | Kanıt | Envanter adı |
|---|---|---|---|---|
| `ActivePower` | unit:KiloW | — | Modelled | activePowerKw |
| `PowerCapacityUtilization` | unit:UNITLESS | — | Derived | powerCapacityUtilization |
| `InletAirTemperature` | unit:DEG_C | heightLevel | Modelled | inletTempTop/Middle/Bottom |
| `OutletAirTemperature` | unit:DEG_C | — | Modelled | outletTemp |
| `AirTemperatureRise` | unit:K | — | Modelled | deltaT |
| `RelativeHumidity` | unit:PERCENT | — | Assumed | relativeHumidity |
| `DewPointTemperature` | unit:DEG_C | — | Modelled | dewPoint |
| `Airflow` | unit:FT3-PER-MIN | — | Modelled | airflowCfm |
| `UnderfloorDifferentialPressure` | unit:PA | — | Assumed | deltaPressure |
| `RecirculationRatio` | unit:UNITLESS | — | Modelled | recirculationRatio |
| `ApparentPower` | unit:KiloV-A | — | Modelled | apparentPowerKva |
| `PowerFactor` | unit:UNITLESS | — | Assumed | powerFactor |
| `Voltage` | unit:V | — | Assumed | voltage |
| `PhaseCurrent` | unit:A | phase | Modelled | phaseA/B/CCurrent |
| `PhaseImbalance` | unit:UNITLESS | — | Modelled | phaseImbalance |
| `CpuLoad`, `GpuLoad` | unit:PERCENT | statistic = mean | Modelled | avgCpuLoad, avgGpuLoad |
| `LoadConcentrationIndex` | unit:UNITLESS | — | Modelled | loadConcentrationIndex |
| `FanSpeed` | unit:REV-PER-MIN | statistic = mean | Assumed | fanSpeedRpmAverage |
| `GpuThrottlingEventCount` | unit:NUM | aggregation = sum (birikimli) | Modelled | gpuThrottlingEventsTotal |

Kabin `severity` değeri saklanmaz; o kabine ait açık uyarıların en yüksek düzeyidir (sorgu ile bulunur).

Hava debisi için CFM (kabin, cihaz) ile m³/s (soğutucu) birlikte kullanılıyor. Ontoloji birimi değerle taşıdığı
için sorun yaratmaz, ama gösterimde tek birim seçilmesi önerilir.

### 6.2 Besleme (FOI: PowerFeed)

| ObservableProperty | Birim | Kanıt | Envanter adı |
|---|---|---|---|
| `ElectricalLoad` | unit:KiloW | Derived | loadKw |

`psus` (bağlı PSU sayısı) saklanmaz; `isFedBy` bağlarından sayılır.

### 6.3 Cihaz ve bileşen (FOI: Device, Gpu), 5 sn

| ObservableProperty | FOI | Birim | Kanıt | Envanter adı |
|---|---|---|---|---|
| `ElectricPower` | Device | unit:W | Modelled | powerWatts |
| `CpuLoad`, `GpuLoad` | Device | unit:PERCENT | Modelled | cpuLoad, gpuLoad |
| `InletAirTemperature` | Device | unit:DEG_C | Modelled | inletTemp |
| `ExhaustAirTemperature` | Device | unit:DEG_C | Modelled | exhaustTemp |
| `GpuThrottled` | Device | xsd:boolean | Modelled | gpuThrottled |
| `OperationalState` | Device | `idtv:operationalState` | Modelled | operationalState |
| `ComponentTemperature` (statistic = max, bileşen türü = GPU) | Device | unit:DEG_C | Modelled | gpuTempMax |
| `ElectricPower`, `Utilization`, `ComponentTemperature` | **Gpu** | unit:W, unit:PERCENT, unit:DEG_C | Modelled | gpu<i>Power, gpu<i>Utilization, gpu<i>Temp |

Tarayıcıda türetilen `deltaT`, `utilization`, `humidity` ve `carbonRate` **tanımlanır ama saklanmaz**
(Derived; formülleri `skos:definition`). `CarbonEmissionRate` FOI'ye göre birim alır: cihazda unit:GM-PER-HR,
sitede unit:KiloGM-PER-HR. Böylece envanterdeki aynı ad, farklı birim sorunu çözülür.

### 6.4 Soğutucu (FOI: CoolingUnit), 5 sn

| ObservableProperty | Birim | Kanıt | Envanter adı |
|---|---|---|---|
| `SupplyAirTemperature` | unit:DEG_C | Modelled | supplyTemp |
| `ReturnAirTemperature` | unit:DEG_C | Modelled | returnTemp |
| `Airflow` | unit:M3-PER-SEC | Modelled | airflow |
| `HeatRemoved` | unit:KiloW | Modelled | loadKw (yeni ad: anlamı "alınan ısı") |
| `CoolingCapacityUtilization` | unit:UNITLESS | Modelled | utilization |
| `FanSpeedRatio` | unit:PERCENT | Modelled | fanSpeed |
| `RunningState` | xsd:boolean | ControlState | running |

### 6.5 Oda (FOI: Room)

| ObservableProperty | Birim | Kanıt | Envanter adı |
|---|---|---|---|
| `SupplyToDemandAirflowRatio` | unit:UNITLESS | Modelled | supplyRatio |
| `RackCoolingIndexHigh`, `RackCoolingIndexLow` | unit:PERCENT | Modelled | rciHi, rciLo |
| `ReturnTemperatureIndex` | unit:PERCENT | Modelled | rti |
| `SupplyHeatIndex` | unit:UNITLESS | Modelled | shi |

### 6.6 BMC (FOI: izlenen bileşen ya da cihaz; `madeBySensor` zorunlu)

| ObservableProperty | Birim | Niteleyici | Kanıt | Envanter |
|---|---|---|---|---|
| `InletAirTemperature`, `ExhaustAirTemperature` | unit:DEG_C | — | Modelled | Inlet / Exhaust Temp |
| `ComponentTemperature` | unit:DEG_C | FOI = Cpu / Gpu / MemoryModule / Drive | Modelled | CPU, GPU, DIMM, Drive Bay Temp |
| `FanSpeed` | unit:REV-PER-MIN | FOI = Fan | Modelled | FAN1…n |
| `SupplyRailVoltage` | unit:V | `idt:nominalVoltage` (12 / 5 / 3,3) | Modelled | 12V, 5V, 3.3V |
| `PresenceState` | xsd:boolean | FOI = PowerSupplyUnit | Modelled | PSUn Status |
| `InputPower` | unit:W | FOI = PowerSupplyUnit | Modelled | PSUn Power In; PsuReading.inputW |
| `InputCurrent` | unit:A | FOI = PowerSupplyUnit | Modelled | PSUn Current In |
| `ElectricPower` | unit:W | statistic ∈ {current, min, max, mean}, timeWindow PT10M | Modelled | DCMI `power.*` |
| `ChassisPowerState` | xsd:boolean | — | Modelled | chassisOn |
| `LoadRatio`, `ConversionEfficiency`, `OutputPower` | unit:UNITLESS, unit:UNITLESS, unit:W | FOI = PowerSupplyUnit | Derived / Assumed / Derived | PsuReading |

Sensör durumu (`state` 0/1/2) ayrı bir gözlem değil; değer ile eşiklerin karşılaştırmasıdır. Saklanacaksa
`SensorState` (`idtv:sensorState`) olarak tutulur.

### 6.7 Site KPI'ları (FOI: Site)

| ObservableProperty | Birim | timeWindow | Kanıt | Envanter |
|---|---|---|---|---|
| `PowerUsageEffectiveness` | unit:UNITLESS | anlık (yok) / PT24H | Derived / Modelled | pue / pue24h |
| `FacilityPower` | unit:KiloW | — | Modelled | facilityPowerKw |
| `ITLoad` | unit:KiloW | — | Modelled | itLoadKw |
| `CoolingPower` | unit:KiloW | — | Modelled | coolingPowerKw |
| `CarbonEmissionRate` | unit:KiloGM-PER-HR | — | Modelled | carbonRate |
| `RenewableEnergyFactor` | unit:PERCENT | PT24H | Modelled | ref24h |
| `CarbonReductionVsReference` | unit:PERCENT | PT24H | Modelled | co2Savings24h (`comparedAgainst` ReferenceFacility) |
| `RenewableShareNow` | unit:UNITLESS | — | PartnerReported | (§13.2) |

PUE için tek bir özellik ve iki zaman tabanı kullanılır (envanter açık nokta 1). `gridCarbonIntensity` bir gözlem
değildir; `EmissionFactor` örneğidir. `rackCount` saklanmaz, sayılır.

### 6.8 Yenilenebilir motoru (FOI: Site; procedure = yenilenebilir motoru; `forScenario` niteleyicisi)

Saatlik (48 sa pencere): `PvPower`, `Load`, `ScheduledLoad`, `GridPower`, `BatteryChargePower`,
`BatteryDischargePower` (unit:KiloW), `BatteryStateOfCharge` (unit:PERCENT).
Aylık: `LoadEnergy`, `PvEnergy`, `RenewableEnergyUsed` (unit:MegaW-HR).

"Şu an" sinyali (`RenewableSignal`): `RenewableAvailablePower`, `Load`, `ResidualGridPower` (kW),
`RenewableMatchRatio` (%), `BatteryStateOfCharge` (%), `SurplusAheadEnergy` (unit:KiloW-HR) ve
`ShiftRecommendation` (`idtv:shiftRecommendation`). Sinyalin `phenomenonTime` değeri **model yılının saatidir**;
gerçek saatle eşlemesi `idt:modelYearHour` (xsd:int, 0–8759) niteleyicisiyle açıkça yazılır.

### 6.9 Ortak lokasyonları

- **REST sitesi:** Site, kabin ve cihaz özellikleri §6.1, §6.3 ve §6.7'deki özelliklerle aynıdır; kanıt
  `PartnerReported`. Cihazda ek olarak `CpuLoad` ve `GpuLoad` bulunur.
- **MQTT ikizi** (FOI: Site, `realizationKind = simulated`):
  - `ITLoad` (kW) ve `CoolingPower` (kW).
  - `JobCount` (unit:NUM; niteleyici durum: running / pending).
  - `BusyNodeCount` ve `NodeCount` (niteleyici havuz: cpu / gpu).
  - `CumulativeITEnergy` (unit:MegaW-HR), `CumulativeCarbon` (unit:TONNE) ve `CarbonEmissionRate`.
  - `ReturnLiquidTemperature` (statistic = max), `SupplyLiquidTemperature`.
- **CDU** (FOI: Cdu): `ElectricPower` (kW), `ReturnLiquidTemperature` (°C), `LiquidFlow` (unit:L-PER-MIN).
  gpm'den çeviri `skos:definition` içinde yazılır.

---

## 7. Sabit veri öznitelikleri

`Q(birim)` = `qudt:QuantityValue` (§2.2). Kanıt sütunu, değerin `idt:evidenceKind` alanına yazılacak değeri gösterir.

### 7.1 Mekân

| Sınıf | Öznitelik | Tip | Kard. | Kanıt | § |
|---|---|---|---|---|---|
| Site | `identifier`, `rdfs:label` | xsd:string | 1 | Inventory | 4 |
| Site | `dataSourceMode` | idtv:dataSourceMode | 0..1 | — | 4 |
| Site | `realizationKind` | idtv:realization | 0..1 | — | 2.4 |
| Site | `latitude`, `longitude` | Q(unit:DEG) | 0..1 | Assumed | 12.1 |
| Site | `distributionLossRatio` | Q(unit:UNITLESS) | 0..1 | Assumed (0,10) | 11 |
| Room | `identifier`, `rdfs:label` | xsd:string | 1 | Inventory | 5.2 |
| Room | `supplyAirSetpoint` | Q(unit:DEG_C) | 0..1 | Assumed (21,0) | 5.2 |
| Room | `raisedFloorHeight`, `wallHeight`, `wallThickness` | Q(unit:M) | 0..1 | Design (0,40 / 3,0 / 0,12) | 5.1 |
| Aisle | `containmentType` | idtv:containmentType | 1 | Assumed (hot) | 5.2 |
| Aisle | `width` | Q(unit:M) | 0..1 | Design (1,0) | 5.1 |
| Placement | `x`, `y`, `z` | Q(unit:M) | 1 | Design | 6.1, 8 |
| Placement | `yaw` | Q(unit:DEG) | 0..1 | Design | 6.1 |
| BuildingElement | `elementKind` | idtv:buildingElementKind | 1 | Design | 5.1 |
| BuildingElement | `rdfs:label`, `rdfs:comment` (envanterdeki `info`) | xsd:string | 0..1 | Design / Assumed | 5.1 |

Kaldırılanlar: `Site.hasBuilding` (bool; yerine ilişki), `Site.timestamp` (gözlemin `resultTime` alanı),
`Site.rackView` ve `BuildingElement.tone` (görünüm), `Site.deviceIntegration` (yerine `Device.integrationRole`),
`Site.inventorySource` ve `BuildingElement.source` (PROV). `min`, `max` ve `points` geometrisi tasarım dosyasında
kalır; ileride gerekirse GeoSPARQL ile eklenebilir.

### 7.2 Kabin, cihaz, tip

| Sınıf | Öznitelik | Tip | Kard. | Kanıt | § |
|---|---|---|---|---|---|
| Rack | `identifier` | xsd:string | 1 | Inventory | 6.1 |
| Rack | `rackTypeLabel` | xsd:string | 0..1 | Inventory | 6.1 |
| Rack | `powerCapacity` | Q(unit:KiloW) | 0..1 | Assumed (8,0) | 6.1 |
| Rack | `rackUnits` | xsd:positiveInteger | 1 | Inventory (42) | 6.1 |
| Rack | `width`, `depth`, `height` | Q(unit:M) | 0..1 | Design (0,6 / 1,07 / 2,0) | 5.1 |
| Rack, CoolingUnit | `rowIndex` | xsd:positiveInteger | 0..1 | Inventory | 6 |
| Mounting | `uPosition` | xsd:positiveInteger | 1 | Inventory | 7.1 |
| Mounting | `bay` | xsd:positiveInteger | 0..1 | Inventory / Assumed | 7.1 |
| Device | `identifier` | xsd:string | 1 | Inventory | 7.1 |
| Device | `deviceStatus` | idtv:deviceStatus | 1 | Inventory | 7.1 |
| Device | `integrationRole` | idtv:integrationRole | 0..* | Assumed | 7.1 |
| DeviceType | `model` | xsd:string | 1 | Assumed | 7.2 |
| DeviceType | `uHeight` | xsd:positiveInteger | 0..1 | Assumed | 7.2 |
| DeviceType | `idlePower`, `maxPower` | Q(unit:W) | 0..1 | Modelled | 7.2 |
| DeviceType | `cpuSocketCount`, `cpuCoreCount`, `gpuCount`, `psuCount`, `bladeBayCount` | xsd:nonNegativeInteger | 0..1 | Assumed | 7.2 |
| DeviceType | `memoryCapacity` | Q(unit:GigaBYTE) | 0..1 | Assumed | 7.2 |
| DeviceType | `psuRating` | Q(unit:W) | 0..1 | Assumed | 7.2 |
| DeviceType | `storageDescription`, `networkDescription` | xsd:string | 0..1 | Assumed | 7.2 (ileride bileşene açılabilir) |
| DeviceType | `lutCount`, `dspCount`, `bramCount` | xsd:nonNegativeInteger | 0..1 | Reference (DS987) | 15.4 (DeviceCapacity) |
| DeviceType | `ratedPowerLimit` | Q(unit:W) | 0..1 | Reference | 7.2 (Alveo U50 75 W) |
| DeviceType | `listPrice` | Q(unit:USD, adı doğrulanmalı) | 0..1 | Reference | 15.2 (gösterilmiyor) |
| Component | `identifier` (CPU1, DIMM A, FAN3 …) | xsd:string | 1 | Inventory | 9.5 |

Kaldırılanlar:
- `Rack.roomId` → `locatedIn`; `Rack.gpuEquipped` → sorgu; `Rack.provenance` → `rdfs:comment` ile değer başına kanıt.
- `netboxUrl` → eşleme tablosu.
- `Device.blades[]` → `Blade` + `Mounting`.
- `DeviceType.manufacturer` (string) → `madeBy`; `role` → `hasRole`.
- `cpuModel`, `gpuModel`, `accelerator`, `bladeModel` → `hasComponentType`; `hardwareSource` → PROV.

### 7.3 Güç ve soğutma ekipmanı

| Sınıf | Öznitelik | Tip | Kanıt | § |
|---|---|---|---|---|
| PowerFeed | `identifier`, `feedSide` | xsd:string, idtv:feedSide | Modelled | 6.3 |
| PowerFeed | `powerCapacity` | Q(unit:KiloW) | Assumed (8,87; formül `skos:definition`) | 6.3 |
| Pdu | `identifier` | xsd:string | Inventory / Assumed | 6.3 |
| Ups | `ratedApparentPower` | Q(unit:KiloV-A) | Assumed (20) | 5.1 |
| PowerPanel | `supplyCapacity` | Q(unit:KiloW) | Assumed (8,87) | 5.1 |
| CoolingUnit | `identifier` | xsd:string | Inventory | 8 |
| CoolingUnit | `coolingCapacity` | Q(unit:KiloW) | Assumed (18) | 8 |
| CoolingUnit | `maxAirflow` | Q(unit:M3-PER-SEC) | Measured (0,811; `room-2022`) | 8 |
| CoolingUnit | `formFactor` | idtv:formFactor | Assumed | 8 |
| CoolingUnit | `assumedCop` | Q(unit:UNITLESS) | Assumed (2,3) | 11 (KPI girdisi) |
| Luminaire (toplam) | `ratedPower` | Q(unit:KiloW) | Assumed (1,5) | 11 |
| Bmc | `firmwareRevision` | xsd:string | Assumed | 9.1 |
| BmcSensor | `identifier`, `rdfs:label`, `sensorKind` | xsd:string, idtv:sensorKind | Inventory | 9.2 |
| BmcSensor | `lowerCritical`, `lowerNonCritical`, `upperNonCritical`, `upperCritical` | Q(sensör birimi) | Assumed | 9.2 |

Soğutucu modeli (APC InRow RD ACRD100) `hasType` → DeviceType olarak yazılır (Reference, `room-2022`). BMC
üreticisi de `madeBy` ile yazılır.

Kaldırılanlar:
- `Bmc.available` / `reason`: `no_bmc`, `hasBmc` bağının olmamasıdır. `not_installed` ve `no_data` veri hattı durumudur, eşleme katmanına gider.
- `eventWindowMinutes` ve olay sayısı sınırı sorgu parametresidir.
- `psuRedundant`: SHACL kuralıyla türetilir (§12).

### 7.4 Olay ve uyarı

| Sınıf | Öznitelik | Tip | § |
|---|---|---|---|
| BmcEvent | `prov:atTime` | xsd:dateTime | 9.4 |
| BmcEvent | `eventSource` | idtv:bmcEventSource | 9.4 |
| BmcEvent | `previousState`, `newState` | idtv:sensorState | 9.4 |
| BmcEvent | `valueAtChange` | Q(sensör birimi) | 9.4 |
| AlertRule | `identifier` | xsd:string (thermal_delta_t …) | 10 |
| AlertRule | `warningThreshold`, `criticalThreshold` | Q | 10 |
| AlertRule | `evaluationWindow` | xsd:duration (PT1M, PT2M) | 10 |
| AlertRule | `aggregation` | idtv:aggregation (min-over-window, count-over-window) | 10 |
| Alert | `prov:generatedAtTime` | xsd:dateTime | **(yeni; envanterde yok)** |
| Alert | `severity` | idtv:alertSeverity | 10 |
| Alert | `observedValue` | Q | 10 |
| Alert | `rdfs:comment` | xsd:string | 10 (`description`) |

Uyarı örneğindeki `threshold` değeri kuraldan okunur, tekrar yazılmaz. Kanıt türü `Derived`.

---

## 8. Yapay zekâ çalışmaları — yeniden yapılandırma

### 8.1 Eski sınıflardan yeni kalıba

| Envanterdeki (§) | Taslakta |
|---|---|
| Model (14, 15.3, 15.4) | `Model` + `basedOnAlgorithm` + `HyperParameterSetting` + `ModelArtifact` |
| `accuracy`, `f1`, `precision`, `recall` modelin özniteliği (14) | `ModelEvaluation` (değer + ölçü + veri seti + yapılandırma) |
| QualityRow (15.2), TestResult (15.4), ModelMetrics (15.1), PowerCurveRun RMSE (15.5) | `ModelEvaluation` |
| Validation (14: 6141'de 0 uyuşmazlık) | `ModelEvaluation`; ölçü `decisionDisagreements`, referans yapılandırmaya göre |
| Validation (15.3, gösterilmiyor) | `RouterRun` üzerinde isteğe bağlı öznitelikler |
| Application (14) | `Task` |
| ComputeTarget, Target, Platform, Runtime, Worker, Notebook (hesap yönü), ServerSpec | `ComputePlatform` → `Processor` → `ExecutionConfiguration` |
| CallScenario (15.2) | `CallScenario` (`addedLatency` Q ms) |
| Benchmark, BenchmarkRun, EnergyReading (14) | `PerformanceMeasurement` (`batchSize`, `statistic`, `warmupCalls`, `measuredCalls`, `measurementBoundary`) |
| Run, RdfaxidRun, IopsPoint, EngineResult (15.2) | `PerformanceMeasurement` |
| SilStudy (15.2) | `PerformanceMeasurement` (`requestRate` 700/s, `latencyLimit` 4 ms; özellikler `Latency` p99, `OverLimitShare`, `EnergyPerInference`, `ProcessorShare`) |
| Profile (15.3) | `PerformanceMeasurement` (kanıt `MeasuredProfile`); Candidate tahminlerinin girdisi (`prov:used`) |
| DesignTable (15.2: post-route LUT, FF, BRAM, DSP, II) | `PerformanceMeasurement` (özellikler `LutUsage`, `FfUsage`, `BramUsage`, `DspUsage`, `InitiationInterval`); metin satırları ontolojiye girmez |
| Transformer (a) tablosu (15.4) | İki model × KV260 için `PerformanceMeasurement` ve `ModelEvaluation` satırları |
| RatioRow, SavingRow, BatchFigures (15.2), SavingStep (15.1), Decision (15.2) | **Saklanmaz.** Ölçümlerden sorguyla türetilir. Belgedeki sayılar karşılaştırma için tutulmak istenirse `Derived` kanıtlı `PerformanceMeasurement` + `idt:relativeTo` (karşılaştırılan yapılandırma) |
| RouterRule (15.2), Policy (15.3) | `RoutingPolicy` |
| Request, Candidate, Attempt, Event (15.3) | `InferenceRequest`, `RoutingCandidate`, `ExecutionAttempt`, `RouterEvent` |
| Node (15.5) | `Device` (simüle GPU salonunda) + `Mounting`; `inRack` → `hasMounting/inRack` |
| Job (15.5) | `BatchJob` + `GpuAssignment` |
| Mode A–E, park (15.5) | `OperatingStrategy` örnekleri |
| DemandTest (15.5), Test (15.1), powerScale WS1 (15.1) | `LoadScenario` |
| Climate (15.1) | `ClimateScenario` |
| CoolingRun (15.1), Outcome (15.5) | `ScenarioOutcome` (özet değerler) + `CoolingSetting`; kabin ve sunucu dizileri, simüle varlıklar üzerindeki gözlemlere dönüşür |
| Method (15.1), Study varsayımları (15.5) | `CoolingStudy` ve `GpuShareStudy` öznitelikleri |
| Token (15.4) | `FeatureGroup` |
| DeviceCapacity (15.4) | `DeviceType` öznitelikleri (`lutCount` …) |

### 8.2 Hesap yapısı

```
ComputePlatform (ör. KV260 kiti; Intel Core 7 240H + RTX 5060 dizüstü; Ryzen 9 7940HS + RTX 4070 dizüstü;
                 Dell R740 + Alveo U50; A100 sunucusu)
  └─ hasProcessor → Processor (processorKind: cpu | gpu | fpga)
        └─ ExecutionConfiguration (onProcessor + usesRuntime Software + viaCallPath CallScenario)
              ör. kv260-c, kv260-pynq, kv260-pynq_dma, pt_cpu, onnx_cpu, pt_gpu, onnx_gpu
```

`ExecutionConfiguration` öznitelikleri: `identifier`, `initializationTime` Q(ms) (Worker), `warmupCalls`.

### 8.3 Öznitelikler

| Sınıf | Öznitelikler |
|---|---|
| Model | `identifier`, `rdfs:label`, `decisionThreshold` (0,93 / 0,5), `artifactFormat` |
| ModelArtifact | `sha256`, `fileSize` Q(unit:KiloBYTE), `artifactFormat`, `fixedPointFormat` ("16/6") |
| HyperParameterSetting | `mls:specifiedBy` HyperParameter, `mls:hasValue`. HyperParameter örnekleri: tree_count, max_depth, learning_rate, boosting_rounds, token_count, embedding_dim, encoder_layers, attention_heads, ff_dim, dropout, quantization |
| Dataset | `identifier`, `rowCount`, `featureCount`, `positiveCount` (dolandırıcılık), `negativeCount`, `isSynthetic` (xsd:boolean), `splitDescription` ("zaman sıralı %70/%30", "%80/%20") |
| ModelEvaluation | `mls:hasValue`, `idt:evidenceKind`, `prov:wasDerivedFrom`, `sourceLocator`, `idt:evaluationSide` (d36 / paper) |
| EvaluationMeasure (örnekler) | accuracy, precision, recall, f1, cohen_kappa, roc_auc, average_precision, rmse, decision_disagreements, max_probability_difference |
| PerformanceMeasurement | §2.5 + `batchSize`, `statistic`, `measurementBoundary`, `warmupCalls`, `measuredCalls`, `requestRate` |
| CallScenario | `identifier`, `addedLatency` Q(unit:MilliSEC) |
| RoutingPolicy | `deadline` Q(ms), `routingObjective`, `latencyWeight`, `queueWeight`, `energyWeight`, `revision`, `deadlineQuantile`, `energyUsed` (bool) |
| PlacementRule | `workloadDescription`, `eligibleProcessorKind`, `preferredProcessorKind`, `rationale` |
| RouterRun | `prov:startedAtTime`, `prov:endedAtTime` (UTC); kaynak dosya özetleri eşleme ya da PROV katmanında |
| InferenceRequest | `order`, `identifier`, `batchSize`, `deadline` Q(ms), `requestStatus`, `rejectionReason`, `arrivalOffset`, `decisionOffset`, `enqueuedOffset`, `predictedFinishOffset`, `observedLatency` (hepsi Q(ms), koşu başına göre), `deadlineMissed` |
| RoutingCandidate | `candidateExclusion`, `waitTime`, `predictedMedianLatency`, `predictedP99Latency`, `predictedFinishOffset` (Q ms), `feasible`, `score`, `queueUtilisation` |
| ExecutionAttempt | `startedOffset`, `finishedOffset`, `executionTime` (Q ms), `attemptStatus` |
| RouterEvent | `routerEventType`, `timeOffset` Q(ms), `queueDepth`, `eventStatus`, `idt:evidenceKind` |
| BatchJob | `identifier`, `jobState`, `nodeCount` |
| GpuAssignment | `gpuFraction` Q(unit:UNITLESS) (0,25 / 0,5 / 1,0) |

Ölçülmeyen enerji değerleri (`energyJ`, `energyUj` "ölçülmedi") için gözlem üretilmez (§3.1 `NotMeasured`).

### 8.4 Veri setleri (örnekler)

| Örnek | Satır | Öznitelik | Not | Kaynak |
|---|---|---|---|---|
| `ds:ulb-mlg-creditcard` | 284 807 (492 dolandırıcılık) | 30 | zaman sıralı %70/%30 | d36 Tablo 11 |
| `ds:rdfaxid-bank-fraud` | 20 468 (15 030 / 5 438) | 112 | makale test kümesi 4914 | d36, rdfaxid |
| `ds:station-test` | 6141 | 112 | `ds:rdfaxid-bank-fraud` ile ilişkisi doğrulanmalı (`prov:wasDerivedFrom`?) | fpga-package |
| `ds:transformer-five-token-test` | 1500 | 5 token | adı belgede yok | d36 Tablo 23–27 |
| `ds:cooling-synthetic` | 18 300 | 7 | sentetik, %80/%20 | 15.1 |
| `ds:gpu-node-synthetic` | 4000 | 3 | sentetik, %80/%20 | 15.5 |

---

## 9. Enerji, emisyon ve senaryolar

Envanterdeki `RenewableEngineInput` ve KPI girdi tablosu, değerlerin ait olduğu varlıklara dağıtıldı:

| Değer | Taslakta | Kanıt | § |
|---|---|---|---|
| `pvPeakKw` 20, `pvSpecificYield` 1350 | `PvSystem.peakPower` Q(kWp), `PvSystem.specificYield` Q(kWh/kWp·yıl; QUDT'de yoksa yerel birim) | Assumed | 11, 12.1 |
| GES kapasite faktörü 0,1541 | Saklanmaz; türetilir (1350 / 8760) | Derived | 11 |
| `batteryKwh`, `batteryKw`, `batteryRoundTrip`, `batterySocMin/Max` | `StorageBattery` öznitelikleri | Assumed | 12.1 |
| `latitude`, `longitude` | `Site` | Assumed | 12.1 |
| `flexibleShare`, `maxHourReduction` | S2 ve S3 `OperatingStrategy` öznitelikleri | Assumed | 12.1 |
| `referenceAnnualMwh`, `referenceMinKw`, `referenceMaxKw` | `LoadScenario` (d34 referans havuzu) | Assumed (d34) | 12.1 |
| `loadMode` | Hangi `LoadScenario` örneğinin kullanıldığı (`prov:used`) | — | 12.1 |
| `referenceGridFactor` 0,431 | `EmissionFactor` örneği (`doc:d34`) | Reference | 12.1 |
| Şebeke faktörü 0,474 | `EmissionFactor` örneği (`doc:etkb-2022`, yıl 2022) | Reference | 11 |
| Sertifikalı ve şebeke yenilenebilir payı (0) | `GridConnection` öznitelikleri | Assumed | 11 |
| Soğutma COP 2,3; dağıtım kaybı 0,10; aydınlatma 1,5 kW | CoolingUnit, Site, Luminaire | Assumed | 11 |
| Referans tesis: COP 2,2, kayıp 0,1, aydınlatma 2,0 kW, kazan verimi 0,9, doğalgaz 0,202 | `ReferenceFacility` öznitelikleri + doğalgaz `EmissionFactor` | Assumed | 11 |

**EmissionFactor öznitelikleri:** `value` Q(unit:KiloGM-PER-KiloW-HR), `referenceYear` (xsd:gYear),
`scopeDescription` (ör. "Türkiye şebekesi, elektrik tüketimi"), `prov:wasDerivedFrom`.

**ScenarioOutcome (yenilenebilir) öznitelikleri:**
- Enerji, Q(unit:MegaW-HR) (yıllık; `timeWindow` P1Y): `gridEnergy`, `renewableEnergyUsed`, `surplusEnergy`,
  `shiftedEnergy`, `batteryChargeEnergy`, `loadEnergy`, `pvEnergy`.
- `renewableEnergyFactor` Q(%).
- `annualCo2` ve `co2Saving` Q(unit:TONNE), `baselineScenario` S0.
- `loadMin`, `loadMax`, `meanLoad` Q(kW).
- `usesEmissionFactor`.

D3.4 Tablo 5'teki yayımlanmış sonuçlar ayrı `ScenarioOutcome` örnekleridir (kanıt Reference, `doc:d34`). Böylece
model sonucu ile karşılaştırılabilirler.

**ScenarioOutcome (soğutma, CoolingRun):**
- `supplyAirSetpoint` Q(°C), `cop` Q, `freeCoolingFraction` Q.
- Güç bileşenleri `serverPower`, `cpuPower`, `fanPower`, `leakagePower`, `fixedPower`, `plantPower`, `totalPower`, Q(W).
- `maxCpuTemperature` Q(°C), `supplyToDemandAirflowRatio`, `physicsVerified` (bool).
- XGBoost tahminleri ayrı bir `ScenarioOutcome`'dur (kanıt Prediction) ve `prov:wasDerivedFrom` ile fizik sonucuna bağlanır.

**ScenarioOutcome (GPU paylaşımı):**
- `serverPower`, `fixedPower`, `plantPower`, `totalPower` Q(W).
- `supplyAirSetpoint`, `maxGpuTemperature` Q(°C).
- `nodesOn`, `gpusBusy` (int), `changeVsReference` Q(%).

**CoolingStudy öznitelikleri:**
- `cpuTemperatureLimit` 70, `temperatureMargin` Q(K) 3; `targetTemperature` türetilir.
- `supplySetpointGrid` (min 18, max 28,5, adım 0,5), `fanDutyGrid` (0,2 … 1,0, adım 0,05).
- `baselineSupplySetpoint` 18, `baselineCpuTarget` 50.
- COP eğrisi parametreleri.
- `sampleCount` 18 300, `trainShare` 0,8.

**GpuShareStudy:** `gpuTemperatureLimit` 85, `temperatureMargin` 3 K, `baselineSupplySetpoint` 18,
`baselineGpuTarget` 65.

**Simüle ekipman için ek tip öznitelikleri** (çalışmalardaki sunucu ve düğüm kartlarından):

| Öznitelik | Sınıf | Tip | Kanıt | § |
|---|---|---|---|---|
| `fanPower` | DeviceType | Q(unit:W) | Assumed | 15.1 (`fanW`) |
| `thermalResistance` | DeviceType | Q(unit:K-PER-W) | Assumed | 15.1 (`th`) |
| `hostPower`, `idlePower`, `standbyPower` | DeviceType | Q(unit:W) | Assumed | 15.5 (150 / 350 / 21 W) |
| `idlePower`, `maxPower` | DeviceType (GPU tipi, A100 80GB PCIe) | Q(unit:W) | Assumed | 15.5 (50 / 300 W) |
| `fixedPower` (kabin başına anahtar) | Rack (simüle) | Q(unit:W) | Assumed | 15.5 (250 W) |

**Görev (Task) örnekleri:** fraud-detection (14, 15.2–15.4), server-power-prediction ve cpu-temperature-prediction
(15.1; hedefler `p`, `t`), node-power-prediction (15.5).

**Ortak sitesi ek gözlemleri:**
- Kutu görünümündeki kabinler (FOI: Rack): `ActivePower`, `BusyNodeCount`, `NodeCount`; `servesRack` ilişkisi Cdu'dan gelir.
- `Cdu.identifier`: envanterdeki `cduNumber`.

---

## 10. Köken hedefleri (SourceDocument)

Envanter §18'deki liste korunur. Her belge için şu alanlar eklenir:
- `dcterms:identifier`,
- `dcterms:title`,
- `idt:documentVersion` (yalnız d36 için var: V1.8; diğerleri tamamlanmalı),
- `dcterms:issued`,
- `prov:wasAttributedTo` (Organization).

Değerin belgedeki yeri `idt:sourceLocator` ile yazılır ("Tablo 17b", "§6.3", "Şekil 14g").

Envanter açık nokta 5'teki yerel kişisel yol envanterden çıkarıldı (v0.2); ontolojiye de yazılmamalı. Belgeler `doc:` kimlikleriyle
anılmalı; konumları (paylaşılan klasör ya da depo) eşleme katmanında tutulmalı. Proje klasöründe D3.4, D3.6 ve D3.6
V1.8 dosyaları zaten bulunuyor.

---

## 11. Eşleme tablosu (ontoloji dışı) — şablon

Envanter §1, kaynak alan → ontoloji eşlemesinin ayrı tutulmasını istiyor. Şablon:

| Ontoloji öğesi | Kaynak sistem | Kaynak alan / metrik / anahtar | Dönüşüm | Örnek |
|---|---|---|---|---|
| `Rack.identifier` | NetBox | `rack.name` | — | K1 |
| `Rack locatedIn Room` | NetBox | `rack.location` → location slug | slug → IRI | bitnet-room |
| `Mounting.uPosition` | NetBox | `device.position` | int | 25 |
| `Device hasType DeviceType` | NetBox | `device_type.slug` | slug → IRI | |
| `DeviceType madeBy` | NetBox | `manufacturer.name` | ad → IRI | Dell |
| `DeviceType.idlePower` | NetBox | özel alan `idle_power_w` | W | |
| `DeviceType.maxPower` | NetBox | güç portu `maximum_draw` | W | |
| `DeviceType.psuRating` | NetBox | özel alan `psu_rating_w` | W | |
| `Placement.x/y/z`, `yaw` | NetBox | özel alanlar `x_m`, `y_m`, `z_m`, `yaw_deg` | m, ° | |
| `Rack.rackUnits` | NetBox | `u_height` | int | 42 |
| `PowerUsageEffectiveness` | Prometheus | kayıt kuralı `dc:pue:ratio` | — | (açık nokta 1) |
| `TimeseriesPoint` (v0.2, §16.1) | Prometheus | metrik adı + etiketler; satır anahtarı = noktanın `seriesId` değeri | — | K1-inlet-top |
| BMC gözlemleri | Prometheus (ipmi_exporter) | *(metrik adları envanterde yok — tamamlanmalı)* | | |
| Ortak MQTT | MQTT | `power`, `system`, `cdu/<n>`, `jobs/<id>` konuları | gpm × 3,785 → L/dk | |
| `netboxUrl`, ortak `url/host/ip`, kaynak `sha256` | — | — | Yalnızca bu tabloda tutulur | |

Prometheus metrik adlarının tam listesi envanterde yok; eşleme tablosunun tamamlanması için kod tabanından
çıkarılmalı.

---

## 12. Doğrulama kuralları (SHACL taslağı)

1. **Montaj:** `uPosition ≥ 1` ve `uPosition + DeviceType.uHeight − 1 ≤ Rack.rackUnits`. Aynı kabinde iki cihazın U
   aralıkları çakışmaz (bıçaklar hariç; onların `bay` değeri tekildir).
2. **Tekillik:** Her `Device`'ın tam olarak bir `hasType` değeri ve en çok bir `hasMounting` değeri vardır.
3. **Besleme:** Bitnet sitesinde her kabinin A ve B tarafında birer `PowerFeed`'i vardır (siteye özel kural).
4. **Birim:** Her `qudt:QuantityValue` tam olarak bir `qudt:unit` ve bir `idt:evidenceKind` taşır.
5. **Köken:** Kanıt türü `Assumed` ise `prov:wasDerivedFrom doc:assumptions` zorunludur. `Reference` ise bir
   `SourceDocument` ve `sourceLocator` zorunludur.
6. **Gözlem:** Her gözlemde tam olarak bir `observedProperty`, `hasFeatureOfInterest`, `hasResult` ve
   `resultTime` bulunur. `madeBySensor` ile `usedProcedure` değerlerinden **tam olarak biri** vardır.
7. **Eşikler:** BMC eşikleri `lowerCritical < lowerNonCritical < upperNonCritical < upperCritical` sırasını izler
   (tanımlı olanlar). Uyarı kurallarında üst eşikler için `warningThreshold < criticalThreshold` geçerlidir.
8. **Oranlar:** Tanımı gereği sınırlı olan özellikler kendi aralığında kalır. [0, 1] aralığındakiler: şarj
   penceresi, verimler, paylar, tahsis kesri, fan oranı ve karar eşiği. [0, 100] aralığındakiler: nem, yük,
   kullanım ve şarj durumu yüzdeleri. Kural birime göre değil özelliğe göre uygulanır, çünkü unit:UNITLESS her
   zaman [0, 1] demek değildir (COP, PUE ve yük yoğunlaşma göstergesi 1'i aşar). Referansa göre değişim
   yüzdeleri negatif olabilir. (v0.2 düzeltmesi; `ontology/idt-shapes.ttl`.)
9. **Batarya:** `0 ≤ socMin < socMax ≤ 1`.
10. **PSU yedekliliği** (türetme kuralı): `(psuCount − 1) × psuRating ≥ maxPower` ise cihaz `idt:PsuRedundant`
    sınıfına girer.
11. **Yönlendirme:** `feasible = false` olan bir `RoutingCandidate` ya `candidateExclusion` taşır ya da
    `predictedFinishOffset > deadline` koşulunu sağlar.
12. **Ortak verisi:** `realizationKind = partner` olan bir sitenin gözlemlerinde kanıt türü `PartnerReported` olur.
13. **Simüle kopya:** `representsReal` hedefi `realizationKind = physical` olmalıdır.
14. **Nokta tutarlılığı** (v0.2): Her `TimeseriesPoint` tam olarak bir `observedProperty`, bir `qudt:unit` ve bir
    `isPointOf` taşır. `fromPoint` ile bağlı bir gözlemin FOI'si, özelliği ve niteleyicileri, yazılmışsa noktadakiyle
    aynıdır.
15. **Yedeklilik** (v0.2): `redundancyScheme = N+1` olan bir grubun en az 2 üyesi vardır. `2N` olan bir grubun tam
    olarak 2 `PowerPath` üyesi vardır.
16. **İş zamanları** (v0.2): `submitTime ≤ startTime ≤ endTime`.
17. **Sayaç** (v0.2, uyarı düzeyinde, SHACL-SPARQL): `CumulativeEnergy` iki `counterResetTime` arasında azalmaz.

---

## 13. Örnek (Turtle)

```turtle
@prefix idt:   <https://w3id.org/idt4gdc/ontology#> .
@prefix ev:    <https://w3id.org/idt4gdc/vocab/evidence/> .
@prefix hl:    <https://w3id.org/idt4gdc/vocab/heightLevel/> .
@prefix stat:  <https://w3id.org/idt4gdc/vocab/statistic/> .
@prefix doc:   <https://w3id.org/idt4gdc/doc/> .
@prefix op:    <https://w3id.org/idt4gdc/ontology/property/> .
@prefix room:  <https://w3id.org/idt4gdc/data/idt-bitnet/room/> .
@prefix rack:  <https://w3id.org/idt4gdc/data/idt-bitnet/rack/> .
@prefix dev:   <https://w3id.org/idt4gdc/data/idt-bitnet/device/> .
@prefix type:  <https://w3id.org/idt4gdc/data/device-type/> .
@prefix proc:  <https://w3id.org/idt4gdc/data/procedure/> .
@prefix ml:    <https://w3id.org/idt4gdc/data/ml/> .
@prefix cfg:   <https://w3id.org/idt4gdc/data/exec-config/> .
@prefix sosa:  <http://www.w3.org/ns/sosa/> .
@prefix qudt:  <http://qudt.org/schema/qudt/> .
@prefix unit:  <http://qudt.org/vocab/unit/> .
@prefix prov:  <http://www.w3.org/ns/prov#> .
@prefix mls:   <http://www.w3.org/ns/mls#> .
@prefix rdfs:  <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd:   <http://www.w3.org/2001/XMLSchema#> .

# Kabin: envanter değerleri düz, varsayım değeri kökenli QuantityValue
rack:K1 a idt:Rack ;
    idt:identifier "K1" ;
    idt:locatedIn room:bitnet-room ;
    idt:rackUnits 42 ;
    idt:rowIndex 1 ;
    idt:powerCapacity [ a qudt:QuantityValue ;
        qudt:numericValue 8.0 ; qudt:unit unit:KiloW ;
        idt:evidenceKind ev:Assumed ;
        prov:wasDerivedFrom doc:assumptions ] .

# Cihaz: montaj ara sınıfla; oda zincirden çıkarılır
dev:K4-U25 a idt:Device ;
    idt:identifier "K4-U25" ;
    idt:hasType type:dell-r740-alveo-u50 ;
    idt:hasMounting [ a idt:Mounting ; idt:inRack rack:K4 ; idt:uPosition 25 ] ;
    idt:hasComponent dev:K4-U25-CPU1 ;
    idt:hasBmc dev:K4-U25-bmc .

# Telemetri: yükseklik niteleyicili modellenen gözlem
[] a idt:Observation ;
    sosa:hasFeatureOfInterest rack:K1 ;
    sosa:observedProperty op:InletAirTemperature ;
    idt:heightLevel hl:top ;
    sosa:usedProcedure proc:room-thermal-model ;
    sosa:hasResult [ a qudt:QuantityValue ; qudt:numericValue 23.4 ; qudt:unit unit:DEG_C ] ;
    sosa:resultTime "2026-11-27T10:00:05Z"^^xsd:dateTime ;
    idt:evidenceKind ev:Modelled .

# Model değerlendirmesi: doğruluk modelin değil, değerlendirmenin özniteliği
ml:xgb112-station a idt:Model ;
    idt:basedOnAlgorithm ml:XGBoost ;
    idt:addressesTask ml:fraud-detection ;
    idt:trainedOn ml:rdfaxid-bank-fraud .

[] a idt:ModelEvaluation ;
    idt:evaluatesModel ml:xgb112-station ;
    mls:specifiedBy ml:accuracy ;
    mls:hasValue 0.9308 ;
    idt:onDataset ml:station-test ;
    idt:evidenceKind ev:Measured ;
    prov:wasDerivedFrom doc:fpga-package .

# Performans ölçümü: istatistik, toplu iş boyutu ve kanıt alt türü niteleyici olarak
[] a idt:PerformanceMeasurement ;
    sosa:hasFeatureOfInterest cfg:kv260-c ;
    idt:forModel ml:xgb200-kv260 ;
    sosa:observedProperty op:Latency ;
    idt:statistic stat:single ;
    idt:batchSize 1 ;
    sosa:hasResult [ a qudt:QuantityValue ; qudt:numericValue 1.24 ; qudt:unit unit:MicroSEC ] ;
    idt:evidenceKind ev:RtlSimulation ;
    prov:wasDerivedFrom doc:d36 ;
    idt:sourceLocator "Table 17f" .
```

---

## 14. Ekip kararı gereken açık noktalar

1. **Ad alanı:** `w3id.org/idt4gdc` kaydı mı yapılacak, yoksa kurum alan adı mı kullanılacak?
2. **Standart sürümleri:** Brick, QUDT ve ML-Schema sürümleri seçilmeli; §4'teki aday IRI'ler (özellikle Brick UPS,
   PV, aydınlatma, yangın sınıfları ile `brick:CRAC`) o sürüme göre doğrulanmalı. Rack ve Device yerel sınıf kalır.
3. **GES ve batarya gerçek mi?** Varsayım kaydında oldukları için şimdilik `hypothetical` öneriliyor. Odada fiziksel
   bir GES varsa `physical` olmalı.
4. **Güç zinciri:** UPS → pano → besleme bağı gerçek odada doğrulanmalı (§5.3).
5. **Soğutma çalışmasının geometrisi:** Kabin ve sunucular gerçek odanın birebir kopyası mı (`representsReal`), yoksa
   ölçeklenmiş ayrı bir oda mı?
6. **Run:ai GPU salonu:** Ayrı bir simüle `Site` mi, yoksa `GpuShareStudy` içinde yalnızca senaryo varlığı mı?
7. **`parity` kanıt kodu** (§15.3): anlamı doğrulanmalı. Ölçülen bir uyum kontrolüyse `Measured` altına taşınmalı.
8. **`ds:station-test` (6141) ile RD-FAXID test kümesi (4914):** Aralarındaki ilişki doğrulanmalı (envanter
   §15.6'da da "belgede doğrulanmadı" notu var).
9. **D4.4 Tablo 5 / Tablo 2 atfı:** Envanter açık nokta 4 hâlâ geçerli; `sourceLocator` değeri buna bağlı.
10. **Saklama stratejisi:** Telemetri sanal graf (OBDA) ile mi sunulacak, yoksa yalnızca anlık görüntü olarak mı RDF'e
    aktarılacak?
11. **Türetilmiş değerler:** `Derived` kanıtlı değerler (PUE anlık, cihaz ΔT, kapasite kullanımı …) saklanacak mı,
    yoksa yalnızca tanımlanıp sorguyla mı hesaplanacak? Taslak ikincisini öneriyor.
12. **Ortak arıza noktası** (v0.2): A ve B besleme yolları aynı UPS'ten mi besleniyor? Öyleyse UPS ortak bir
    `FailureDomain`'dir (§16.3).
13. **Kimlik bilgileri** (v0.2): Seri numarası, demirbaş numarası ve kurulum tarihi NetBox'ta tutuluyor mu? Tutuluyorsa
    envantere eklenip §16.6 öznitelikleri örneklenebilir.
14. **Kablo türleri** (v0.2): Alveo sunucusu–dizüstü ve dizüstü–KV260 bağlantıları hangi türde (USB, JTAG, Ethernet)?
    (§16.7)
15. **Konum ve saat dilimi** (v0.2): Enlem 41 ve boylam 29 değerleri sitenin gerçek konumu mu? Saat dilimi
    "Europe/Istanbul" mu? (§16.8)
16. **Kullanıcı ve proje verisi** (v0.2): IDT iş sahibini (kullanıcı ya da proje) gösterecek mi? Gösterecekse
    `Account` sınıfı örneklenir (§16.5).

---

## 15. Kapsam denetimi — envanter bölümleri nereye gitti

| Envanter § | Taslakta | Durum |
|---|---|---|
| 0 Kapsam | 4.1, 2.4 | Karşılandı |
| 1 Uyarılar, kanıt türleri | 2, 3.1 | Karşılandı; kanıt listesi birleşti |
| 2 Sınıf ağacı | 4 | Yeniden düzenlendi |
| 3 İlişkiler | 5 | Bütün satırlar taşındı; `hasPlacement`, `mountedIn`, `assignedTo`, `belongsTo` ara sınıfa dönüştü; `hasLocation` → `PartnerConnection connectsToSite` (§13.1) |
| 4 Site | 7.1 | Karşılandı; dört alan kaldırıldı (gerekçeli) |
| 5.1 Bina | 4.1, 4.2, 7.1 | Etkin öğeler ekipmana taşındı; geometri kapsam dışı |
| 5.2 Oda | 6.5, 7.1 | Kapatma bilgisi Aisle'a taşındı |
| 6.1–6.3 Kabin, besleme | 6.1, 6.2, 7.2, 7.3 | Karşılandı |
| 7 Cihaz | 6.3, 7.2 | Karşılandı; serbest metinler tip bağına dönüştü |
| 8 Soğutucu | 6.4, 7.3 | Karşılandı |
| 9 BMC | 6.6, 7.3, 7.4 | Karşılandı; PsuReading gözleme dönüştü |
| 10 Uyarı | 4.4, 7.4 | Karşılandı; AlertRule ayrıldı; zaman damgası eklendi |
| 11 KPI | 6.7, 9 | Karşılandı; girdiler varlıklara dağıtıldı |
| 12 Yenilenebilir | 6.8, 9 | Karşılandı |
| 13 Ortak | 4.7, 6.9 | Karşılandı. `PartnerConnection` öznitelikleri: `identifier`, `connectionProtocol`, `connectionStatus`, `errorText`, `isSample`, `lastValidSnapshotTime` (xsd:dateTime), `connectsToSite`. `racks` ve `devices` sayıları sorguyla bulunur. `cdu` (gösterilen) görünüm bilgisidir, ontolojiye girmez |
| 14 FPGA istasyonu | 4.2, 8 | Karşılandı. Notebook bileşenleri (`cpu`, `gpu`, `ram`) `DeviceType` + `hasComponentType` ile yazılır |
| 15.1–15.6 AI çalışmaları | 8, 9 | Karşılandı; eşleme 8.1'de |
| 16 Gösterilmeyen değerler | — | Envanterle aynı karar: eklenmedi. Not: `cop`, `freeFraction`, `supplyRatio` §15.1 tablosunda da geçiyor; ScenarioOutcome'da isteğe bağlı |
| 17 Açık noktalar | 6.7 (1), 14 (4, 9), 10 (5) | 2 ve 3 için ek iş gerekmiyor: 24 sa pencerenin gerçek kapsamı `phenomenonTime` ile yazılır; yıllık CO₂ birimi unit:TONNE |
| 18 Belgeler | 10 | Karşılandı; sürüm ve konum alanları eklendi |

---

## 16. Diğer ontolojilerle karşılaştırmadan gelen eklemeler (v0.2)

Karşılaştırılan ontolojiler:
- Mapped Datacenter Ontology,
- WattSchema Core v1.0,
- UPM devops-infra Data Center 1.0.0,
- Unified ODA Ontology (Khan ve Bartolini, 2025).

Fiziksel güvenlik ontolojisinin kaynağına erişilemedi; ondan gelen öneriler doğrulanmamıştır (§16.10).

**Envanter kuralı korunuyor.** Her eklemenin **veri dayanağı** belirtilir:
- **Var:** Envanterde karşılığı olan veri var; örneklenir.
- **Kısmen:** Bir bölümü envanterde var. Olmayan kısım şemada isteğe bağlı (0..1) tanımlanır, ama envantere veri
  eklenmeden örneklenmez.
- **Yok:** Yalnızca §16.10'daki ayrılmış adlar listesine girer.

### 16.1 Zaman serisi noktası (`TimeseriesPoint`)

**Kaynak fikir:** Mapped (`hasPoint` / `hosts`), WattSchema (`TelemetryPoint`, `TelemetryStream`), Brick zaman serisi
referansı. **Dayanak:** Var (§6–8'deki 5 sn serileri; §9 Prometheus).

Bir varlığın bir özelliğinin **kalıcı ölçüm kanalı**dır. Tek tek gözlemler bu kanala bağlanır. Böylece telemetri
Prometheus'ta kalırken ontoloji "hangi seri neyi ölçüyor" sorusunu yanıtlayabilir.

| Öğe | Tanım | Kard. | Hizalama |
|---|---|---|---|
| `idt:TimeseriesPoint` (sınıf) | Varlık × özellik × niteleyiciler için ölçüm kanalı | — | `brick:Point` (aday) |
| `hasPoint` / `isPointOf` | Equipment / Mekân / Site / ComputePool / EnergyMeter → TimeseriesPoint | 0..* / 1 | `brick:hasPoint` |
| `pointProducedBy` | TimeseriesPoint → BmcSensor ya da ModellingProcedure | 1 | Mapped `isHostedBy` ayrımı |
| `fromPoint` | Observation → TimeseriesPoint | 0..1 | |
| `observedProperty` | TimeseriesPoint → ObservableProperty | 1 | `sosa:observedProperty` |
| Niteleyiciler | `heightLevel`, `phase`, `voltageKind`, `statistic`, `aggregation` | 0..* | §2.5 |
| `qudt:unit` | Serinin birimi | 1 | QUDT |
| `samplingInterval` | xsd:duration (ör. PT5S) | 0..1 | |
| `idt:evidenceKind` | Serinin varsayılan kanıt türü | 1 | §3.1 |
| `timeseriesReference` | → `idt:TimeseriesReference` (`storeId`, `seriesId`) | 0..1 | Brick zaman serisi referansı (aday) |

**Kurallar:**
- `fromPoint` ile bağlanan bir gözlem; FOI, özellik, niteleyici, birim ve kanıt bilgilerini noktadan alır. Bunlar gözlemde
  tekrar yazılmaz; yazılırsa noktadakiyle aynı olmalıdır (§12 kural 14).
- Prometheus metrik adı **noktada değil, eşleme tablosunda** tutulur (§11: nokta → metrik). `seriesId` yalnızca
  eşleme tablosundaki satırın anahtarıdır.

```turtle
# §13'teki önekler geçerli; ek önek:
@prefix pt: <https://w3id.org/idt4gdc/data/idt-bitnet/point/> .

pt:K1-inlet-top a idt:TimeseriesPoint ;
    idt:isPointOf rack:K1 ;
    sosa:observedProperty op:InletAirTemperature ;
    idt:heightLevel hl:top ;
    qudt:unit unit:DEG_C ;
    idt:samplingInterval "PT5S"^^xsd:duration ;
    idt:pointProducedBy proc:room-thermal-model ;
    idt:evidenceKind ev:Modelled ;
    idt:timeseriesReference [ idt:storeId "prometheus-idt" ; idt:seriesId "K1-inlet-top" ] .
```

### 16.2 Enerji sayacı ve birikimli enerji

**Kaynak:** Mapped (`Electrical_Meter`, `Active_Energy_Sensor`), WattSchema (`UtilityMeterType`, `PQMeterType`).
**Dayanak:** Var. 24 sa PUE ve REF, enerji sayaçlarının farkından hesaplanıyor (§11); simülatör yeniden başlayınca
sayaçlar sıfırlanıyor (§17 açık nokta 2). Ortak ikizinin `energyMwh` değeri de birikimli enerjidir (§13.3).

| Öğe | Tanım | Hizalama |
|---|---|---|
| `idt:EnergyMeter` ⊑ Equipment | Enerji sayacı. Bitnet'te simülatörün sanal sayaçlarıdır (`realizationKind = simulated`) | Brick elektrik sayacı sınıfı (aday) |
| `meterScope` | SKOS `idtv:meterScope`: facility, it, cooling, lighting, renewable, grid | |
| `meters` | EnergyMeter → Site / Rack / PowerFeed / EnergySystem | `brick:meters` (aday) |
| ObservableProperty `CumulativeEnergy` | unit:KiloW-HR; `aggregation = cumulative` | |
| `counterResetTime` | Sayacın son sıfırlanma zamanı (xsd:dateTime); TimeseriesPoint üzerinde | |

**PUE tanımı:** 24 sa PUE'nin `skos:definition` değeri şöyle güncellenir: "facility kapsamlı sayacın Δ`CumulativeEnergy`
değerinin, it kapsamlı sayacın Δ`CumulativeEnergy` değerine oranı; pencere = max(PT24H, son sıfırlamadan bu yana
geçen süre)". Gözlemin `phenomenonTime` değeri gerçek pencereyi taşır. Bu, açık nokta 2'yi kapatır.

`Frequency` (Hz) ve güç kalitesi (THD) için IDT'de veri yok. Bunlar yalnızca §16.10'da ayrılmış ad olarak durur.

### 16.3 Güç yolu, yedeklilik grubu ve hata alanı

**Kaynak:** WattSchema ("redundancy blocks", "failure domains"), Mapped (`Electrical_System`, `Standby_CRAC`).
**Dayanak:** Var. Her kabinde A ve B beslemesi var (§6.3). PSU'lardan biri A'ya, diğeri B'ye bağlı (§3). PSU
yedekliliği (`psuRedundant`) hesaplanıyor (§9.1). Tek soğutucu var (§8).

| Öğe | Tanım | Hizalama |
|---|---|---|
| `idt:EquipmentGroup` | Ekipman koleksiyonlarının üst sınıfı | Brick koleksiyon sınıfı (aday) |
| `idt:PowerPath` ⊑ EquipmentGroup | Bir besleme yolu (A yolu, B yolu): `feeds` zincirindeki öğeler | |
| `idt:RedundancyGroup` ⊑ EquipmentGroup | Birbirinin yedeği olan üyeler. `redundancyScheme` (SKOS: N, N+1, 2N, 2N+1), `requiredCapacity` Q(kW) | |
| `idt:FailureDomain` ⊑ EquipmentGroup | Tek bir arızada birlikte devre dışı kalan ekipman | |
| `hasMember` | EquipmentGroup → Equipment / PowerPath | `brick:hasPart` (koleksiyon) |
| `onPath` | PowerFeed / Pdu / PowerSupplyUnit → PowerPath | |

**Bitnet örnekleri:**
- Her cihaz için bir RedundancyGroup: üyeleri cihazın PSU'larıdır, `redundancyScheme = N+1`. Envanterdeki
  `psuRedundant` kuralı bunun özel bir durumudur: PSU'lar **farklı** PowerPath'lerdeyse yedeklilik yol düzeyinde de
  sağlanır.
- Soğutma: `IRC-R1` tek üyeli bir RedundancyGroup'tur ve `redundancyScheme = N`'dir. Yani yedek soğutma yoktur.
- A ve B yolları aynı UPS'ten besleniyorsa, o UPS ortak bir FailureDomain'dir. Bu §14 açık nokta 12'ye bağlıdır.

### 16.4 Hesap kümesi ve kaynak havuzu (`ComputePool`)

**Kaynak:** Unified ODA (`HPCSystem` katmanı), devops-infra (`ResourceGroup`). **Dayanak:** Var: MQTT ikizindeki CPU
ve GPU havuzları (§13.3), Run:ai GPU salonu (§15.5), soğutma çalışmasındaki oda sunucuları (§15.6).

| Öğe | Tanım |
|---|---|
| `idt:ComputePool` ⊑ EquipmentGroup | Birlikte zamanlanan hesap düğümleri |
| `poolKind` | SKOS: cpu, gpu, mixed |
| `hasPool` | Site → ComputePool |
| `hasMember` | ComputePool → Device |
| `scheduledBy` | ComputePool → Software (ör. Run:ai, ortak zamanlayıcı) |

§6.9'daki `BusyNodeCount` ve `NodeCount` gözlemleri artık havuz niteleyicisi yerine **FOI = ComputePool** ile yazılır.

### 16.5 İşin yaşam döngüsü ve iş başına enerji

**Kaynak:** Unified ODA (`Job`, `JobMetric`, `User`, `groupId`, `exitCode`, kuyruk bekleme süresi).
**Dayanak:** Kısmen.
- **Var:** ortak işleri (`jobId`, `state`, `nodeCount`, §13.3), Run:ai işleri (kesir ve yerleşim, §15.5),
  AutoRouter isteklerinin zamanları (§15.3).
- **Yok:** kullanıcı, proje ve çıkış kodu.

| Öğe | Tanım | Dayanak |
|---|---|---|
| `submitTime`, `startTime`, `endTime` | Workload üzerinde (xsd:dateTime) | Kısmen. AutoRouter'ın koşuya göre ms cinsinden değerleri (`arrivalOffset` …) bunların göreli biçimidir |
| `queueWaitTime` | Q(s); Derived (= başlama − gönderim) | Kısmen |
| `workloadState` | SKOS birleşimi: pending, running, completed, rejected, failed. `requestStatus` ve ortak `state` buna eşlenir | Var |
| `idt:WorkloadAllocation` (n-li) | Workload → {Device ya da Gpu, `fraction`, `time:Interval`} | Var. `GpuAssignment` bunun alt sınıfı olur |
| `runsInPool` | Workload → ComputePool | Var |
| `submittedBy` → `idt:Account` (kullanıcı ya da proje), `exitStatus` | Şemada isteğe bağlı | Yok; örneklenmez |
| ObservableProperty `WorkloadEnergy` | unit:KiloW-HR; FOI = Workload; Derived | Var (Run:ai sonuçları sunucu başına güç veriyor) |
| ObservableProperty `WorkloadCarbon` | unit:KiloGM; FOI = Workload; Derived; `usesEmissionFactor` | Var |

**Tanımlar:**
- `WorkloadEnergy` = Σ (cihaz gücü × `fraction` × aralık süresi), işin bütün tahsisleri üzerinden.
- `WorkloadCarbon` = `WorkloadEnergy` × o zamanki emisyon faktörü.

AutoRouter'da enerji ölçülmediği için (`NotMeasured`) istekler için bu gözlemler üretilmez.

### 16.6 Ekipman kimlik bilgileri

**Kaynak:** WattSchema, OPC UA DI üzerinden (`Manufacturer`, `Model`, `SerialNumber`, `SoftwareRevision`,
`NetworkAddress`). **Dayanak:** Kısmen.
- **Var:** üretici ve model (§7.2), BMC firmware'i (§9.1).
- **Yok:** seri numarası, demirbaş numarası, kurulum ve söküm tarihi.

| Öznitelik | Sınıf | Tip | Dayanak | Hizalama |
|---|---|---|---|---|
| `firmwareRevision` | Equipment (Bmc'den genellendi) | xsd:string | Var (BMC) | OPC UA DI SoftwareRevision (aday) |
| `serialNumber`, `assetTag` | Equipment | xsd:string | Yok | OPC UA DI SerialNumber (aday) |
| `installDate`, `decommissionDate` | Equipment | xsd:date | Yok | |

OPC UA DI'nin RDF karşılığının IRI'leri kullanılacak sürüme göre doğrulanmalıdır.

### 16.7 Ağ katmanı (asgari)

**Kaynak:** devops-infra (`NetworkSegment`, `IPNetwork`, `IPAddress`, `DataCenterConnection`: `bandwidth`, `delay`,
`packetLoss`). **Dayanak:** Kısmen.
- **Var:** `networkDescription` metni (ör. "2× 10 GbE SFP+", §9.5), network-switch rolü (§7.2), ortak bağlantısının
  adresi (§13.1).
- **Yok:** segment ve IP planı.

| Öğe | Tanım | Dayanak |
|---|---|---|
| `idt:NetworkInterface` ⊑ Component | `interfaceSpeed` Q(unit:GigaBIT-PER-SEC), `mediaType` (SKOS: sfp-plus, rj45, …) | Var (metin bu öğelere açılır) |
| DeviceType `networkPortCount` | xsd:nonNegativeInteger | Var |
| `idt:NetworkLink` | NetworkInterface ↔ NetworkInterface | Yok; şemada isteğe bağlı |
| `connectionKind` | `cabledTo` bağının türü (SKOS: ethernet, usb, jtag, pcie, power). `cabledTo` bir `idt:Cabling` ara sınıfına dönüşür | Kısmen: kablo güzergâhı var, türü yok (§14 açık nokta 14) |
| PartnerConnection gözlemleri `NetworkLatency` (ms), `ConnectionAvailability` | | Yok; tanım olarak |

IP adresleri ve segmentler **ontolojiye değil**, eşleme ya da CMDB katmanına gider. Bu hem envanter kuralına hem
güvenliğe uygundur. Gerekirse devops-infra `network:` ad alanına `rdfs:seeAlso` ile atıf yapılır.

### 16.8 Konum, saat dilimi ve zaman

**Kaynak:** devops-infra (`Location`: city, region, timezone, lat/long), Unified ODA (`Time`), W3C OWL-Time.
**Dayanak:** Var.
- Enlem ve boylam envanterde var (§12.1).
- Günlük iş katsayısı ve güneş saati yerel saate bağlı (§7.3, §12.1).
- 10 dk, 24 sa ve model yılı pencereleri kullanılıyor (§9.1, §11, §12).

| Öğe | Değişiklik |
|---|---|
| Site `latitude`, `longitude` | Hizalama `wgs84_pos:lat` / `wgs84_pos:long` (devops-infra ile aynı). Değerler (41, 29) varsayım kaydında; doğrulanmalı |
| Site `timeZone` | xsd:string, IANA biçiminde (ör. "Europe/Istanbul"). Assumed; doğrulanmalı (§14 açık nokta 15) |
| Site `city`, `region` | xsd:string, isteğe bağlı |
| `sosa:phenomenonTime` | Değeri `time:Instant` ya da `time:Interval` (`time:hasBeginning`, `time:hasEnd`). `idt:timeWindow` (xsd:duration) yalnızca nominal pencere olarak kalır |
| Model yılı | `idt:modelYearHour`, `idt:ModelYear` örneğine bağlanır (8760 saatlik, saat dilimi = Site saat dilimi). Böylece "şu an" sinyalinin gerçek saatle eşlemesi tanımlı olur |

### 16.9 Gerilim türü ve faz

**Kaynak:** WattSchema (`Phase_L1`, `Phase_L2`, `Phase_L3`, `Phase_LN`, `Phase_LL`).
**Dayanak:** Var. Gerilim 400 V'tur (§6.2). PSU akımı V/√3 ile hesaplanıyor (§9.2). Besleme kapasitesi
√3 × 400 V × 16 A × %80 ile hesaplanıyor (§6.3).

- `idtv:phase` şeması genişler: L1, L2, L3 (iletken); L1-N, L2-N, L3-N (hat-nötr); L1-L2, L2-L3, L3-L1 (hat-hat).
- Yeni niteleyici `idtv:voltageKind`: line-to-line, line-to-neutral.
- Kabin `Voltage` gözlemi: `voltageKind = line-to-line` (400 V). PSU `InputCurrent` tanımı açıkça
  V_LN = V_LL / √3 kullanır.

### 16.10 Kapsam genişlerse: ayrılmış adlar

Bunlar IDT'de bugün **verisi olmayan** kavramlardır; örneklenmez. Adları şimdiden ayrılıp hizalanırsa ileride
eklenmeleri yapıyı bozmaz.

| Kavram | Ayrılan idt adı | Hizalama adayı (kaynak) |
|---|---|---|
| Trafo, şalt, kesici | `Transformer`, `Switchgear`, `CircuitBreaker` | Mapped, WattSchema |
| Jeneratör, ATS, STS | `Generator`, `AutomaticTransferSwitch`, `StaticTransferSwitch` | `brick:Generator`, `brick:Automatic_Transfer_Switch` (WattSchema eşdeğerlikleri) |
| Busway, uzak güç panosu | `Busway`, `RemotePowerPanel` | Mapped, WattSchema |
| Koruma ve kontrol | `protects`, `controls`, `Setpoint` sınıfı (bugünkü ayar noktası öznitelikleri buna taşınabilir) | WattSchema |
| UPS ve batarya telemetrisi | `UpsOperatingMode`, `BatteryStringVoltage`, `BatteryRuntime` | WattSchema |
| Frekans, güç kalitesi | `Frequency`, `VoltageThd`, `CurrentThd` | Mapped, WattSchema |
| Soğutma tesisi | `Chiller`, `CoolingTower`, `DryCooler`, `Crah`, `RearDoorHeatExchanger`, `CondenserUnit` (ACRD100'ün dış ünitesi) | Mapped |
| Ekonomizer | `Economizer` | Mapped. **Kısmen dayanak:** soğutma çalışmasındaki `econ_cold` ve `econ_mild` iklimleri ile `freeFraction` (§15.1). Gerçek odada yok; gerekirse yalnızca çalışmanın simüle ekipmanı olarak eklenir |
| Sızıntı ve çevre izleme | `LeakDetectionSystem`, `RackEnvironmentalMonitor` | Mapped |
| İşletim belgeleri | `OperatingProcedure` (SOP), `MethodOfProcedure`, `MaintenanceRecord`, `FirmwarePackage` | WattSchema. Köken hedefi olan `SourceDocument`'tan ayrıdır; bunlar operasyonel varlıklardır |
| Mekân türleri, kiracı | `Floor`, `ElectricalRoom`, `BatteryRoom`, `Tenant` ⊑ Organization + `servesTenant` | Mapped |
| Fiziksel güvenlik | `SecurityZone`, `AccessControlPoint`, `SecurityControl` (ISO/IEC 27002) | Kaynak doğrulanmadı |
| Ek standartlar | ASHRAE 223P, OPC UA DI, RealEstateCore, IFC | WattSchema'nın hizalama kümesi |

### 16.11 Taslağın güçlü yanları (değiştirilmeyenler)

Karşılaştırılan ontolojilerde şu öğelerin karşılığı yok; bu yüzden olduğu gibi korunur:
- Değer başına kanıt türü ve köken (§2.2, §3.1).
- QUDT birimlerinin her değere bağlanması.
- SOSA tabanlı gözlem modeli. Unified ODA kendi `Sensor` ve `SensorReading` sınıflarını kullanıyor.
- Senaryo ve simülasyon ayrımı (§4.5).
- ML modeli ve değerlendirmesi (§8).
- Yenilenebilir enerji ve emisyon faktörü modeli (§9).
- Uyarı ve uyarı kuralının sınıf olarak modellenmesi. WattSchema'da alarm yalnızca bir enum.
