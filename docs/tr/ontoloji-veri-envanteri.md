# IDT veri envanteri — ontoloji çalışması için referans

Bu belge, IDT demo tarafında **gösterilen ya da kullanılan** bütün verileri ve veri özniteliklerini listeler.
Yeni ontoloji çalışmasının kaynağıdır: her sınıf, ilişki ve öznitelik buradaki bir satıra dayanmalıdır.
Burada olmayan bir kavram ontolojiye eklenmez.

**Sürüm notu (v0.2 uyumu):** Bu belge ontoloji şema taslağı v0.2 ile hizalandı.
- Şema kararları (sınıflar, ilişkiler, sözlükler, kurallar): `ontoloji-sema-taslagi.md`.
- Makinece okunur karşılığı: `ontology/` klasörü.
- Bu belge **veri listesi** olarak kalır; §2 ve §3 v0.2 adlarına çevrildi, kanıt türleri tek şemaya bağlandı.
- Şemanın beklediği ama burada henüz bulunmayan veriler §19'da listelenir.

## 0. Kapsam

**Dahil (IDT tarafı):**

| Sayfa / sekme | Giriş | Veri uçları |
|---|---|---|
| 3D Room | `web/idt.html` → `idt.ts` | `/api/state`, `/api/sites/{dc}/building`, `/api/sites/{dc}/devices/…/bmc`, `/api/integrations/fpga`, `/api/idt/locations`, `/api/idt/locations/{id}/state` |
| Job Placement - CPU/GPU/FPGA | `idt.html` sekme `select` → `deviceSelectTab.ts` | `/api/integrations/device-selection` |
| Sustainability | `idt.html` sekme `energy` → `renewablesTab.ts` | `/api/sites/{dc}/renewables` |
| Extended XGBoost scheduling | `web/cooling.html` | `/api/integrations/cooling-xgb` |
| AutoRouter | `web/router.html` | `/api/integrations/router-run` |
| Transformer | `web/transformer.html` | `/api/integrations/device-selection` |
| Run:ai | `web/runai.html` | `/api/integrations/gpu-share` |

**Dahil değil:** `console.html` ve oradaki her şey (diğer salonlar, CFD düzlemleri, hava akışı kesiti, LLM
asistanı, what-if panelleri, yöntem laboratuvarı, konsolun sürdürülebilirlik listesi), `energy.html` (IDT
menüsünden bağlı değil), yalnız Grafana'nın okuduğu `idt_*` serileri, Ontology and Architecture sekmesinin
kendisi. Alibaba ve Kalos veri setleri IDT sayfalarında kullanılmıyor.

**Site:** IDT'nin kendi odası tek bir sitedir: `idt-bitnet` ("Bitnet odası"). Ortak lokasyonları site seçiciden
açılır (§13).

---

## 1. Ontoloji nasıl kurulmalı — uyarılar

Önceki çalışmada belgeler, sayfalar ve yazılım bileşenleri alan kavramlarıyla aynı grafta düğüm olarak
gösterildi. Bir veri ontolojisi böyle kurulmaz. Doğru yapı:

1. **Sınıflar (classes):** alandaki şeyler. Örnek: `Site`, `Room`, `Rack`, `Device`, `CoolingUnit`, `BmcSensor`,
   `Job`, `Model`. Belge, sayfa, API ucu ya da yazılım modülü **sınıf değildir**.
2. **Nesne ilişkileri (object properties):** sınıflar arası bağlar. Örnek: `Rack locatedIn Room`,
   `Device mountedIn Rack`, `Job assignedTo Device`.
3. **Veri öznitelikleri (data properties):** her sınıfın değerleri; her birinin **veri tipi** ve **birimi**
   vardır. Örnek: `Device.powerWatts : float, W`.
4. **Örnekler (individuals):** gerçek kayıtlar. Örnek: `K1` bir `Rack`, `K4-U25` bir `Device`. Ontoloji şemadır;
   örnekler veriden gelir, ontolojiye tek tek yazılmaz (gösterim için birkaç tane yeterli).

**Bu belgedeki ek sütunlar ontolojide nasıl yer alır:**

| Bu belgedeki bilgi | Ontolojide yeri | Uyarı |
|---|---|---|
| Veri tipi, birim | Data property'nin `range`'i ve birim notu (QUDT birimleri önerilir) | Mutlaka yer almalı |
| Kanıt türü (ölçülen / modellenen / varsayım / referans / ortaktan canlı) | Değerin **köken (provenance)** bilgisi: her gözlem ya da değer için bir öznitelik (`evidenceKind`) ya da PROV-O (`prov:wasGeneratedBy`, `prov:wasDerivedFrom`) | Ayrı bir sınıf ağacı olarak değil, değerin niteliği olarak. Sınıf düğümü yapmayın |
| Nasıl üretildiği (formül) | `rdfs:comment` / tanım notu, ya da türetilmiş öznitelik için formül açıklaması | Formül ontolojide hesaplanmaz, yalnızca tanımlanır |
| Nereden geldiği (Prometheus metriği, NetBox alanı, config anahtarı) | **Eşleme (mapping) tablosu** — ontolojinin dışında, ayrı tutulur (şablon: şema taslağı §11) | Ontolojiye metrik adı ya da dosya yolu yazılmaz |
| Kaynak belge (D3.6 Tablo 17b, D3.4 Tablo 5 …) | Değerin kökeni: `prov:wasDerivedFrom` hedefi olarak belge kimliği | Belge alan sınıfı değildir; yalnızca köken hedefidir |
| Güncelleme sıklığı | Gözlem zaman damgası / ölçüm aralığı notu | İsteğe bağlı |
| Gösterildiği yer (sayfa, satır) | Hiçbiri | Ontolojiye girmez; yalnızca bu belgede izlenebilirlik için |

**Önerilen standart sözlükler** (sıfırdan uydurmak yerine hizalanmak için): W3C **SOSA/SSN** (sensör, gözlem,
gözlenen özellik), **QUDT** (birimler), **PROV-O** (köken), **Brick Schema** (bina, oda, ekipman, HVAC ve
elektrik noktaları), **ML-Schema** (model, algoritma, çalışma, değerlendirme ölçütü). Sınıfları bu sözlüklerin
karşılıklarına `subClassOf` / `equivalentClass` ile bağlamak, ontolojiye "uydurma" değil "standart" görünümü
verir.

**Telemetri nasıl modellenir:** Sürekli değişen değerler (güç, sıcaklık, akım) doğrudan cihazın sabit özniteliği
değil, **gözlemdir**: `Observation` (zaman damgası, değer, birim) → `observedProperty` (ör. `InletTemperature`)
→ `hasFeatureOfInterest` (ör. `Device K1-U01`). Sabit özellikler (model, çekirdek sayısı, U konumu) doğrudan data
property olur. Bu ayrımı yapmayan ontoloji bir zaman serisini tek bir sayı gibi gösterir.

v0.2'de her sürekli seri (ör. K1'in üst giriş sıcaklığı) ayrıca bir **zaman serisi noktası** (`TimeseriesPoint`) olarak
tanımlanır. Tek tek gözlemler bu noktaya bağlanır, serinin Prometheus'taki yeri eşleme tablosunda tutulur.

**Kanıt türleri (bu belge boyunca):**

Bu belgedeki Türkçe kodlar ve §15.2 ile §15.3'teki İngilizce kodlar v0.2'de **tek bir kavram şemasında** birleşti.
Son sütun, kodun o şemadaki karşılığıdır (`ontology/idt-vocab.ttl`). İngilizce kodların tam eşlemesi şema taslağı §3.1'dedir.

| Kod | Anlam | Birleşik şemadaki kavram |
|---|---|---|
| ölçülen | Gerçek bir ölçümden ya da kayıttan | `ev:Measured` (alt: MeasuredRun, MeasuredProfile, MeasuredStartup) |
| modellenen | Fizik modeli ya da kuralla hesaplanan | `ev:Modelled` (alt: Simulation, RtlSimulation, CppSimulation, SoftwareInTheLoop, PostRoute, PostRouteDriver, Prediction) |
| varsayım | Belgede yok; `config/assumptions.yaml` kaydında gerekçesiyle | `ev:Assumed` |
| referans | Yayımlanmış belge, makale, veri sayfası, resmî faktör | `ev:Reference` (alt: Literature, Datasheet, DocumentText) |
| envanter | Ne var, nerede (NetBox ya da yapılandırma) | `ev:Inventory` |
| ortak (canlı) | Ortak lokasyonunun gönderdiği değer | `ev:PartnerReported` |
| türetilmiş | Tarayıcıda ya da API'de başka değerlerden hesaplanan | `ev:Derived` |
| tasarım | SmartDC'nin kendi oda çizimi | `ev:Design` (alt: Configuration) |
| kontrol durumu | Denetim ya da yönetim kararıyla belirlenen durum (§8 `running`; §15.3 mantıksal olaylar) | `ev:ControlState` (alt: Logical) |
| ölçülmedi | Değer yok; alan boş bırakıldı (§15.3 `energyJ`, §15.4 `energyUj`) | `ev:NotMeasured` (gözlem üretilmez) |

Kullanım kuralları:
- **"köken" bir kanıt türü değildir.** Önceki sürümde bu değeri taşıyan alanlar (`inventorySource`, `source`,
  `hardwareSource`) düzeltildi.
- **Bileşik değer yazılmaz.** "envanter + varsayım" gibi değerler değer başına ayrıldı.

---

## 2. Sınıf ağacı (v0.2)

Ayrıntı, hizalama adayları ve dayanak bölümleri: şema taslağı §4 ve §16; OWL karşılığı `ontology/idt-ontology.ttl`.
Parantez içinde, önceki sürümdeki ad ya da bu belgedeki karşılığı.

```
Space
  Site                      (realizationKind: physical / simulated / hypothetical / partner)
    ReferenceFacility       (§11 referans tesis; hypothetical)
  Building, Room
  Aisle                     (§5.1 sıcak koridor; Room.containment buraya taşındı)
  WorkArea                  (Office)
Equipment
  Rack
  Device                    (rol DeviceType üzerinden SKOS kavramı; role göre alt sınıf yok)
    BladeEnclosure, Blade
    PsuRedundant            (türetilir: (PSU−1)·güç ≥ en yüksek güç)
  Component
    Cpu, Gpu, MemoryModule, Fan, PowerSupplyUnit, Drive, AcceleratorCard, NetworkInterface
    Processor               (ComputeTarget)
    Bmc
  PowerFeed, Pdu, Ups, UpsBattery, PowerPanel, Luminaire, FireSuppressionSystem
                            (ups, battery, power_panel, light, fire_suppression: BuildingElement'ten taşındı)
  CoolingUnit, Cdu
  DevelopmentEquipment → Notebook, FpgaBoard
  ComputePlatform           (Platform, ServerSpec, Notebook'un hesap yönü)
  EnergyMeter               (v0.2; 24 sa KPI sayaçları)
  EnergySystem → PvSystem, StorageBattery (Battery), GridConnection
EquipmentGroup → RackRow, PowerPath, RedundancyGroup, FailureDomain, ComputePool   (v0.2)
BuildingElement             (yalnız pasif öğeler; türü SKOS kavramı)
DeviceType, Manufacturer ⊑ Organization
Mounting, Placement, Cabling   (n-li ilişki ara sınıfları)
Observation → PerformanceMeasurement   (Metric, PsuReading, Kpi, RenewableSignal, Benchmark, EnergyReading, Run …)
ObservableProperty, TimeseriesPoint (v0.2), BmcSensor, ModellingProcedure
StateChangeEvent → BmcEvent, RouterEvent
AlertRule, Alert            (Anomaly)
EmissionFactor
Scenario → LoadScenario, OperatingStrategy (RenewableScenario S0–S3, Mode A–E, koşu türleri),
           ClimateScenario, SimulationAssumptionSet
ScenarioOutcome (Outcome, CoolingRun), CoolingSetting, ServerSetting, ModelYear
Study → CoolingStudy, GpuShareStudy, DeviceSelectionStudy, RenewableStudy
SimulationRun, RecordedRun → RouterRun
Algorithm, Task (Application), Model, ModelArtifact, HyperParameterSetting, Dataset, Feature, FeatureGroup (Token)
ModelEvaluation (QualityRow, TestResult, ModelMetrics, Validation), EvaluationMeasure, Software
CallScenario, ExecutionConfiguration (Target, Runtime, Worker), RoutingPolicy (RouterRule, Policy), PlacementRule
Workload → InferenceRequest (Request), BatchJob (Job)
WorkloadAllocation → GpuAssignment, RoutingCandidate (Candidate), ExecutionAttempt (Attempt), Account (v0.2)
Organization, SoftwareAgent, SourceDocument, PartnerConnection (PartnerLocation)

EvidenceKind ⊑ skos:Concept  (idtv:evidence şemasının kavramları; evidenceKind ilişkisinin hedefi)

Sınıf olmayanlar: diğer değer listeleri (SKOS kavram şemaları, owl/idt-vocab.ttl);
D3.6 tablo yapıları (RatioRow, DesignTable, IopsPoint, BatchFigures, SavingRow, SavingStep, Decision):
ölçümlerden türetilir, saklanmaz.
```

---

## 3. İlişkiler (v0.2)

Kardinalite ve nitelikler (geçişli, fonksiyonel, ters): şema taslağı §5 ve §16. Son sütun önceki sürümdeki adı
gösterir (aynıysa boş).

| İlişki | Alan → Hedef | Kaynak | Önceki ad |
|---|---|---|---|
| `hasBuilding` | Site → Building | `building` dosyası | |
| `hasRoom` | Site / Building → Room | `rooms[]`; NetBox Site → Location | |
| `hasAisle` | Room → Aisle | §5.1 sıcak koridor; `Room.containment` | — |
| `isPartOf` | BuildingElement → Building | `building.site` | `partOf` |
| `locatedIn` | Equipment → Space | `rack.room_id`; NetBox `rack.location` | |
| `hasPlacement` → `Placement` (x, y, z, yaw) | Rack / CoolingUnit / BuildingElement → Placement | `placement`; NetBox özel alanları | |
| `hasMounting` → `Mounting` (`inRack`, `uPosition`) | Device → Mounting → Rack | `u_position`; NetBox `device.position` | `mountedIn` |
| `mountedIn` (kısayol: `hasMounting ∘ inRack`) | Device → Rack | aynı | `mountedIn` |
| `inEnclosure` + `bay` | Mounting → BladeEnclosure | `blades[].bay` | `inBay` |
| `inRow` + `rowIndex` | Rack / CoolingUnit → RackRow | §6 sıra (K1, K2, soğutucu, K3, K4) | — |
| `hasType` | Equipment → DeviceType | `devices[].type`; NetBox `device_type.slug` | |
| `madeBy` | DeviceType → Manufacturer | NetBox `manufacturer` | |
| `hasRole` | DeviceType → rol kavramı | `role` | |
| `hasComponent` | Device → Component | `INTERIOR_PARTS`, accelerator | `contains` |
| `hasComponentType` | DeviceType → DeviceType | `cpuModel`, `gpuModel`, `accelerator`, `bladeModel` metinleri | — |
| `hasPowerFeed` | Rack → PowerFeed (A, B) | `power_feeds[]` | |
| `feeds` | PowerFeed → Pdu → PowerSupplyUnit | `pdu`; `state.py:400-404` (tek PSU → A, çift → B) | `feeds`, `connectsTo` |
| `installedIn` | Pdu → Rack | PDU adı (K1-PDU-A) | — |
| `onPath` | PowerFeed / Pdu / PowerSupplyUnit → PowerPath (A, B) | besleme tarafı (§6.3) | — (v0.2) |
| `hasMember` | EquipmentGroup → Equipment | sıra, güç yolu, yedeklilik grubu, havuz | — (v0.2) |
| `serves` | CoolingUnit → Room / Rack | `Room.cooling.units` | |
| `servesRack` | Cdu → Rack | ortak kabin `cdu` alanı | — |
| `hasBmc` | Device → Bmc | BMC paneli | |
| `sosa:hosts` | Bmc → BmcSensor | sensör listesi | `hasSensor` |
| `monitorsComponent` | BmcSensor → Component / Device | `serverInterior.ts` eşlemesi | `monitors` |
| `sosa:hasFeatureOfInterest` | Observation → Site / Room / Rack / Device / Component / CoolingUnit / Cdu / PowerFeed / ComputePool | metrikler | `observes` |
| `sosa:madeBySensor` / `sosa:usedProcedure` | Observation → BmcSensor / ModellingProcedure | BMC sensörleri; bu belgedeki formüller | — |
| `hasPoint` / `fromPoint` | Varlık → TimeseriesPoint ← Observation | Prometheus serileri | — (v0.2) |
| `onBmc`, `onSensor` | BmcEvent → Bmc / BmcSensor | olay günlüğü (§9.4) | — |
| `triggeredByRule`, `raisedFor`, `basedOnObservation` | Alert → AlertRule / Equipment / Observation | `anomalies[]`; §10 kural tablosu | `raisedFor` |
| `cabledTo` (+ `Cabling`) | Alveo sunucusu ↔ Notebook; Notebook ↔ FpgaBoard | `cable_route` öğeleri | zincir iki bağa bölündü |
| `hasEnergySystem`, `usesEmissionFactor` | Site → EnergySystem; GridConnection / ScenarioOutcome → EmissionFactor | §11 girdileri; §12.1 | — |
| `meters` | EnergyMeter → Site / Rack / PowerFeed / EnergySystem | 24 sa KPI sayaçları (§11) | — (v0.2) |
| `comparedAgainst` | Site → ReferenceFacility | `co2Savings24h` | — |
| `hasScenario`, `forScenario`, `baselineScenario` | Site → Scenario; ScenarioOutcome → Scenario | yenilenebilir motoru; çalışmalar | `hasScenario`, `belongsTo` |
| `connectsToSite` | PartnerConnection → Site | `/api/idt/locations` | `hasLocation` |
| `hasCdu` | Site → Cdu | MQTT `cdu/<n>` | |
| `hasPool` | Site → ComputePool | ortak havuzları (§13.3); GPU salonu (§15.5) | — (v0.2) |
| `hasAllocation` → `WorkloadAllocation` / `GpuAssignment` (`toGpu`, `fraction`) | Workload → Device / Gpu | yerleşim sonuçları | `assignedTo (+ GPU kesri)` |
| `assignedTo` | InferenceRequest → ExecutionConfiguration | AutoRouter | |
| PerformanceMeasurement (FOI = ExecutionConfiguration) + `forModel` | ölçüm → yapılandırma, model | D3.6 tabloları, ortak koşusu | `runsOn` / `measuredOn` |
| `usesModel` | InferenceRequest / Study → Model | — | `uses` |
| `trainedOn` | Model → Dataset | — | |
| `hasArtifact`, `deployedOn` | Model → ModelArtifact → FpgaBoard | Transformer sayfası; bitstream fraud112 | `deployedOn` |
| `hasCandidate`, `candidateConfiguration` | InferenceRequest → RoutingCandidate → ExecutionConfiguration | AutoRouter | `hasCandidate` |
| `hasAttempt`, `executedOn` | InferenceRequest → ExecutionAttempt → ExecutionConfiguration | AutoRouter | `executedOn` |
| `proposedBy` | CoolingSetting → Model (XGBoost) | soğutma çalışması | |
| `verifiedBy` | CoolingSetting → ModellingProcedure (fizik kontrolü) | soğutma çalışması | |
| `evaluatesModel`, `onDataset` | ModelEvaluation → Model / Dataset | model ölçütleri (§14, §15) | — |
| `prov:wasDerivedFrom` (+ `sourceLocator`) | değer → SourceDocument | her değer | `wasDerivedFrom` |

---

## 4. Site

| Öznitelik | Açıklama | Tip | Birim | Kaynak | Kanıt |
|---|---|---|---|---|---|
| `id` | Site anahtarı (`idt-bitnet`); NetBox site slug'ı | string | — | `inventory/idt_bitnet.py`, NetBox | envanter |
| `name` | Görünen ad ("Bitnet odası") | string | — | yapılandırma | envanter |
| `sourceKind` | simulated / replay / hybrid / partner (v0.2: `dataSourceMode`; gerçeklik türü ayrı alan: `realizationKind`) | enum | — | `api/state.py` | tasarım (yapılandırma) |
| `hasBuilding` | Bina geometrisi var mı | bool | — | türetilmiş | envanter |
| `inventorySource` | Envanter NetBox'tan mı yapılandırmadan mı (v0.2: PROV ile ajan olarak yazılır) | enum (netbox, config) | — | API | envanter |
| `timestamp` | Son güncelleme | float | s (unix) | API | — |
| `rackView` | Kabinler kutu olarak mı çizilir (yalnız ortak siteleri) | enum (box) | — | API | — |
| `deviceIntegration` | Cihaza ek rol (K2-U32 → ai-host) | map | — | yapılandırma | varsayım |

## 5. Bina ve oda

### 5.1 Building / BuildingElement (`config/sites/idt_bitnet_building.json`)

Çerçeve: metre; x doğu, y kuzey, z yukarı; başlangıç cam gözlem duvarı. Tümü SmartDC'nin kendi tasarımıdır.

| Öznitelik | Açıklama | Tip | Birim | Kanıt |
|---|---|---|---|---|
| `kind` | Öğe türü (bkz. §2 listesi: 6 lamba, 4 duvar, 4 döşeme karosu, 3 döşeme, 3 pencere, 2 koridor kapısı, 2 kablo yolu; birer kapı, koridor tavanı, kablo tavası, UPS, batarya, pano, yangın söndürme, pano ayağı, duvar panosu, masa, dizüstü, FPGA kartı) | enum | — | tasarım |
| `label` | Ad (ör. "UPS (20 kVA)") | string | — | tasarım |
| `min`, `max` | Kutunun köşeleri [x, y, z] | float[3] | m | tasarım |
| `info` | Bilgi kartı metni (UPS, batarya, pano, yangın söndürme, masa, dizüstü, KV260) | string | — | varsayım / referans |
| `tone` | Görünüm türü (cam, halı; kablo: server / board) | string | — | tasarım |
| `points` | Kablo güzergâhı | float[3][] | m | tasarım |
| `source` | Hep "design" (v0.2: alan kaldırıldı; değerlerin kanıt türü doğrudan "tasarım") | literal | — | tasarım |

Oda sabitleri: oda x −1,6…4,6 m, y 0…3,27 m; sıcak koridor 1,0 m ve kapalı; duvar 0,12 m kalınlık, 3,0 m
yükseklik; yükseltilmiş döşeme 0,40 m; kabin kutusu 0,6 × 1,07 × 2,0 m.

Pano bilgisindeki besleme kapasitesi: √3 × 400 V × 16 A × %80 ≈ 8,87 kW (varsayım).

### 5.2 Room ve RoomCooling

| Öznitelik | Açıklama | Tip | Birim | Kaynak | Kanıt |
|---|---|---|---|---|---|
| `id` | Oda anahtarı (`bitnet-room`); NetBox location slug'ı | string | — | yapılandırma / NetBox | envanter |
| `name` | "Küçük uç veri merkezi" | string | — | yapılandırma / NetBox | envanter |
| `containment` | Koridor kapatma (open / cold / hot); burada hot | enum | — | yapılandırma | varsayım |
| `supplySetpoint` | Besleme havası ayar noktası (21,0) | float | °C | yapılandırma | varsayım |

Oda gözlemleri (soğutucu panelinde):

| Öznitelik | Açıklama | Tip | Birim | Formül | Kanıt |
|---|---|---|---|---|---|
| `supplyRatio` | Besleme debisi / kabin talebi | float | oran | min(max(fazla besleme, min debi/talep), maks debi/talep) | modellenen |
| `rciHi`, `rciLo` | Rack Cooling Index (üst / alt) | float | % | 100(1 − Σ(T−27)⁺/(n·5)); 100(1 − Σ(18−T)⁺/(n·3)) | modellenen |
| `rti` | Return Temperature Index | float | % | 100·ΣQ / Q_besleme | modellenen |
| `shi` | Supply Heat Index | float | oran | oda ısıl modeli | modellenen |

## 6. Rack (kabin)

Dört kabin: K1–K4. Sıra: K1, K2, soğutucu, K3, K4 (gerçek odanın sırası); içerik demo yapılandırmasıdır.

### 6.1 Sabit öznitelikler

| Öznitelik | Açıklama | Tip | Birim | Kaynak | Kanıt |
|---|---|---|---|---|---|
| `id` | Kabin adı | string | — | yapılandırma / NetBox `name` | envanter |
| `roomId` | Bulunduğu oda | string | — | NetBox `location` | envanter |
| `rackType` | Kabin türü etiketi | string | — | yapılandırma | envanter |
| `capacityKw` | Kabin güç bütçesi (8,0) | float | kW | yapılandırma | varsayım |
| `uHeight` | Yükseklik (42) | int | U | NetBox `u_height` | envanter |
| `gpuEquipped` | GPU'lu cihaz var mı | bool | — | türetilmiş | türetilmiş |
| `placement.x/y/z`, `yawDeg` | Zemin konumu, taban yüksekliği, yön | float | m, ° | NetBox özel alanları `x_m`, `y_m`, `z_m`, `yaw_deg` | tasarım |
| `provenance` | Gerçek kabin mi, kopya mı; içerik açıklaması | string | — | NetBox özel alanı | envanter (kabinin varlığı) / varsayım (içerik) |
| `netboxUrl` | NetBox bağlantısı | url | — | NetBox | envanter |

### 6.2 Gözlemler (5 sn)

| Öznitelik | Açıklama | Tip | Birim | Formül / üretim | Kanıt |
|---|---|---|---|---|---|
| `activePowerKw` | Kabin aktif gücü | float | kW | görünür güç × güç faktörü (≈ Σ cihaz gücü) | modellenen |
| `powerCapacityUtilization` | Aktif güç / kapasite | float | oran | `activePowerKw / capacityKw` | modellenen |
| `inletTempTop/Middle/Bottom` | 1,75 / 1,0 / 0,3 m'de giriş havası | float | °C | oda ısıl modeli + gürültü | modellenen |
| `outletTemp` | Kabin çıkış havası | float | °C | Σ(CFM·egzoz) / ΣCFM | modellenen |
| `deltaT` | Çıkış − ortalama giriş | float | °C | — | modellenen |
| `relativeHumidity` | Giriş bağıl nemi | float | % | %42 taban + gürültü | varsayım |
| `dewPoint` | Çiğ noktası | float | °C | Magnus (ortalama giriş, bağıl nem) | modellenen |
| `airflowCfm` | Kabin hava debisi | float | CFM | Σ cihaz CFM | modellenen |
| `deltaPressure` | Plenum basınç farkı | float | Pa | 12 Pa taban + gürültü | varsayım |
| `recirculationRatio` | Geri dolaşım (kabin SHI) | float | oran | (T_giriş − T_besleme) / (T_çıkış − T_besleme) | modellenen |
| `apparentPowerKva` | Görünür güç | float | kVA | V · ort(I) · √3 / 1000 | modellenen |
| `powerFactor` | Güç faktörü | float | — | 0,96 taban + gürültü (0,85–1) | varsayım |
| `voltage` | PDU gerilimi | float | V | 400 sabit | varsayım |
| `phaseA/B/CCurrent` | Faz akımları | float | A | I_ort = (P/PF)/(√3·V), faz ağırlıklarıyla | modellenen |
| `phaseImbalance` | En büyük faz sapması | float | oran | max\|I_x − I_ort\| / I_ort | modellenen |
| `avgCpuLoad`, `avgGpuLoad` | Ortalama sunucu yükü | float | % | aktif cihazların ortalaması | modellenen |
| `loadConcentrationIndex` | CPU yükünün değişim katsayısı | float | — | std / ort | modellenen |
| `fanSpeedRpmAverage` | Kabin fan hızı | float | rpm | 5000 taban + gürültü | varsayım |
| `gpuThrottlingEventsTotal` | Toplam kısma olayı | int (sayaç) | adet | tick başına kısılan cihaz sayısı eklenir | modellenen |
| `severity` | Kabin uyarı düzeyi | enum (ok, warning, critical) | — | uyarılardan | türetilmiş |

### 6.3 PowerFeed / PDU (her kabinde A ve B)

| Öznitelik | Açıklama | Tip | Birim | Formül | Kanıt |
|---|---|---|---|---|---|
| `name` | Besleme adı (K1-A, K1-B) | string | — | — | modellenen |
| `pdu` | 0U PDU adı (K1-PDU-A) | string | — | — | envanter / varsayım |
| `capacityKw` | Besleme kapasitesi | float | kW | √3 × 400 V × 16 A × %80 ≈ 8,87 | varsayım |
| `psus` | Bu tarafa bağlı PSU sayısı | int | adet | tek PSU → A, çift → B | modellenen |
| `loadKw` | Beslemenin yükü | float | kW | Σ cihaz gücü / PSU sayısı, taraflara | türetilmiş |

**Güç yolları (v0.2):**
- A tarafı beslemeleri, PDU'ları ve bunlara bağlı PSU'lar A güç yolunu, B tarafındakiler B güç yolunu oluşturur
  (`PowerPath`).
- PSU'ları farklı yollarda olan cihaz, yol düzeyinde de yedeklidir (`RedundancyGroup`, N+1).
- İki yolun aynı UPS'ten beslenip beslenmediği verisi bu belgede yok (§19).

## 7. Device (cihaz)

94 cihaz (K1 20, K2 26, K3 26, K4 22). Ad biçimi `K<n>-U<nn>`.

### 7.1 Sabit öznitelikler (cihaz)

| Öznitelik | Açıklama | Tip | Birim | Kaynak | Kanıt |
|---|---|---|---|---|---|
| `name` | Cihaz adı (kabin içinde tekil) | string | — | NetBox `name` | envanter |
| `uPosition` | En alttaki U (alttan sayılır) | int | U | NetBox `position` | envanter (demo yerleşimi) |
| `status` | active / offline / planned | enum | — | NetBox `status` | envanter |
| `integration` | Ek rol: fpga / fpga-host / ai-host | enum | — | yapılandırma | varsayım |
| `blades[]` | Kasa içindeki bıçak sunucular (`name`, `bay`, `model`) — K2-U25 VRTX 4× M630, K3-U33 FX2s 4× FC630 | liste | — | türetilmiş | envanter / varsayım |
| `netboxUrl` | NetBox bağlantısı | url | — | NetBox | envanter |

### 7.2 DeviceType (model kartı; cihaza düzleştirilerek gelir)

30 tip + Alveo sunucu tipi. Donanım bilgileri demo yapılandırmasıdır (varsayım kaydında).

| Öznitelik | Açıklama | Tip | Birim | NetBox alanı | Kanıt |
|---|---|---|---|---|---|
| `manufacturer` | Üretici (Dell, HPE, Supermicro, Fujitsu …) | string | — | `manufacturer.name` | varsayım |
| `model` | Model adı | string | — | `model` | varsayım |
| `role` | gpu-server / compute-server / storage-server / network-switch / appliance | enum | — | (yapılandırmadan) | varsayım |
| `uHeight` | Yükseklik | int | U | `u_height` | varsayım |
| `idlePowerW` | Boşta güç | float | W | özel alan `idle_power_w` | modellenen (PSU kapasitesi × rol payı kuralı) |
| `maxPowerW` | En yüksek güç | float | W | güç portu `maximum_draw` | modellenen |
| `cpuModel` | Soket × CPU (çekirdek / soket) | string | — | özel alan | varsayım |
| `cpuCores` | Toplam çekirdek | int | çekirdek | özel alan | varsayım |
| `memoryGb` | Bellek | int | GB | özel alan | varsayım |
| `storage` | Disk açıklaması | string | — | özel alan | varsayım |
| `network` | Ağ arayüzleri | string | — | özel alan | varsayım |
| `gpuCount` | GPU sayısı | int | adet | özel alan | varsayım |
| `gpuModel` | GPU modeli | string | — | özel alan | varsayım |
| `accelerator` | GPU dışı hızlandırıcı (ör. "1× AMD Alveo U50, PCIe, 8 GB HBM2, en çok 75 W") | string | — | özel alan | varsayım (75 W veri sayfası: referans) |
| `psuCount` | PSU sayısı | int | adet | (yapılandırmadan) | varsayım |
| `psuRatingW` | PSU gücü | float | W | özel alan `psu_rating_w` | varsayım |
| `hardwareSource` | Donanım bilgisinin kökeni metni (v0.2: PROV ile yazılır) | string | — | özel alan | envanter |
| `bladeBays`, `bladeModel` | Kasa yuvası sayısı, bıçak modeli | int, string | — | — | varsayım |

### 7.3 Cihaz gözlemleri (5 sn)

| Öznitelik | Açıklama | Tip | Birim | Formül / üretim | Kanıt |
|---|---|---|---|---|---|
| `powerWatts` | Elektrik gücü | float | W | boşta + (en yüksek − boşta)·u; GPU sunucuda u = (GPU payı·GPU + (1−pay)·CPU)/100; anahtar / cihaz için u = 0,35; kabin toplamı yük senaryosuna ölçeklenir | modellenen |
| `cpuLoad` | CPU yükü | float | % | taban (%45) × günlük iş katsayısı × yükseklik eğilimi × yük ölçeği + gürültü | modellenen |
| `gpuLoad` | GPU yükü (GPU sunucuları) | float | % | taban (%55) × aynı katsayılar; kısılınca × 0,75 | modellenen |
| `inletTemp` | Giriş havası | float | °C | kabinin giriş profilinden, cihazın U yüksekliğinde + gürültü | modellenen |
| `exhaustTemp` | Egzoz havası | float | °C | giriş + 1,76 · P_W / CFM | modellenen |
| `gpuThrottled` | GPU kısıyor mu | 0/1 | — | giriş > 28 °C açılır, < 27 °C kapanır | modellenen |
| `operationalState` | 0 çalışıyor, 3 korumalı kapanma | int (kod) | — | giriş ≥ BMC giriş eşiği (42 °C) → 3 | modellenen |
| `gpuTempMax` | En sıcak GPU | float | °C | GPU sensörlerinin en büyüğü | modellenen |
| `gpu<i>Power`, `gpu<i>Utilization`, `gpu<i>Temp` | GPU başına güç, kullanım, sıcaklık (panel açıkken) | float | W, %, °C | güç × GPU payı / GPU sayısı; kullanım = GPU yükü; sıcaklık = GPU sensörü | modellenen |

Tarayıcıda türetilen cihaz değerleri:

| Öznitelik | Açıklama | Birim | Formül | Kanıt |
|---|---|---|---|---|
| `deltaT` | Egzoz − giriş | °C | — | türetilmiş |
| `utilization` | Güç / en yüksek güç | % | min(100, power/max·100) | türetilmiş |
| `humidity` | Cihaz girişinde bağıl nem | % | Magnus, kabin çiğ noktası + cihaz girişi | türetilmiş |
| `carbonRate` | Cihazın CO₂ payı | g/h | site CO₂ hızı × cihaz gücü / BT gücü | türetilmiş |

"Top emitters" listesi bu `carbonRate` değerine göre ilk 5 aktif cihazı gösterir.

**Renk modları** (görünüm, ontolojiye girmez; hangi özniteliği gösterdiği için): status (giriş sıcaklığı,
durum, kısma), power (W), utilization (%), temperature (giriş, ASHRAE A1 aralıkları), humidity (%), carbon (g/h).

## 8. CoolingUnit (in-row soğutucu)

Tek ünite: `IRC-R1`, K2 ile K3 arasında.

| Öznitelik | Açıklama | Tip | Birim | Kaynak | Kanıt |
|---|---|---|---|---|---|
| `name` | Ünite adı | string | — | yapılandırma | envanter |
| `model` | APC InRow RD ACRD100 (API'de var, sayfada gösterilmiyor) | string | — | yapılandırma | referans (2022 oda makalesi) |
| `capacityKw` | Soğutma kapasitesi (18) | float | kW | yapılandırma | varsayım |
| `maxAirflow` | En yüksek debi (0,811) | float | m³/s | yapılandırma | ölçülen (2022 kaydı) |
| `form` | in_row | enum | — | yapılandırma | varsayım |
| `placement` | Zemin konumu | (x, y, z) | m | yapılandırma | tasarım |

Gözlemler (5 sn):

| Öznitelik | Açıklama | Tip | Birim | Formül | Kanıt |
|---|---|---|---|---|---|
| `supplyTemp` | Besleme havası | float | °C | oda ısıl modeli (kapasite yeterken 21 °C'yi tutar) | modellenen |
| `returnTemp` | Dönüş havası | float | °C | besleme + ısı / (ρ·cₚ·debi) | modellenen |
| `airflow` | Besleme debisi | float | m³/s | oda beslemesinin ünite payı | modellenen |
| `loadKw` | Alınan ısı | float | kW | — | modellenen |
| `utilization` | Yük / kapasite | float | oran | `loadKw / capacityKw` | modellenen |
| `fanSpeed` | Fan hızı | float | % | — | modellenen |
| `running` | Çalışıyor mu | 0/1 | — | — | kontrol durumu |

Tek soğutma ünitesi olduğu için soğutmada yedek yoktur (v0.2: `RedundancyGroup`, düzen N).

## 9. BMC / IPMI

Değerler ipmi_exporter adlarıyla Prometheus'tan okunur.

### 9.1 Bmc (sunucu başına)

| Öznitelik | Açıklama | Tip | Birim | Kanıt |
|---|---|---|---|---|
| `available`, `reason` | BMC verisi var mı; yoksa neden (no_bmc, not_installed, no_data) | bool, enum | — | — |
| `chassisOn` | Kasa güç durumu | bool | — | modellenen |
| `manufacturer`, `firmwareRevision` | BMC bilgisi | string | — | varsayım |
| `power.current/min/max/avg` | DCMI güç istatistikleri (10 dk pencere) | float | W | modellenen |
| `psuRatingW`, `psuRedundant` | PSU gücü (750); yedeklilik: (PSU−1)·güç ≥ en yüksek güç | float, bool | W | varsayım / türetilmiş |
| `eventWindowMinutes` | Olay günlüğü penceresi (360) | int | dk | — |

### 9.2 BmcSensor

Ortak öznitelikler: `id`, `name`, `kind`, `unit`, `value`, `state` (0 nominal, 1 uyarı, 2 kritik), eşikler
`lcr`, `lnc`, `unc`, `ucr` (alt kritik, alt uyarı, üst uyarı, üst kritik). Eşikler varsayımdır.

| Sensör | Tür / birim | Değer nasıl üretilir | Eşik (UNC / UCR) |
|---|---|---|---|
| Inlet Temp | sıcaklık °C | = cihaz girişi | 38 / 42 (42 korumalı kapanmayı tetikler) |
| Exhaust Temp | sıcaklık °C | = cihaz egzozu | 70 / 75 |
| CPU1…n Temp | sıcaklık °C | giriş + artış_cpu · CPU yükü / fan_ölçeği^0,8 + gürültü | 90 / 100 |
| GPU1…n Temp | sıcaklık °C | giriş + artış_gpu · GPU yükü / fan_ölçeği^0,8; kısılınca ≥ UNC | 87 / 92 |
| DIMM A/B Temp | sıcaklık °C | artış_dimm × CPU yükü | 85 / 95 |
| Drive Bay n Temp | sıcaklık °C | artış_sürücü × CPU yükü (sensör varsa) | 60 / 70 |
| FAN1…n | fan rpm | nominal · fan_ölçeği · (±%3) + gürültü | LNC 0,4×, LCR 0,25× nominal |
| 12V, 5V, 3.3V | gerilim V | nominal (12 V × (1 − 0,005·CPU)) + gürültü | ±%5 / ±%10 |
| PSUn Status | durum | sabit 1 (takılı) | — |
| PSUn Power In | güç W | cihaz gücü / PSU sayısı | 0,9 / 1,0 × PSU gücü |
| PSUn Current In | akım A | P / ((V_hat/√3)·PF) | — |

### 9.3 PsuReading

| Öznitelik | Açıklama | Tip | Birim | Formül | Kanıt |
|---|---|---|---|---|---|
| `name` | PSU adı | string | — | — | — |
| `inputW` | Giriş gücü | float | W | sensörden | modellenen |
| `loadRatio` | Yük oranı | float | oran | giriş / PSU gücü | türetilmiş |
| `efficiency` | Verim | float | oran | 80 PLUS Platinum benzeri eğri | varsayım |
| `outputW` | Çıkış gücü | float | W | giriş × verim | türetilmiş |

### 9.4 BmcEvent

| Öznitelik | Açıklama | Tip | Birim |
|---|---|---|---|
| `timestamp` | Olay zamanı | float | s |
| `source` | sensor / chassis / runtime | enum | — |
| `name` | Sensör ya da durum adı | string | — |
| `previous`, `current` | Önceki / yeni durum | enum | — |
| `value` | Değişim anındaki değer | float | sensör birimi |

Olaylar Prometheus'taki durum geçmişinden yeniden kurulur (30 sn adım, en çok 50 olay) — türetilmiş.

### 9.5 Alveo sunucusu (K4-U25) iç parçaları

Parçalar: Alveo U50 kartı, CPU1, CPU2, DIMM A, DIMM B, 6 fan, 2 PSU (750 W), 8 sürücü. Sensör eşlemesi: CPU1/2 Temp,
DIMM A/B Temp, FAN1–6, PSU1/2 Power In. Alveo kartı ve sürücülerin sensörü yok. Sunucu: Dell PowerEdge R740 +
AMD Alveo U50, 2U, 198 / 595 W, 2× Intel Xeon Gold 6230 (40 çekirdek), 192 GB, 2× 960 GB SATA SSD, 2× 10 GbE
SFP+. Tümü varsayım; kartın 75 W üst sınırı veri sayfasından (referans).

## 10. Alert (uyarı)

| Öznitelik | Açıklama | Tip | Birim |
|---|---|---|---|
| `ruleName` | Kural adı | enum | — |
| `severity` | warning / critical | enum | — |
| `value` | Ölçülen değer | float | kurala göre |
| `threshold` | Eşik | float | kurala göre |
| `description` | Açıklama | string | — |

| Kural | Değer | Uyarı / kritik | Birim |
|---|---|---|---|
| `thermal_delta_t` | Son 1 dk'nın en küçük kabin ΔT'si | 15 / 18 | °C |
| `inlet_top_temperature` | Son 1 dk'nın en küçük üst giriş sıcaklığı | 27 / 30 | °C |
| `phase_imbalance` | Faz dengesizliği | 0,05 / 0,15 | oran |
| `gpu_throttling_detected` | Son 2 dk'daki kısma olayı | > 0 / — | adet |

Uyarılar kabin için, her 5 sn'de deterministik kurallarla üretilir (türetilmiş).

## 11. Site KPI'ları (üst çubuk)

| Öznitelik | Açıklama | Tip | Birim | Tanım | Zaman tabanı | Kanıt |
|---|---|---|---|---|---|---|
| `pue` | Anlık PUE | float | — | tesis gücü / BT gücü (tarayıcıda) | anlık | türetilmiş |
| `pue24h` | Enerji bazlı PUE | float | — | Δtesis enerjisi / ΔBT enerjisi | 24 sa | modellenen |
| `facilityPowerKw` | Tesis gücü | float | kW | BT + BT×dağıtım kaybı + soğutma + aydınlatma | anlık | modellenen |
| `itLoadKw` | BT yükü | float | kW | Σ kabin aktif gücü | anlık | modellenen |
| `coolingPowerKw` | Soğutma gücü | float | kW | hava ısısı / COP | anlık | modellenen |
| `carbonRate` | CO₂ hızı | float | kg/h | şebeke gücü × şebeke faktörü; şebeke = tesis − min(GES, tesis) | anlık | modellenen |
| `gridCarbonIntensity` | Şebeke emisyon faktörü (0,474) | float | kg CO₂/kWh | (1 − şebeke yenilenebilir payı) × fosil faktör | sabit | referans (ETKB 2022) |
| `ref24h` | Renewable Energy Factor (D3.2) | float | % | Δyenilenebilir enerji / Δtesis enerjisi | 24 sa | modellenen (GES varsayımından) |
| `co2Savings24h` | Eski referans tesise göre CO₂ azalması (D3.2) | float | % | (referans CO₂ − gerçek CO₂) / referans CO₂ | 24 sa | modellenen (varsayıma karşı) |
| `rackCount` | Kabin sayısı | int | adet | — | — | envanter |

**Sayaçlar (v0.2):** 24 sa değerleri (`pue24h`, `ref24h`, `co2Savings24h`) tesis, BT ve yenilenebilir enerji
sayaçlarının farkından hesaplanır. Bunlar simülatörün sanal sayaçlarıdır (`EnergyMeter`). Sayaçlar simülatör yeniden
başlayınca sıfırlanır (§17 madde 2); şema bu yüzden sıfırlanma zamanını (`counterResetTime`) ve gerçek pencereyi ister.

KPI girdileri (hepsi varsayım; çubukta sayı olarak gösterilmez):

| Girdi | Değer | Birim |
|---|---|---|
| Soğutma COP (hava) | 2,3 | — |
| Dağıtım kaybı oranı | 0,10 | — |
| Aydınlatma | 1,5 | kW |
| GES kurulu gücü | 20 | kWp |
| GES kapasite faktörü | 0,1541 (= 1350 / 8760) | — |
| Sertifikalı yenilenebilir payı | 0 | — |
| Şebeke yenilenebilir payı | 0 | — |
| Referans tesis: COP 2,2, kayıp 0,1, aydınlatma 2,0 kW, kazan verimi 0,9, doğalgaz 0,202 kg CO₂/kWh | — | — |

## 12. Sürdürülebilirlik — yenilenebilir enerji motoru (D3.4)

8760 saatlik model yılı; bütün değerler modellenen, temel yıllık.

### 12.1 RenewableEngineInput (hepsi varsayım, D3.4 §3 Tablo 3)

| Öznitelik | Değer | Birim | Açıklama |
|---|---|---|---|
| `pvPeakKw` | 20 | kWp | GES kurulu gücü |
| `pvSpecificYield` | 1350 | kWh/kWp·yıl | Yıllık özgül üretim |
| `latitude`, `longitude` | 41, 29 | ° | Güneş eğrisi ve güneş saati |
| `flexibleShare` | 0,08 | oran | Günlük enerjinin kaydırılabilir en büyük payı |
| `maxHourReduction` | 0,2 | oran | Bir saatin en çok azaltılabileceği pay |
| `batteryKwh` | 30 | kWh | Batarya kapasitesi |
| `batteryKw` | 10 | kW | Batarya güç sınırı |
| `batteryRoundTrip` | 0,9 | oran | Gidiş-dönüş verimi |
| `batterySocMin`, `batterySocMax` | 0,1, 0,9 | oran | Şarj durumu penceresi |
| `referenceAnnualMwh` | 57,23 | MWh/yıl | D3.4 referans havuzu enerjisi |
| `referenceMinKw`, `referenceMaxKw` | 4,93, 7,85 | kW | Referans yük aralığı |
| `referenceGridFactor` | 0,431 | kg CO₂/kWh | D3.4 şebeke faktörü |
| `loadMode` | d34 / site | enum | Yük: D3.4 referans havuzu ya da odanın son 1 sa ortalaması |

### 12.2 RenewableScenario (S0–S3)

S0 yalnız şebeke; S1 GES doğrudan; S2 S1 + iş kaydırma; S3 S2 + batarya.

| Öznitelik | Açıklama | Tip | Birim | Formül |
|---|---|---|---|---|
| `id`, `name` | Senaryo kimliği ve adı | string | — | — |
| `gridMwh` | Şebekeden alınan | float | MWh/yıl | Σ şebeke kW / 1000 |
| `renewableMwh` | Yükü karşılayan GES (doğrudan ya da bataryadan) | float | MWh/yıl | — |
| `refPercent` | Yenilenebilir enerji faktörü | float | % | 100 × Σ yenilenebilir / Σ yük |
| `surplusMwh` | Kullanılmayan GES (ihracat ya da kırpma) | float | MWh/yıl | — |
| `co2T` | Yıllık CO₂ | float | t | şebeke MWh × faktör |
| `co2SavingT` | S0'a göre kaçınılan CO₂ | float | t | S0 CO₂ − senaryo CO₂ |
| `shiftedMwh` | Kaydırılan iş enerjisi | float | MWh/yıl | Σ max(eski yük − planlı yük, 0) |
| `batteryMwh` | Yıllık batarya şarjı (API'de, gösterilmiyor) | float | MWh | — |

Ayrıca: `loadMwh`, `loadMinKw`, `loadMaxKw`, `meanLoadKw`, `pvMwh` (yıllık GES, ≈ 27 MWh), `gridKgPerKwh`.
D3.4 Tablo 5 yayımlanmış sonuçları (`refPercent`, `co2T`) karşılaştırma için referans olarak durur.

Aylık değerler: `loadMwh`, `pvMwh`, `S1RenewableMwh` vb. (MWh/ay). 48 saatlik pencere: `pvKw`, `loadKw`,
`scheduledKw`, `gridKw`, `socPercent`, `batteryChargeKw`, `batteryDischargeKw` (saatlik).

### 12.3 RenewableSignal ("şu an", model yılındaki saat)

| Öznitelik | Açıklama | Tip | Birim | Formül |
|---|---|---|---|---|
| `shiftRecommendation` | run_now / defer / no_shift | enum | — | GES > yük → run_now; gün içinde artık kalacaksa defer |
| `renewableAvailableKw` | Şu anki GES | float | kW | — |
| `loadKw` | Şu anki talep | float | kW | — |
| `residualGridKw` | Gereken şebeke gücü | float | kW | max(yük − GES, 0) |
| `renewableMatchRatio` | Talebin GES ile karşılanan payı | float | % | min(GES, yük) / yük |
| `batterySocPercent` | Batarya şarj durumu (S3) | float | % | — |
| `surplusAheadKwh` | Gün sonuna kadar GES fazlası | float | kWh | — |
| `carbonFactor` | Şebeke faktörü | float | kg/kWh | — |

## 13. Ortak lokasyonları (site seçiciden)

### 13.1 PartnerLocation

| Öznitelik | Açıklama | Tip | Birim |
|---|---|---|---|
| `id`, `name` | Lokasyon kimliği ve adı | string | — |
| `kind` | rest / mqtt | enum | — |
| `status` | disconnected / ok / error; `error` metni | enum, string | — |
| `sample` | Örnek veri mi | bool | — |
| `url`, `host`, `ip` | Uç adresi | string | — |
| `lastOk` | Son geçerli anlık görüntü | float | s (unix) |
| `racks`, `devices` | Kabin ve cihaz sayısı | int | adet |
| `cdu` | Gösterilen CDU | int | — |

### 13.2 REST ortak sitesi (iDT4GDC veri sözleşmesi v1; ortak canlı)

Site: `facilityPowerKw` (= facility.total_power_kw), `itLoadKw`, `coolingPowerKw`, `gridCarbonIntensity`
(gönderilmezse 0,474), `carbonRate` = max(toplam − yenilenebilir, 0) × faktör, `renewableShareNow` =
yenilenebilir / toplam. Kabin: `activePowerKw`, `inletTemp`, `outletTemp`, `humidity`. Cihaz: `name`, `role`,
`manufacturer`, `model`, `uPosition`, `uHeight`, `status`, `gpuCount`, `powerW`, `cpuUtil`, `gpuUtil`,
`inletTemp`, `outletTemp`. Kabin konumları ortakta yoksa bizim yerleşimimizdir (varsayım).

### 13.3 PartnerTwin (MQTT canlı ikiz)

| Öznitelik | Açıklama | Tip | Birim | Kaynak |
|---|---|---|---|---|
| `simId` | Simülasyon kimliği | string | — | her mesaj |
| `itPowerKw` | Salon BT gücü | float | kW | `power` |
| `maxReturnTemp`, `supplyTemp` | En sıcak CDU dönüşü, besleme | float | °C | `power` |
| `jobsRunning`, `jobsPending` | İş sayıları | int | adet | `system` |
| `cpuNodesRunning/Total`, `gpuNodesRunning/Total` | Havuz başına meşgul düğüm (v0.2: CPU ve GPU havuzları `ComputePool`; gözlemin konusu havuzdur) | int | adet | işlerden türetilmiş |
| `coolingPowerKw` | CDU pompa gücü toplamı | float | kW | `cdu/*` |
| `energyMwh` | Simülasyon başından beri BT enerjisi | float | MWh | `system` |
| `carbonT`, `carbonRate` | Toplam CO₂; hızı | float | t, kg/h | `system` (hız türetilmiş) |
| `demoJobs[]` | Son 8 iş (`jobId`, `state`, `nodeCount`) | liste | — | `jobs/<id>` |

Cdu: `cduNumber`, `powerKw`, `returnTemp` (°C), `flow` (L/dk; gpm × 3,785). Kabin (kutu görünümü):
`activePowerKw`, `cdu`, `nodesRunning`, `nodesTotal`.

## 14. FPGA geliştirme istasyonu ve kayıtlı sonuçlar

Kaynak: FPGA ekibinin kayıtlı paketi (`config/integrations/fpga_results.json`) — ölçülen (kayıt).

| Sınıf | Öznitelik | Açıklama | Tip | Birim |
|---|---|---|---|---|
| Notebook | `cpu`, `gpu`, `ram` | Intel Core 7 240H; RTX 5060 Laptop (8 GB); 32 GB | string | — |
| FpgaBoard | `name`, `detail` | AMD Kria KV260; Zynq UltraScale+ K26, bitstream fraud112 | string | — |
| Application | `application` | Banka işlemlerinde dolandırıcılık tespiti | string | — |
| Model | `name`, `trees`, `maxDepth`, `features`, `testSamples`, `accuracy`, `f1` (+ `precision`, `recall`) | XGBoost: 150 ağaç, derinlik 4, 112 öznitelik, 6141 örnek, doğruluk 0,9308, F1 0,8681 | string / int / float | — |
| Benchmark | `target` (cpu/gpu/fpga), `batch`, `medianMs`, `p95Ms`, `throughputPerS` | Toplu iş boyutuna göre gecikme ve verim (5 boyut) | int / float | ms, işlem/s |
| BenchmarkRun | `warmup`, `measured` | Isınma ve ölçüm çağrısı sayısı (20 / 200) | int | adet |
| EnergyReading | `target`, `batch`, `idleW`, `activeW`, `incrementalMjPerTx`, `scope` | GPU 7,06 / 20,644 W (NVML); FPGA 3,116 / 3,359 W (INA260, K26 modülü); CPU yok | float | W, mJ/işlem |
| Validation | `samples`, `disagreements`, `flagged`, `flaggedFraud`, `fraud` | FPGA ile referansın uyumu (6141'de 0 uyuşmazlık) | int | adet |

İlişkiler: Notebook `cabledTo` FpgaBoard; Alveo sunucusu `cabledTo` Notebook; Benchmark `measuredOn` hedef;
Model `deployedOn` FpgaBoard.

## 15. AI çalışmaları

### 15.1 Extended XGBoost scheduling (soğutma) — `cooling.html`

Çevrimdışı çalışma (`optimization/cooling_xgb.py`); sentetik eğitim verisi; XGBoost önerir, fizik doğrular.
Sayfanın tamamı simülasyondur.

**Method (çalışma ayarları, varsayım):**

| Öznitelik | Değer | Birim |
|---|---|---|
| `limitC` | 70 (CPU sıcaklık sınırı) | °C |
| `marginC` | 3 | °C |
| `targetC` | 67 (sınır − pay) | °C |
| `supplyGrid` | 18 … 28,5, 0,5 adım | °C |
| `dutyGrid` | 0,2 … 1,0, 0,05 adım | oran |
| `baselineSupplyC`, `baselineCpuTargetC` | 18; 50 (eski ayar) | °C |
| `cop` eğrisi | 18 °C'de COP, eğim, serbest soğutma COP'u, yaklaşma | —, 1/K, —, K |
| `samples`, `trainShare` | 18 300; 0,8 | satır, oran |
| XGBoost | 300 ağaç, derinlik 5, öğrenme hızı 0,08 | — |

**Model (XGBoost, iki adet):** güç modeli ve CPU sıcaklık modeli. Öznitelikler (`features_ext`): `u` (CPU
kullanımı, 0–1), `idle` (W), `pmax` (W), `cores`, `fanW` (W), `tin` (giriş, °C), `duty` (fan oranı). Temel model
`tin` ve `duty`'yi görmez. Hedefler: `p` (sunucu gücü, W), `t` (CPU sıcaklığı, °C).

**ModelMetrics:** `powerRmseExt` 3,87 W; `tempRmseExt` 0,761 °C; `powerRmseBasic` 18,94 W (gösterilmiyor).

**Climate:** `id` (mech, econ_cold, econ_mild), `label`, `outdoorMean`, `outdoorSd` (°C).

**Study geometrisi:** kabinler (`id`, `x`, `y`, `uHeight`), sunucular (`name`, `model`, `rack`, `uPosition`,
`uHeight`, `cores`, `idleW`, `maxW`, `fanW`, `th` ısıl direnç K/W), sabit cihazlar (`name`, `model`, `role`,
`powerW`), soğutucu (`name`, `model`, `airflow`, `capacityKw`, `x`, `y`), `powerScale` (`scenario` ws1,
`scenarioW` 14 850 W, `factor` 0,3973), `totalCores`.

**Test (iş yükü):** `shareCores` (D4.5 Tablo 5 yükü, 1344 referans çekirdekten: 20, 56, 100, 200, 504, 680),
`cores` (odaya ölçeklenmiş), `eawaCores[]` (ECO-EAWA yerleşimiyle sunucu başına çekirdek), `jointCores[]`.

**CoolingRun** (dört koşu: baseline eski ayar, xgboost aynı yerleşim + XGBoost soğutma, joint XGBoost yerleşim
+ soğutma, optimum fizik araması üst sınır):

| Öznitelik | Açıklama | Tip | Birim |
|---|---|---|---|
| `tSup` | Besleme havası ayarı | float | °C |
| `cop` | Soğutucu COP'u | float | — |
| `freeFraction` | Yılın serbest soğutma payı | float | oran |
| `serverW`, `cpuW`, `fanW`, `leakW`, `fixedW`, `plantW`, `totalW` | Güç bileşenleri | float | W |
| `maxCpuC` | En sıcak CPU | float | °C |
| `supplyRatio` | Besleme / talep debisi | float | oran |
| `racks[]` | `id`, `heatW`, `flow` (m³/s), `inletC[3]` (°C) | — | — |
| `servers.duty[]`, `tin[]`, `tCpu[]`, `pW[]`, `fanW[]`, `leakW[]` | Sunucu başına ayar ve sonuçlar | float[] | oran, °C, W |
| `predicted.tCpu[]`, `maxCpuC`, `totalW`, `serverW` | XGBoost tahmini | float | °C, W |
| `verified` | Fizik kontrolü sınırı aşmadı mı | bool | — |

**SavingStep (şelale):** `id` (baseline, plant, fan, leak, cpu, fixed, placement, xgboost), `w` (W).

**Kaynak tablolar (referans):** ECO-Qube D4.4 Tablo 2 (fan oranı, sunucu gücü, CPU sıcaklığı; ölçülen), D4.4
Tablo 14–29 ve D4.5 Tablo 5 (yerleşim testleri: rastgele, ECO-EAWA ölçülen; XGBoost tahmin), XGBoost
simülasyon paketi sonuçları (iklim başına değişim aralığı %, yerleşim katkısı %, model RMSE'leri).

### 15.2 Job Placement - CPU/GPU/FPGA (`idt.html` sekmesi)

Bütün değerler iDT4GDC D3.6 V1.8 tablolarından ya da RD-FAXID makalesinden (referans); her değerin kanıt sınıfı
belgededir.

**EvidenceClass (değer listesi):** measured, post_route, post_route_driver, literature, sil, rtl_sim, cpp_sim,
text, derived, datasheet.

| Sınıf | Öznitelikler | Birim | Kaynak |
|---|---|---|---|
| ComputeTarget (Device) | `key` (cpu, gpu, kv260), `name` (AMD Ryzen 9 7940HS, NVIDIA RTX 4070 Laptop, AMD Kria KV260), `kind` (cpu, gpu, fpga), `priceUsd` (gösterilmiyor) | USD | D3.6 |
| CallScenario | `id` (c, pynq, pynq_dma), `addedMs` (0,012 / 0,40 / 0,80), `label`, `evidence`, `note` | ms | D3.6 Tablo 17a |
| Target | `id` (cpu, gpu, kv260-c, kv260-pynq, kv260-pynq_dma), `device`, `scenario`, `evidence` | — | API |
| Run | `n` (1, 100, 10 000 örnek/çağrı), `latencyMs`, `energyUj` (tahmin başına), `iops` (= n / gecikme) | ms, µJ, tahmin/s | D3.6 Tablo 17b |
| RouterRule | `deadlineMs` (4), `objective` (süreyi tutturanlar içinde en az enerji) | ms | D3.6 §7 |
| Decision (türetilmiş) | `chosen`, `meetsDeadline`, `deadlineMissed` | — | tarayıcı |
| SilStudy | `ratePerS` (700), `limitMs` (4); satırlar: `scenario`, `p99Ms`, `overLimitPercent`, `energyNj`, `split{fpga, cpu}` | istek/s, ms, %, nJ | D3.6 Tablo 17c |
| EngineResult | `id`, `kind`, `name`, `singleUs`, `throughputM`, `powerW`, `energyNj`, `evidence` | µs, M/s, W, nJ | D3.6 Tablo 16 |
| RatioRow | `comparison`, `latency`, `throughput`, `reading` | × | D3.6 Tablo 17 |
| IopsPoint | `n`, `device`, `iopsM` | M IOPS | D3.6 Tablo 17b, §6.3 |
| BatchFigures | `iopsPerWattK{batch}{device}`, `callEnergy1000{device}` | Kio/s/W, mJ | D3.6 §6.3 |
| SavingRow | `id`, `kind`, `name`, `energyNj`, `saving`, `perJouleM`, `ppwGain`, `evidence` | nJ, %, M/J, × | D3.6 Tablo 18 |
| DesignTable | `id` (t11, t13, t14, t15), `title`, `head`, `rows`, `evidence` | karışık | D3.6 Tablo 11, 13–15 |
| PlacementRule | `workload`, `eligible`, `target`, `kind`, `why`, `evidence` | — | D3.6 Tablo 28 |
| Dataset (RD-FAXID) | `rows` 20 468, `features` 112, `legit` 15 030, `fraud` 5 438, `trees` 200, `paperTestRows` 4914 | adet | D3.6 / makale |
| QualityRow | `side` (d36, paper), `device`, değerler (doğruluk, kesinlik, duyarlılık, F1, Cohen kappa), `evidence`, `source` | %, — | D3.6 Tablo 17d–e; makale Tablo 2, 4 |
| RdfaxidRun | `n` (1, 100, 1000, 10 000), `latencyMs`, `energyUj`, `iopsM` | ms, µJ, M/s | D3.6 Tablo 17e |

D3.6 Tablo 11'deki model verisi: ULB/MLG kredi kartı işlemleri, 284 807 satır, 492 dolandırıcılık, 30 öznitelik,
zaman sıralı %70/%30; XGBoost 100 ağaç, derinlik 5, öğrenme hızı 0,1; kayan nokta AP 0,6642; FPGA biçimi 16/6
sabit nokta; post-route: LUT, FF, BRAM, DSP, başlatma aralığı, 0,52 µs gecikme, 2,76 W.

### 15.3 AutoRouter — `router.html`

Ortağın tek bir kayıtlı fiziksel koşusu (11 istek; Intel Core 7 240H, RTX 5060 Laptop, KV260). Enerji
ölçülmemiştir.

**EvidenceClass (bu sayfa):** measured_run, measured_profile, prediction, logical, measured_startup, parity,
config, not_measured.

| Sınıf | Öznitelikler | Tip / birim |
|---|---|---|
| RouterRun | `source`, `kind` (recorded), `utcStart`, `utcEnd`, `sourceSha256{dosya}` | string, UTC |
| Platform | `cpu/gpu/fpga.name`, `detail`, `powerCondition`, `timingBoundary` | string |
| Model | `key` (transformer_five_token, xgboost112), `label`, `threshold` (0,93 / 0,5), `sha256` | string, float |
| Policy | `weights.latency` 0,8, `weights.queue` 0,2, `weights.energy` 0, `revision`, `ranking`, `deadlineQuantile`, `energyUsed`, `energyReason` | float, string, bool |
| Validation | `status`, `allDeadlinesGuaranteed`, `energyOptimization`, `fpgaInputMode`, `completedDeadlineMisses` … (gösterilmiyor) | string, bool, int |
| Worker | `target`, `initializationMs`, `excludedFromRequestLatency`, `warmup[]{model, batch, calls, quality}` | ms |
| Profile | `model`, `target`, `runtime` (ör. "ONNX Runtime 1.30.0 CUDA EP"), `batch` (1, 125, 1500), `runs`, `warmup`, `medianMs`, `p99Ms`, `qualityAfter.decisionMismatches`, `energyJ` (hep boş) | int, ms, J |
| Request | `order`, `id`, `model`, `batch`, `deadlineMs` (4 / 8), `status` (completed / rejected), `target`, `reason`, `arrivalMs`, `decisionMs`, `enqueuedMs`, `predictedFinishMs`, `observedRequestMs`, `observedDeadlineMissed`, `quality.maxProbabilityDifference`, `quality.decisionMismatches`, `energyJ` (hep boş) | ms, bool |
| Candidate | `target`, `excludedReason` (disabled, no_exact_batch_profile), `waitMs`, `medianMs`, `p99Ms`, `predictedFinishMs`, `feasible`, `score`, `queueUtilisation` | ms, bool |
| Attempt | `target`, `startedMs`, `finishedMs`, `executionMs`, `status` | ms |
| Event | `event` (worker_ready, request_received, decision, enqueued, execution_started, request_completed, request_rejected, administrative_disable, administrative_enable), `tMs`, `requestId`, `target`, `evidence`, `status`, `queueDepth` | ms |

İlişkiler: Request `uses` Model, `hasCandidate` (her hedef), `assignedTo` hedef; Attempt `executedOn` hedef;
Profile (Model × hedef × batch) Candidate tahminini besler; Event `refersTo` Request ve hedef. CPU / GPU
devre dışı bırakma olayları mantıksaldır, donanım arızası değildir.

### 15.4 Transformer — `transformer.html`

İki ayrı D3.6 deneyi; ortak eksen yok.

**(a) KV260: INT8 Transformer ve XGBoost-200 (D3.6 Tablo 17f, Şekil 14g–i):**

| Öznitelik | Transformer | XGBoost-200 | Birim | Kanıt |
|---|---|---|---|---|
| Model yapısı | 112 öznitelik = 16 token × 7, gömme 32, 1 kodlayıcı katman, 4 kafa, FF 128, INT8 | 200 ağaç | — | text |
| Doğruluk | 93,11 | 93,44 | % | cpp_sim |
| Gecikme (bir çağrı) | 39,2 | 1,24 | µs | rtl_sim |
| Verim (boru hattı) | 98 000 | 810 000 | /s | rtl_sim |
| Güç (bütün çip) | 3,64 | 2,81 | W | post_route |
| Enerji / tahmin | 37 | 3,5 | µJ | post_route |
| Tek işlem enerjisi (C sürücüsüyle) | 186 | 38 | µJ | post_route_driver |
| LUT / DSP / BRAM | 77 370 (%66) / 174 / 44 | 40 741 (%35) / 0 / 2 | adet | post_route |

DeviceCapacity (K26 SOM, AMD DS987 veri sayfası): LUT 117 120, DSP 1248, BRAM 144. Oranlar: Transformer ≈30×
yavaş, ≈10× daha çok enerji. Alveo U50 için Transformer sonucu yok.

**(b) Beş tokenlı ONNX Transformer, CPU / GPU (D3.6 Tablo 23–27):**

| Sınıf | Öznitelikler | Birim |
|---|---|---|
| Model | 5 token, boyut 32, 4 kafa, 2 katman, FF 64, dropout 0,1, eşik 0,93 | — |
| Token | işyeri kategorisi, yurt dışı işlem, konum uyuşmazlığı, cihaz güven puanı, son 24 sa hızı | — |
| Platform (Tablo 26) | işletim sistemi, WSL2 Ubuntu 22.04, Intel Core 7 240H, 32 GB, RTX 5060 Laptop, PyTorch 2.14.0+cu130, ONNX 1.22.0, ORT 1.30.0, test boyutu 1500 | — |
| TestResult (Tablo 24) | `accuracy` 0,9760, `precision` 0,3158, `recall` 0,5455, `f1` 0,4000, `rocAuc` 0,9783, `averagePrecision` 0,4125 | — |
| Runtime (Tablo 27) | `id` (pt_cpu, onnx_cpu, pt_gpu, onnx_gpu), `kind`, `name`, `singleUs`, `p99Us`, `batchMs` (1500'lük), `throughput`, `fileKb`, `energyUj` (ölçülmedi) | µs, ms, /s, KB |

### 15.5 Run:ai GPU paylaşımı — `runai.html`

Çevrimdışı simülasyon (`optimization/gpu_share.py`); sentetik veri; ölçüm yok. GPU salonu: 32 sunucu, 4 kabin
(G1–G4), sunucu başına 4 GPU.

| Sınıf | Öznitelikler | Birim | Kanıt |
|---|---|---|---|
| Node | `name` (G1-U01 …), `rack`, `u` | U | envanter |
| ServerSpec | `model` (SYS-740GP-TNRT, 4× A100), `gpu` (NVIDIA A100 80GB PCIe), `hostW` 150, `gpuIdleW` 50, `gpuMaxW` 300, `idleW` 350, `standbyW` 21 | W | envanter (model ve GPU) / varsayım (güç değerleri) |
| Mode | `key` A–E, `label` (Exclusive spread, Exclusive packed, Shared first fit, Shared XGBoost, Shared spread), `shared` | — | — |
| PowerCurveRun | `key` (concave, linear), `gamma` (0,7 / 1,0), `nodeModelRmseW` (9,0 / 7,46) | —, W | varsayım / sentetik |
| DemandTest | `demandGpu` (8, 16, 32, 48, 64 / 128), `ref` (kural A, eski soğutma 18 °C, park yok), `modes{A–E}{nopark, park}` | GPU | varsayım |
| Job | `fraction` (0,25 / 0,5 / 1,0; olasılık 0,4 / 0,3 / 0,3) | GPU | sentetik |
| Outcome | `placement[[iş, sunucu, GPU]]`, `util[sunucu][GPU]`, `off[]`, `nodeW[]`, `serverW`, `fixedW` (kabin başına 250 W anahtar), `plantW`, `totalW`, `tSup`, `maxGpuC`, `nodesOn`, `gpusBusy`, `vsRefPct` | W, °C, adet, % | simülasyon |
| Study varsayımları | GPU sınırı 85 °C, pay 3 °C, besleme aralığı, eski ayar (18 °C, GPU 65 °C) | °C | varsayım |

XGBoost düğüm güç modeli (yalnız kural D): öznitelikler — sunucunun toplam GPU kullanımı (0–4), aktif GPU sayısı,
giriş sıcaklığı (18–36 °C); hedef — sunucu gücü (W). 4000 örnek, %80/%20, derinlik 4, eta 0,1, 200 tur.

İlişkiler: Job `assignedTo` (Node, GPU) bir kesirle; Node `inRack` G1–G4; Outcome `belongsTo` DemandTest × Mode
× park × güç eğrisi; kural D `uses` XGBoost modeli.

v0.2 karşılıkları:
- Job → `BatchJob` + `GpuAssignment` (kesir).
- Node → simüle `Device` + `Mounting`.
- 32 sunucu bir GPU `ComputePool`'udur.
- İş başına enerji ve karbon, sunucu başına güç (`nodeW`) ve tahsis kesrinden türetilebilir.

### 15.6 AI tarafında ortak kavramlar

- **Model türleri:** XGBoost (soğutma güç / sıcaklık modelleri; 30 öznitelikli ULB modeli; 112 öznitelikli
  XGBoost-200 ve 150 ağaçlı XGBoost-112; GPU düğüm güç modeli), INT8 Transformer (KV260), beş tokenlı ONNX /
  PyTorch Transformer.
- **Hesap hedefleri:** Ryzen 9 7940HS, RTX 4070 Laptop, KV260 (D3.6); Intel Core 7 240H, RTX 5060 Laptop, KV260
  (istasyon, AutoRouter, Transformer b); Alveo U50 / U200 / U250 / U280 (yalnız makale); A100 80GB (simülasyon);
  odanın CPU sunucuları (simülasyon).
- **Veri setleri:** ULB/MLG kredi kartı (D3.6 Tablo 11), banka dolandırıcılık veri seti 112 öznitelik (RD-FAXID,
  D3.6 Tablo 17d–e; Transformer (a) ve istasyon modelinin aynı veri olduğu sayfa metninde yazıyor, belgede
  doğrulanmadı), 1500 işlemlik test seti (Transformer b; adı belgede yok), sentetik eğitim verileri (soğutma,
  GPU paylaşımı).

---

## 16. Üretilen ama IDT'de gösterilmeyen değerler

Ontolojiye eklenmeleri gerekmez; yalnızca bilinsin diye:

- Oda: `rhi`, `heatKw`, `coolingCapacityKw`, `coolingRemovedKw`, `supplyTemp`.
- Soğutucu: canlı `capacityKw`, `setpointCelsius`, `minAirflow`.
- Kabin: arka hava sıcaklığı (U başına).
- Site: CUE, anlık GES gücü, D3.2'nin diğer oranları (ERF, IRF, HUE, SHE, PES, CEF, PPW, APCren). Isı geri kazanımı
  bu sitede yok.
- Ortak ikizi: `cost`, `pFlops`, `jobsCompleted`, `cduLossKw`, `cduSupplyTemp`, `cduPumpKw`.
- Soğutma çalışması: `cop`, `freeFraction`, `supplyRatio`, sunucu başına güç bileşenleri, temel modelin RMSE'si.
- Job Placement: `priceUsd`. AutoRouter: `validation`, `worker`, `score`, `queueUtilisation`.

## 17. Açık noktalar

Durum v0.2'ye göre güncellendi. "Çözüldü" ibaresi şema tarafının çözüldüğünü gösterir; veri tarafında iş
kalıyorsa ayrıca yazılmıştır.

1. **İki PUE tanımı:** çubuktaki anlık PUE tarayıcıda Σ kabin gücüne bölünerek hesaplanır; kayıt kuralı
   `dc:pue:ratio` ise BT gücü serisine böler. Modelde ikisi aynı kaynaktan gelir; ontolojide tek bir `pue`
   tanımı ve "anlık / 24 sa" zaman tabanı yeterlidir.
   — **Çözüldü:** Tek `PowerUsageEffectiveness` özelliği ve zaman penceresi kullanılıyor (şema taslağı §6.7).
2. **24 sa KPI'lar** simülatör yeniden başladıktan sonra 24 saatten kısa pencereyi kapsar (sayaçlar sıfırlanır).
   — **Şemada çözüldü:** Gerçek pencere gözlemin zaman aralığında, sayacın sıfırlanma zamanı ise
   `counterResetTime` alanında tutuluyor (şema taslağı §16.2).
   — **Veri tarafında kalan iş:** Simülatörün sıfırlanma zamanını kaydetmesi gerekiyor (§19).
3. **Yıllık CO₂ birimi:** kod MWh × kg/kWh hesaplar; sayısal olarak tona eşittir.
   — **Çözüldü:** Birim ton (unit:TONNE).
4. **Kaynak tablo atfı:** soğutma sayfasının metni kaçak akım katsayısı için "D4.4 Tablo 5" der, kaynak dosyası ise
   fan deneyini "Tablo 2" olarak tanımlar. Hangisi olduğu belgeden doğrulanmalı.
   — **Açık.** Değerin `sourceLocator` alanı buna bağlı.
5. **Belgelerin repoda olmayışı:** ETKB 0,474 faktörü, D3.4 Tablo 3 / 5 ve D3.6 tabloları kodda adıyla anılır;
   belgelerin kendisi repoda değil, ekip üyesinin yerel klasöründedir.
   — **Kısmen çözüldü:** Belgeler artık §18'deki kimliklerle (`doc:d34`, `doc:d36` …) anılıyor; ontolojiye dosya yolu
   yazılmıyor. D3.4 ve D3.6 (V1.8) proje klasöründe (IDT4GDC) bulunuyor. Diğer belgelerin paylaşılan konumu
   belirlenmeli.
6. **Envanter kaynağı çalışma anında belirlenir:** NetBox erişilebilirse NetBox, değilse yapılandırma dosyası.
   Değerler aynıdır; `inventorySource` hangisi olduğunu söyler.
   — **Çözüldü:** v0.2'de bu bilgi PROV ile değerin hangi yazılım ajanından (NetBox ya da yapılandırma) geldiği olarak
   yazılıyor.

## 18. Köken (provenance) hedefleri — belgeler

Belgeler ontolojide sınıf değildir; değerlerin `wasDerivedFrom` hedefidir.

| Kimlik | Belge | Hangi değerler |
|---|---|---|
| `d32` | iDT4GDC D3.2 | REF, CO₂ azalması tanımları |
| `d34` | iDT4GDC D3.4 §3 Tablo 3, Tablo 5 | Yenilenebilir motoru girdileri ve referans sonuçları |
| `d36` | iDT4GDC D3.6 V1.8 (Tablo 11, 13–18, 17a–f, 23–28; §6.3, §7, §10) | Job Placement ve Transformer sayfaları |
| `rdfaxid` | RD-FAXID makalesi, ACM TRETS 17(4), 2024 | Kalite ve gecikme karşılaştırması, U50 değerleri |
| `ds987` | AMD Kria K26 SOM veri sayfası (DS987) | KV260 kaynak kapasitesi |
| `alveo-u50-ds` | AMD Alveo U50 veri sayfası | Kartın en çok 75 W gücü |
| `ecoqube-d44`, `ecoqube-d45` | ECO-Qube D4.4 (Tablo 2, 14–29), D4.5 (Tablo 5) | Soğutma çalışmasının kaynak tabloları |
| `xgb-package` | XGBoost simülasyon paketi README §6.1 | Paket sonuçları |
| `room-2022` | Bitnet odası makalesi (2022) | Soğutucu modeli ve debisi, WS1 / WS2 yük senaryoları |
| `etkb-2022` | ETKB 2022 elektrik tüketimi emisyon faktörü | 0,474 kg CO₂/kWh |
| `fpga-package` | FPGA ekibinin kayıtlı paketi | İstasyon sonuçları |
| `router-run` | iDT4GDC otomatik yönlendirici v1, doğrulanmış koşu | AutoRouter verileri |
| `assumptions` | `config/assumptions.yaml` / `docs/varsayimlar.md` | Bütün "varsayım" değerleri |

v0.2 notları:
- Her belge için sürüm, yayım tarihi ve yayımlayan kuruluş alanları var. Şu an yalnız `d36` için sürüm biliniyor
  (V1.8); diğerleri tamamlanmalı (§19).
- Değerin belgedeki yeri ("Tablo 17b", "§6.3") `sourceLocator` alanıyla, değer başına yazılır.
- Bu kimlikler `ontology/idt-vocab.ttl` içinde `doc:` önekiyle tanımlıdır.

---

## 19. v0.2 şemasının beklediği ama envanterde bulunmayan veriler

Bu veriler için şema taslağı v0.2'de yer ayrıldı. Ancak envanterin kuralı gereği (burada olmayan veri ontolojiye
örnek olarak girmez) toplanana kadar örneklenmezler. Toplandıkça ilgili envanter bölümüne eklenmeli ve bu listeden
düşülmelidir. "Şemadaki yeri" sütunundaki § numaraları şema taslağına, "Durum" sütunundakiler bu belgeye aittir.

| Veri | Şemadaki yeri | Nereden toplanabilir | Durum |
|---|---|---|---|
| Sitenin saat dilimi | `Site.timeZone` (§16.8) | Yapılandırma; site konumu | Varsayılan "Europe/Istanbul"; doğrulanmalı |
| Gerçek konum (enlem, boylam, şehir) | `Site.latitude/longitude/city` | Yapılandırma | 41 / 29 yenilenebilir motorunun varsayımı (§12.1); gerçek site konumu mu, doğrulanmalı |
| Seri numarası, demirbaş numarası | `Equipment.serialNumber`, `assetTag` (§16.6) | NetBox (`serial`, `asset_tag` alanları kullanılıyorsa) | Yok |
| Kurulum ve söküm tarihi | `Equipment.installDate`, `decommissionDate` | NetBox ya da demirbaş kaydı | Yok |
| Firmware sürümleri (BMC dışı) | `Equipment.firmwareRevision` | BMC / Redfish envanteri | Yalnız BMC için var (§9.1) |
| UPS → pano → besleme bağlantısı | `feeds` zinciri (§5.3) | Oda tek hat şeması | Yok; varsayılmadı |
| A ve B yollarının aynı UPS'e bağlı olup olmadığı | `FailureDomain` (§16.3) | Oda tek hat şeması | Yok |
| Kablo türleri (Alveo sunucusu ↔ dizüstü ↔ KV260) | `Cabling.connectionKind` (§16.7) | FPGA ekibi | Yalnız güzergâh var (§5.1 `cable_route`) |
| Ağ arayüzleri (port sayısı, hız, ortam) | `NetworkInterface`, `networkPortCount` (§16.7) | `networkDescription` metni, NetBox arayüzleri | Kısmen (yalnız metin) |
| Ağ segmenti, IP planı | Ontoloji dışı (eşleme / CMDB) | NetBox IPAM | Ontolojiye alınmayacak |
| Ortak bağlantısının gecikmesi ve erişilebilirliği | `NetworkLatency`, `ConnectionAvailability` | `/api/idt/locations` yoklamaları | Yok |
| İşi gönderen kullanıcı ya da proje; çıkış durumu | `Account`, `submittedBy`, `exitStatus` (§16.5) | Ortak zamanlayıcısı | Yok; IDT'de gösterilip gösterilmeyeceği kararı bekliyor |
| İş gönderim zamanı, kuyruk bekleme süresi | `submitTime`, `queueWaitTime` (§16.5) | Ortak MQTT `jobs/<id>`; Run:ai simülasyonu | Kısmen (AutoRouter'da koşuya göre ms değerleri var) |
| Sayaç sıfırlama zamanı | `counterResetTime` (§16.2) | Simülatör başlangıç zamanı | Yok; simülatörün kaydetmesi gerekiyor |
| Frekans, güç kalitesi (THD) | Ayrılmış ad (§16.10) | PDU / UPS ölçümü | Yok |
| Prometheus metrik adlarının tam listesi | Eşleme tablosu (şema taslağı §11) | Kod tabanı, ipmi_exporter yapılandırması | Yok; eşleme tablosu için gerekli |
| Belge sürümleri ve tarihleri | `SourceDocument.documentVersion`, `dcterms:issued` | Belgelerin kendisi | Yalnız D3.6 (V1.8) var |
| GES ve depolama bataryasının fiziksel varlığı | `realizationKind` (physical / hypothetical) | Saha bilgisi | Şimdilik hypothetical; doğrulanmalı |
