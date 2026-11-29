# IDT data inventory — reference for the ontology

This document lists all data and data attributes that are **shown or used** on the IDT demo side.
It is the source for the new ontology work: every class, relation and attribute must rest on a row here.
A concept that is not here is not added to the ontology.

**Version note (v0.2 alignment):** This document is aligned with the ontology schema specification v0.2.
- Schema decisions (classes, relations, vocabularies, rules): `schema-specification.md`.
- Machine-readable counterpart: the `ontology/` folder.
- This document remains a **data list**; §2 and §3 were converted to v0.2 names, and evidence kinds were bound to a single scheme.
- Data that the schema expects but that is not yet present here are listed in §19.

## 0. Scope

**Included (IDT side):**

| Page / tab | Entry | Data endpoints |
|---|---|---|
| 3D Room | `web/idt.html` → `idt.ts` | `/api/state`, `/api/sites/{dc}/building`, `/api/sites/{dc}/devices/…/bmc`, `/api/integrations/fpga`, `/api/idt/locations`, `/api/idt/locations/{id}/state` |
| Job Placement - CPU/GPU/FPGA | `idt.html` tab `select` → `deviceSelectTab.ts` | `/api/integrations/device-selection` |
| Sustainability | `idt.html` tab `energy` → `renewablesTab.ts` | `/api/sites/{dc}/renewables` |
| Extended XGBoost scheduling | `web/cooling.html` | `/api/integrations/cooling-xgb` |
| AutoRouter | `web/router.html` | `/api/integrations/router-run` |
| Transformer | `web/transformer.html` | `/api/integrations/device-selection` |
| Run:ai | `web/runai.html` | `/api/integrations/gpu-share` |

**Not included:** `console.html` and everything in it (the other halls, CFD planes, airflow section, LLM
assistant, what-if panels, methods lab, the console's sustainability list), `energy.html` (not linked from the IDT
menu), the `idt_*` series read only by Grafana, and the Ontology and Architecture tab
itself. The Alibaba and Kalos datasets are not used on the IDT pages.

**Site:** IDT's own room is a single site: `idt-bitnet` ("Bitnet room"). Partner locations are opened from the site selector
(§13).

---

## 1. How the ontology should be built — warnings

In the earlier work, documents, pages and software components were shown as nodes in the same graph as domain
concepts. A data ontology is not built that way. The correct structure:

1. **Classes:** things in the domain. Example: `Site`, `Room`, `Rack`, `Device`, `CoolingUnit`, `BmcSensor`,
   `Job`, `Model`. A document, page, API endpoint or software module is **not a class**.
2. **Object properties:** links between classes. Example: `Rack locatedIn Room`,
   `Device mountedIn Rack`, `Job assignedTo Device`.
3. **Data properties:** the values of each class; each one has a **data type** and a **unit**.
   Example: `Device.powerWatts : float, W`.
4. **Individuals:** real records. Example: `K1` is a `Rack`, `K4-U25` is a `Device`. The ontology is the schema;
   individuals come from the data and are not written into the ontology one by one (a few are enough for illustration).

**How the extra columns in this document fit into the ontology:**

| Information in this document | Place in the ontology | Warning |
|---|---|---|
| Data type, unit | The data property's `range` and a unit note (QUDT units recommended) | Must be included |
| Evidence kind (measured / modelled / assumed / reference / partner live) | The value's **provenance**: an attribute (`evidenceKind`) for each observation or value, or PROV-O (`prov:wasGeneratedBy`, `prov:wasDerivedFrom`) | As a quality of the value, not as a separate class tree. Do not make class nodes |
| How it is produced (formula) | `rdfs:comment` / definition note, or a formula description for a derived attribute | The formula is not computed in the ontology, only defined |
| Where it comes from (Prometheus metric, NetBox field, config key) | **Mapping table** — kept separately, outside the ontology (template: schema specification §11) | No metric names or file paths are written into the ontology |
| Source document (D3.6 Table 17b, D3.4 Table 5 …) | Provenance of the value: the document identifier as the target of `prov:wasDerivedFrom` | A document is not a domain class; it is only a provenance target |
| Update frequency | Observation timestamp / measurement interval note | Optional |
| Where it is shown (page, row) | None | Does not enter the ontology; only in this document, for traceability |

**Recommended standard vocabularies** (to align with, instead of inventing from scratch): W3C **SOSA/SSN** (sensor, observation,
observed property), **QUDT** (units), **PROV-O** (provenance), **Brick Schema** (building, room, equipment, HVAC and
electrical points), **ML-Schema** (model, algorithm, run, evaluation measure). Linking classes to their counterparts
in these vocabularies with `subClassOf` / `equivalentClass` gives the ontology a "standard" rather than an "invented"
appearance.

**How telemetry is modelled:** Continuously changing values (power, temperature, current) are not fixed attributes
of the device; they are **observations**: `Observation` (timestamp, value, unit) → `observedProperty` (e.g. `InletTemperature`)
→ `hasFeatureOfInterest` (e.g. `Device K1-U01`). Fixed properties (model, core count, U position) become direct data
properties. An ontology that does not make this distinction shows a time series as a single number.

In v0.2 each continuous series (e.g. K1's top inlet temperature) is also defined as a **timeseries point** (`TimeseriesPoint`).
Individual observations are linked to this point; the series' location in Prometheus is kept in the mapping table.

**Evidence kinds (throughout this document):**

The evidence codes used in this document (originally Turkish) and the English codes in §15.2 and §15.3 were merged into **a single concept scheme** in v0.2.
The last column is the code's counterpart in that scheme (`ontology/idt-vocab.ttl`). The full mapping of the English codes is in schema specification §3.1.

| Code | Meaning | Concept in the merged scheme |
|---|---|---|
| measured | From a real measurement or record | `ev:Measured` (sub: MeasuredRun, MeasuredProfile, MeasuredStartup) |
| modelled | Calculated with a physics model or a rule | `ev:Modelled` (sub: Simulation, RtlSimulation, CppSimulation, SoftwareInTheLoop, PostRoute, PostRouteDriver, Prediction) |
| assumed | Not in the documents; recorded with its rationale in `config/assumptions.yaml` | `ev:Assumed` |
| reference | Published document, paper, datasheet, official factor | `ev:Reference` (sub: Literature, Datasheet, DocumentText) |
| inventory | What exists and where (NetBox or configuration) | `ev:Inventory` |
| partner (live) | Value sent by a partner location | `ev:PartnerReported` |
| derived | Calculated from other values in the browser or the API | `ev:Derived` |
| design | SmartDC's own room drawing | `ev:Design` (sub: Configuration) |
| control state | State set by a control or management decision (§8 `running`; §15.3 logical events) | `ev:ControlState` (sub: Logical) |
| not measured | No value; the field is left empty (§15.3 `energyJ`, §15.4 `energyUj`) | `ev:NotMeasured` (no observation is produced) |

Usage rules:
- **"provenance" is not an evidence kind.** The fields that carried this value in the earlier version (`inventorySource`, `source`,
  `hardwareSource`) were corrected.
- **Compound values are not written.** Values such as "inventory + assumed" were split per value.

---

## 2. Class tree (v0.2)

Details, alignment candidates and supporting sections: schema specification §4 and §16; OWL counterpart `ontology/idt-ontology.ttl`.
In parentheses: the name in the earlier version or the counterpart in this document.

```
Space
  Site                      (realizationKind: physical / simulated / hypothetical / partner)
    ReferenceFacility       (§11 reference facility; hypothetical)
  Building, Room
  Aisle                     (§5.1 hot aisle; Room.containment moved here)
  WorkArea                  (Office)
Equipment
  Rack
  Device                    (role as a SKOS concept via DeviceType; no subclass per role)
    BladeEnclosure, Blade
    PsuRedundant            (derived: (PSU−1)·rating ≥ maximum power)
  Component
    Cpu, Gpu, MemoryModule, Fan, PowerSupplyUnit, Drive, AcceleratorCard, NetworkInterface
    Processor               (ComputeTarget)
    Bmc
  PowerFeed, Pdu, Ups, UpsBattery, PowerPanel, Luminaire, FireSuppressionSystem
                            (ups, battery, power_panel, light, fire_suppression: moved from BuildingElement)
  CoolingUnit, Cdu
  DevelopmentEquipment → Notebook, FpgaBoard
  ComputePlatform           (Platform, ServerSpec, the compute aspect of Notebook)
  EnergyMeter               (v0.2; 24 h KPI meters)
  EnergySystem → PvSystem, StorageBattery (Battery), GridConnection
EquipmentGroup → RackRow, PowerPath, RedundancyGroup, FailureDomain, ComputePool   (v0.2)
BuildingElement             (passive elements only; type is a SKOS concept)
DeviceType, Manufacturer ⊑ Organization
Mounting, Placement, Cabling   (n-ary relation intermediate classes)
Observation → PerformanceMeasurement   (Metric, PsuReading, Kpi, RenewableSignal, Benchmark, EnergyReading, Run …)
ObservableProperty, TimeseriesPoint (v0.2), BmcSensor, ModellingProcedure
StateChangeEvent → BmcEvent, RouterEvent
AlertRule, Alert            (Anomaly)
EmissionFactor
Scenario → LoadScenario, OperatingStrategy (RenewableScenario S0–S3, Mode A–E, run types),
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

EvidenceKind ⊑ skos:Concept  (concepts of the idtv:evidence scheme; target of the evidenceKind relation)

Not classes: other value lists (SKOS concept schemes, ontology/idt-vocab.ttl);
D3.6 table structures (RatioRow, DesignTable, IopsPoint, BatchFigures, SavingRow, SavingStep, Decision):
derived from measurements, not stored.
```

---

## 3. Relations (v0.2)

Cardinality and characteristics (transitive, functional, inverse): schema specification §5 and §16. The last column shows the name
in the earlier version (blank if unchanged).

| Relation | Domain → Range | Source | Earlier name |
|---|---|---|---|
| `hasBuilding` | Site → Building | `building` file | |
| `hasRoom` | Site / Building → Room | `rooms[]`; NetBox Site → Location | |
| `hasAisle` | Room → Aisle | §5.1 hot aisle; `Room.containment` | — |
| `isPartOf` | BuildingElement → Building | `building.site` | `partOf` |
| `locatedIn` | Equipment → Space | `rack.room_id`; NetBox `rack.location` | |
| `hasPlacement` → `Placement` (x, y, z, yaw) | Rack / CoolingUnit / BuildingElement → Placement | `placement`; NetBox custom fields | |
| `hasMounting` → `Mounting` (`inRack`, `uPosition`) | Device → Mounting → Rack | `u_position`; NetBox `device.position` | `mountedIn` |
| `mountedIn` (shortcut: `hasMounting ∘ inRack`) | Device → Rack | same | `mountedIn` |
| `inEnclosure` + `bay` | Mounting → BladeEnclosure | `blades[].bay` | `inBay` |
| `inRow` + `rowIndex` | Rack / CoolingUnit → RackRow | §6 order (K1, K2, cooling unit, K3, K4) | — |
| `hasType` | Equipment → DeviceType | `devices[].type`; NetBox `device_type.slug` | |
| `madeBy` | DeviceType → Manufacturer | NetBox `manufacturer` | |
| `hasRole` | DeviceType → role concept | `role` | |
| `hasComponent` | Device → Component | `INTERIOR_PARTS`, accelerator | `contains` |
| `hasComponentType` | DeviceType → DeviceType | `cpuModel`, `gpuModel`, `accelerator`, `bladeModel` texts | — |
| `hasPowerFeed` | Rack → PowerFeed (A, B) | `power_feeds[]` | |
| `feeds` | PowerFeed → Pdu → PowerSupplyUnit | `pdu`; `state.py:400-404` (single PSU → A, dual → B) | `feeds`, `connectsTo` |
| `installedIn` | Pdu → Rack | PDU name (K1-PDU-A) | — |
| `onPath` | PowerFeed / Pdu / PowerSupplyUnit → PowerPath (A, B) | power feed side (§6.3) | — (v0.2) |
| `hasMember` | EquipmentGroup → Equipment | row, power path, redundancy group, pool | — (v0.2) |
| `serves` | CoolingUnit → Room / Rack | `Room.cooling.units` | |
| `servesRack` | Cdu → Rack | partner rack `cdu` field | — |
| `hasBmc` | Device → Bmc | BMC panel | |
| `sosa:hosts` | Bmc → BmcSensor | sensor list | `hasSensor` |
| `monitorsComponent` | BmcSensor → Component / Device | `serverInterior.ts` mapping | `monitors` |
| `sosa:hasFeatureOfInterest` | Observation → Site / Room / Rack / Device / Component / CoolingUnit / Cdu / PowerFeed / ComputePool | metrics | `observes` |
| `sosa:madeBySensor` / `sosa:usedProcedure` | Observation → BmcSensor / ModellingProcedure | BMC sensors; the formulas in this document | — |
| `hasPoint` / `fromPoint` | Entity → TimeseriesPoint ← Observation | Prometheus series | — (v0.2) |
| `onBmc`, `onSensor` | BmcEvent → Bmc / BmcSensor | event log (§9.4) | — |
| `triggeredByRule`, `raisedFor`, `basedOnObservation` | Alert → AlertRule / Equipment / Observation | `anomalies[]`; §10 rule table | `raisedFor` |
| `cabledTo` (+ `Cabling`) | Alveo server ↔ Notebook; Notebook ↔ FpgaBoard | `cable_route` elements | chain split into two links |
| `hasEnergySystem`, `usesEmissionFactor` | Site → EnergySystem; GridConnection / ScenarioOutcome → EmissionFactor | §11 inputs; §12.1 | — |
| `meters` | EnergyMeter → Site / Rack / PowerFeed / EnergySystem | 24 h KPI meters (§11) | — (v0.2) |
| `comparedAgainst` | Site → ReferenceFacility | `co2Savings24h` | — |
| `hasScenario`, `forScenario`, `baselineScenario` | Site → Scenario; ScenarioOutcome → Scenario | renewables engine; studies | `hasScenario`, `belongsTo` |
| `connectsToSite` | PartnerConnection → Site | `/api/idt/locations` | `hasLocation` |
| `hasCdu` | Site → Cdu | MQTT `cdu/<n>` | |
| `hasPool` | Site → ComputePool | partner pools (§13.3); GPU hall (§15.5) | — (v0.2) |
| `hasAllocation` → `WorkloadAllocation` / `GpuAssignment` (`toGpu`, `fraction`) | Workload → Device / Gpu | placement results | `assignedTo (+ GPU fraction)` |
| `assignedTo` | InferenceRequest → ExecutionConfiguration | AutoRouter | |
| PerformanceMeasurement (FOI = ExecutionConfiguration) + `forModel` | measurement → configuration, model | D3.6 tables, partner run | `runsOn` / `measuredOn` |
| `usesModel` | InferenceRequest / Study → Model | — | `uses` |
| `trainedOn` | Model → Dataset | — | |
| `hasArtifact`, `deployedOn` | Model → ModelArtifact → FpgaBoard | Transformer page; bitstream fraud112 | `deployedOn` |
| `hasCandidate`, `candidateConfiguration` | InferenceRequest → RoutingCandidate → ExecutionConfiguration | AutoRouter | `hasCandidate` |
| `hasAttempt`, `executedOn` | InferenceRequest → ExecutionAttempt → ExecutionConfiguration | AutoRouter | `executedOn` |
| `proposedBy` | CoolingSetting → Model (XGBoost) | cooling study | |
| `verifiedBy` | CoolingSetting → ModellingProcedure (physics check) | cooling study | |
| `evaluatesModel`, `onDataset` | ModelEvaluation → Model / Dataset | model measures (§14, §15) | — |
| `prov:wasDerivedFrom` (+ `sourceLocator`) | value → SourceDocument | every value | `wasDerivedFrom` |

---

## 4. Site

| Attribute | Description | Type | Unit | Source | Evidence |
|---|---|---|---|---|---|
| `id` | Site key (`idt-bitnet`); NetBox site slug | string | — | `inventory/idt_bitnet.py`, NetBox | inventory |
| `name` | Display name ("Bitnet room") | string | — | configuration | inventory |
| `sourceKind` | simulated / replay / hybrid / partner (v0.2: `dataSourceMode`; the reality kind is a separate field: `realizationKind`) | enum | — | `api/state.py` | design (configuration) |
| `hasBuilding` | Whether building geometry exists | bool | — | derived | inventory |
| `inventorySource` | Whether the inventory comes from NetBox or from configuration (v0.2: written with PROV as an agent) | enum (netbox, config) | — | API | inventory |
| `timestamp` | Last update | float | s (unix) | API | — |
| `rackView` | Whether racks are drawn as boxes (partner sites only) | enum (box) | — | API | — |
| `deviceIntegration` | Additional role for a device (K2-U32 → ai-host) | map | — | configuration | assumed |

## 5. Building and room

### 5.1 Building / BuildingElement (`config/sites/idt_bitnet_building.json`)

Frame: metres; x east, y north, z up; origin at the glass viewing wall. All of it is SmartDC's own design.

| Attribute | Description | Type | Unit | Evidence |
|---|---|---|---|---|
| `kind` | Element type (see the §2 list: 6 lights, 4 walls, 4 floor tiles, 3 floors, 3 windows, 2 aisle doors, 2 cable routes; one each of door, aisle ceiling, cable tray, UPS, battery, panel, fire suppression, panel stand, wall panel, desk, notebook, FPGA board) | enum | — | design |
| `label` | Name (e.g. "UPS (20 kVA)") | string | — | design |
| `min`, `max` | Box corners [x, y, z] | float[3] | m | design |
| `info` | Info card text (UPS, battery, panel, fire suppression, desk, notebook, KV260) | string | — | assumed / reference |
| `tone` | Appearance type (glass, carpet; cable: server / board) | string | — | design |
| `points` | Cable route | float[3][] | m | design |
| `source` | Always "design" (v0.2: field removed; the evidence kind of the values is directly "design") | literal | — | design |

Room constants: room x −1.6…4.6 m, y 0…3.27 m; hot aisle 1.0 m and contained; walls 0.12 m thick, 3.0 m
high; raised floor 0.40 m; rack box 0.6 × 1.07 × 2.0 m.

Power feed capacity in the panel info: √3 × 400 V × 16 A × 80% ≈ 8.87 kW (assumed).

### 5.2 Room and RoomCooling

| Attribute | Description | Type | Unit | Source | Evidence |
|---|---|---|---|---|---|
| `id` | Room key (`bitnet-room`); NetBox location slug | string | — | configuration / NetBox | inventory |
| `name` | "Small edge data centre" | string | — | configuration / NetBox | inventory |
| `containment` | Aisle containment (open / cold / hot); here hot | enum | — | configuration | assumed |
| `supplySetpoint` | Supply air setpoint (21.0) | float | °C | configuration | assumed |

Room observations (in the cooling unit panel):

| Attribute | Description | Type | Unit | Formula | Evidence |
|---|---|---|---|---|---|
| `supplyRatio` | Supply airflow / rack demand | float | ratio | min(max(excess supply, min airflow/demand), max airflow/demand) | modelled |
| `rciHi`, `rciLo` | Rack Cooling Index (high / low) | float | % | 100(1 − Σ(T−27)⁺/(n·5)); 100(1 − Σ(18−T)⁺/(n·3)) | modelled |
| `rti` | Return Temperature Index | float | % | 100·ΣQ / Q_supply | modelled |
| `shi` | Supply Heat Index | float | ratio | room thermal model | modelled |

## 6. Rack

Four racks: K1–K4. Order: K1, K2, cooling unit, K3, K4 (the order in the real room); the contents are demo configuration.

### 6.1 Fixed attributes

| Attribute | Description | Type | Unit | Source | Evidence |
|---|---|---|---|---|---|
| `id` | Rack name | string | — | configuration / NetBox `name` | inventory |
| `roomId` | Room it is in | string | — | NetBox `location` | inventory |
| `rackType` | Rack type label | string | — | configuration | inventory |
| `capacityKw` | Rack power budget (8.0) | float | kW | configuration | assumed |
| `uHeight` | Height (42) | int | U | NetBox `u_height` | inventory |
| `gpuEquipped` | Whether there is a device with GPUs | bool | — | derived | derived |
| `placement.x/y/z`, `yawDeg` | Floor position, base height, orientation | float | m, ° | NetBox custom fields `x_m`, `y_m`, `z_m`, `yaw_deg` | design |
| `provenance` | Whether it is a real rack or a copy; description of the contents | string | — | NetBox custom field | inventory (the rack exists) / assumed (contents) |
| `netboxUrl` | NetBox link | url | — | NetBox | inventory |

### 6.2 Observations (5 s)

| Attribute | Description | Type | Unit | Formula / production | Evidence |
|---|---|---|---|---|---|
| `activePowerKw` | Rack active power | float | kW | apparent power × power factor (≈ Σ device power) | modelled |
| `powerCapacityUtilization` | Active power / capacity | float | ratio | `activePowerKw / capacityKw` | modelled |
| `inletTempTop/Middle/Bottom` | Inlet air at 1.75 / 1.0 / 0.3 m | float | °C | room thermal model + noise | modelled |
| `outletTemp` | Rack outlet air | float | °C | Σ(CFM·exhaust) / ΣCFM | modelled |
| `deltaT` | Outlet − mean inlet | float | °C | — | modelled |
| `relativeHumidity` | Inlet relative humidity | float | % | 42% base + noise | assumed |
| `dewPoint` | Dew point | float | °C | Magnus (mean inlet, relative humidity) | modelled |
| `airflowCfm` | Rack airflow | float | CFM | Σ device CFM | modelled |
| `deltaPressure` | Plenum pressure difference | float | Pa | 12 Pa base + noise | assumed |
| `recirculationRatio` | Recirculation (rack SHI) | float | ratio | (T_inlet − T_supply) / (T_outlet − T_supply) | modelled |
| `apparentPowerKva` | Apparent power | float | kVA | V · mean(I) · √3 / 1000 | modelled |
| `powerFactor` | Power factor | float | — | 0.96 base + noise (0.85–1) | assumed |
| `voltage` | PDU voltage | float | V | 400 fixed | assumed |
| `phaseA/B/CCurrent` | Phase currents | float | A | I_mean = (P/PF)/(√3·V), with phase weights | modelled |
| `phaseImbalance` | Largest phase deviation | float | ratio | max\|I_x − I_mean\| / I_mean | modelled |
| `avgCpuLoad`, `avgGpuLoad` | Mean server load | float | % | mean of active devices | modelled |
| `loadConcentrationIndex` | Coefficient of variation of CPU load | float | — | std / mean | modelled |
| `fanSpeedRpmAverage` | Rack fan speed | float | rpm | 5000 base + noise | assumed |
| `gpuThrottlingEventsTotal` | Total throttling events | int (counter) | count | number of throttled devices added per tick | modelled |
| `severity` | Rack alert level | enum (ok, warning, critical) | — | from alerts | derived |

### 6.3 PowerFeed / PDU (A and B in each rack)

| Attribute | Description | Type | Unit | Formula | Evidence |
|---|---|---|---|---|---|
| `name` | Power feed name (K1-A, K1-B) | string | — | — | modelled |
| `pdu` | 0U PDU name (K1-PDU-A) | string | — | — | inventory / assumed |
| `capacityKw` | Power feed capacity | float | kW | √3 × 400 V × 16 A × 80% ≈ 8.87 | assumed |
| `psus` | Number of PSUs connected to this side | int | count | single PSU → A, dual → B | modelled |
| `loadKw` | Load of the power feed | float | kW | Σ device power / PSU count, across the sides | derived |

**Power paths (v0.2):**
- The A-side power feeds, the PDUs and the PSUs connected to them form power path A; those on the B side form power path B
  (`PowerPath`).
- A device whose PSUs are on different paths is also redundant at path level (`RedundancyGroup`, N+1).
- Data on whether the two paths are fed from the same UPS is not in this document (§19).

## 7. Device

94 devices (K1 20, K2 26, K3 26, K4 22). Name format `K<n>-U<nn>`.

### 7.1 Fixed attributes (device)

| Attribute | Description | Type | Unit | Source | Evidence |
|---|---|---|---|---|---|
| `name` | Device name (unique within the rack) | string | — | NetBox `name` | inventory |
| `uPosition` | Lowest U (counted from the bottom) | int | U | NetBox `position` | inventory (demo layout) |
| `status` | active / offline / planned | enum | — | NetBox `status` | inventory |
| `integration` | Additional role: fpga / fpga-host / ai-host | enum | — | configuration | assumed |
| `blades[]` | Blade servers inside the enclosure (`name`, `bay`, `model`) — K2-U25 VRTX 4× M630, K3-U33 FX2s 4× FC630 | list | — | derived | inventory / assumed |
| `netboxUrl` | NetBox link | url | — | NetBox | inventory |

### 7.2 DeviceType (model card; flattened onto the device)

30 types + the Alveo server type. The hardware details are demo configuration (in the assumption register).

| Attribute | Description | Type | Unit | NetBox field | Evidence |
|---|---|---|---|---|---|
| `manufacturer` | Manufacturer (Dell, HPE, Supermicro, Fujitsu …) | string | — | `manufacturer.name` | assumed |
| `model` | Model name | string | — | `model` | assumed |
| `role` | gpu-server / compute-server / storage-server / network-switch / appliance | enum | — | (from configuration) | assumed |
| `uHeight` | Height | int | U | `u_height` | assumed |
| `idlePowerW` | Idle power | float | W | custom field `idle_power_w` | modelled (PSU capacity × role share rule) |
| `maxPowerW` | Maximum power | float | W | power port `maximum_draw` | modelled |
| `cpuModel` | Sockets × CPU (cores / socket) | string | — | custom field | assumed |
| `cpuCores` | Total cores | int | cores | custom field | assumed |
| `memoryGb` | Memory | int | GB | custom field | assumed |
| `storage` | Disk description | string | — | custom field | assumed |
| `network` | Network interfaces | string | — | custom field | assumed |
| `gpuCount` | Number of GPUs | int | count | custom field | assumed |
| `gpuModel` | GPU model | string | — | custom field | assumed |
| `accelerator` | Non-GPU accelerator (e.g. "1× AMD Alveo U50, PCIe, 8 GB HBM2, up to 75 W") | string | — | custom field | assumed (75 W datasheet: reference) |
| `psuCount` | Number of PSUs | int | count | (from configuration) | assumed |
| `psuRatingW` | PSU rating | float | W | custom field `psu_rating_w` | assumed |
| `hardwareSource` | Text on the provenance of the hardware details (v0.2: written with PROV) | string | — | custom field | inventory |
| `bladeBays`, `bladeModel` | Number of enclosure bays, blade model | int, string | — | — | assumed |

### 7.3 Device observations (5 s)

| Attribute | Description | Type | Unit | Formula / production | Evidence |
|---|---|---|---|---|---|
| `powerWatts` | Electrical power | float | W | idle + (max − idle)·u; on a GPU server u = (GPU share·GPU + (1−share)·CPU)/100; for a switch / appliance u = 0.35; the rack total is scaled to the load scenario | modelled |
| `cpuLoad` | CPU load | float | % | base (45%) × daily work factor × height trend × load scale + noise | modelled |
| `gpuLoad` | GPU load (GPU servers) | float | % | base (55%) × the same factors; × 0.75 when throttled | modelled |
| `inletTemp` | Inlet air | float | °C | from the rack's inlet profile, at the device's U height + noise | modelled |
| `exhaustTemp` | Exhaust air | float | °C | inlet + 1.76 · P_W / CFM | modelled |
| `gpuThrottled` | Whether the GPU is throttling | 0/1 | — | switches on at inlet > 28 °C, off at < 27 °C | modelled |
| `operationalState` | 0 running, 3 protective shutdown | int (code) | — | inlet ≥ BMC inlet threshold (42 °C) → 3 | modelled |
| `gpuTempMax` | Hottest GPU | float | °C | largest of the GPU sensors | modelled |
| `gpu<i>Power`, `gpu<i>Utilization`, `gpu<i>Temp` | Per-GPU power, utilisation, temperature (when the panel is open) | float | W, %, °C | power × GPU share / GPU count; utilisation = GPU load; temperature = GPU sensor | modelled |

Device values derived in the browser:

| Attribute | Description | Unit | Formula | Evidence |
|---|---|---|---|---|
| `deltaT` | Exhaust − inlet | °C | — | derived |
| `utilization` | Power / maximum power | % | min(100, power/max·100) | derived |
| `humidity` | Relative humidity at the device inlet | % | Magnus, rack dew point + device inlet | derived |
| `carbonRate` | The device's share of CO₂ | g/h | site CO₂ rate × device power / IT power | derived |

The "Top emitters" list shows the first 5 active devices by this `carbonRate` value.

**Colour modes** (a view, does not enter the ontology; listed for the attribute each shows): status (inlet temperature,
state, throttling), power (W), utilization (%), temperature (inlet, ASHRAE A1 ranges), humidity (%), carbon (g/h).

## 8. CoolingUnit (in-row cooling unit)

Single unit: `IRC-R1`, between K2 and K3.

| Attribute | Description | Type | Unit | Source | Evidence |
|---|---|---|---|---|---|
| `name` | Unit name | string | — | configuration | inventory |
| `model` | APC InRow RD ACRD100 (in the API, not shown on the page) | string | — | configuration | reference (2022 room paper) |
| `capacityKw` | Cooling capacity (18) | float | kW | configuration | assumed |
| `maxAirflow` | Maximum airflow (0.811) | float | m³/s | configuration | measured (2022 record) |
| `form` | in_row | enum | — | configuration | assumed |
| `placement` | Floor position | (x, y, z) | m | configuration | design |

Observations (5 s):

| Attribute | Description | Type | Unit | Formula | Evidence |
|---|---|---|---|---|---|
| `supplyTemp` | Supply air | float | °C | room thermal model (holds 21 °C while capacity suffices) | modelled |
| `returnTemp` | Return air | float | °C | supply + heat / (ρ·cₚ·airflow) | modelled |
| `airflow` | Supply airflow | float | m³/s | the unit's share of the room supply | modelled |
| `loadKw` | Heat removed | float | kW | — | modelled |
| `utilization` | Load / capacity | float | ratio | `loadKw / capacityKw` | modelled |
| `fanSpeed` | Fan speed | float | % | — | modelled |
| `running` | Whether it is running | 0/1 | — | — | control state |

As there is a single cooling unit, there is no cooling redundancy (v0.2: `RedundancyGroup`, arrangement N).

## 9. BMC / IPMI

Values are read from Prometheus under their ipmi_exporter names.

### 9.1 Bmc (per server)

| Attribute | Description | Type | Unit | Evidence |
|---|---|---|---|---|
| `available`, `reason` | Whether BMC data exists; if not, why (no_bmc, not_installed, no_data) | bool, enum | — | — |
| `chassisOn` | Chassis power state | bool | — | modelled |
| `manufacturer`, `firmwareRevision` | BMC information | string | — | assumed |
| `power.current/min/max/avg` | DCMI power statistics (10 min window) | float | W | modelled |
| `psuRatingW`, `psuRedundant` | PSU rating (750); redundancy: (PSU−1)·rating ≥ maximum power | float, bool | W | assumed / derived |
| `eventWindowMinutes` | Event log window (360) | int | min | — |

### 9.2 BmcSensor

Common attributes: `id`, `name`, `kind`, `unit`, `value`, `state` (0 nominal, 1 warning, 2 critical), thresholds
`lcr`, `lnc`, `unc`, `ucr` (lower critical, lower warning, upper warning, upper critical). The thresholds are assumed.

| Sensor | Kind / unit | How the value is produced | Threshold (UNC / UCR) |
|---|---|---|---|
| Inlet Temp | temperature °C | = device inlet | 38 / 42 (42 triggers protective shutdown) |
| Exhaust Temp | temperature °C | = device exhaust | 70 / 75 |
| CPU1…n Temp | temperature °C | inlet + rise_cpu · CPU load / fan_scale^0.8 + noise | 90 / 100 |
| GPU1…n Temp | temperature °C | inlet + rise_gpu · GPU load / fan_scale^0.8; ≥ UNC when throttled | 87 / 92 |
| DIMM A/B Temp | temperature °C | rise_dimm × CPU load | 85 / 95 |
| Drive Bay n Temp | temperature °C | rise_drive × CPU load (if the sensor exists) | 60 / 70 |
| FAN1…n | fan rpm | nominal · fan_scale · (±3%) + noise | LNC 0.4×, LCR 0.25× nominal |
| 12V, 5V, 3.3V | voltage V | nominal (12 V × (1 − 0.005·CPU)) + noise | ±5% / ±10% |
| PSUn Status | state | fixed 1 (present) | — |
| PSUn Power In | power W | device power / PSU count | 0.9 / 1.0 × PSU rating |
| PSUn Current In | current A | P / ((V_line/√3)·PF) | — |

### 9.3 PsuReading

| Attribute | Description | Type | Unit | Formula | Evidence |
|---|---|---|---|---|---|
| `name` | PSU name | string | — | — | — |
| `inputW` | Input power | float | W | from the sensor | modelled |
| `loadRatio` | Load ratio | float | ratio | input / PSU rating | derived |
| `efficiency` | Efficiency | float | ratio | 80 PLUS Platinum-like curve | assumed |
| `outputW` | Output power | float | W | input × efficiency | derived |

### 9.4 BmcEvent

| Attribute | Description | Type | Unit |
|---|---|---|---|
| `timestamp` | Event time | float | s |
| `source` | sensor / chassis / runtime | enum | — |
| `name` | Sensor or state name | string | — |
| `previous`, `current` | Previous / new state | enum | — |
| `value` | Value at the moment of change | float | sensor unit |

Events are reconstructed from the state history in Prometheus (30 s step, at most 50 events) — derived.

### 9.5 Internal parts of the Alveo server (K4-U25)

Parts: Alveo U50 card, CPU1, CPU2, DIMM A, DIMM B, 6 fans, 2 PSUs (750 W), 8 drives. Sensor mapping: CPU1/2 Temp,
DIMM A/B Temp, FAN1–6, PSU1/2 Power In. The Alveo card and the drives have no sensor. Server: Dell PowerEdge R740 +
AMD Alveo U50, 2U, 198 / 595 W, 2× Intel Xeon Gold 6230 (40 cores), 192 GB, 2× 960 GB SATA SSD, 2× 10 GbE
SFP+. All assumed; the card's 75 W upper limit is from the datasheet (reference).

## 10. Alert

| Attribute | Description | Type | Unit |
|---|---|---|---|
| `ruleName` | Rule name | enum | — |
| `severity` | warning / critical | enum | — |
| `value` | Measured value | float | per rule |
| `threshold` | Threshold | float | per rule |
| `description` | Description | string | — |

| Rule | Value | Warning / critical | Unit |
|---|---|---|---|
| `thermal_delta_t` | Smallest rack ΔT over the last 1 min | 15 / 18 | °C |
| `inlet_top_temperature` | Smallest top inlet temperature over the last 1 min | 27 / 30 | °C |
| `phase_imbalance` | Phase imbalance | 0.05 / 0.15 | ratio |
| `gpu_throttling_detected` | Throttling events in the last 2 min | > 0 / — | count |

Alerts are produced per rack, every 5 s, by deterministic rules (derived).

## 11. Site KPIs (top bar)

| Attribute | Description | Type | Unit | Definition | Time base | Evidence |
|---|---|---|---|---|---|---|
| `pue` | Instantaneous PUE | float | — | facility power / IT power (in the browser) | instantaneous | derived |
| `pue24h` | Energy-based PUE | float | — | Δfacility energy / ΔIT energy | 24 h | modelled |
| `facilityPowerKw` | Facility power | float | kW | IT + IT×distribution loss + cooling + lighting | instantaneous | modelled |
| `itLoadKw` | IT load | float | kW | Σ rack active power | instantaneous | modelled |
| `coolingPowerKw` | Cooling power | float | kW | air heat / COP | instantaneous | modelled |
| `carbonRate` | CO₂ rate | float | kg/h | grid power × grid factor; grid = facility − min(PV, facility) | instantaneous | modelled |
| `gridCarbonIntensity` | Grid emission factor (0.474) | float | kg CO₂/kWh | (1 − grid renewable share) × fossil factor | fixed | reference (ETKB 2022) |
| `ref24h` | Renewable Energy Factor (D3.2) | float | % | Δrenewable energy / Δfacility energy | 24 h | modelled (from the PV assumption) |
| `co2Savings24h` | CO₂ reduction relative to the old reference facility (D3.2) | float | % | (reference CO₂ − actual CO₂) / reference CO₂ | 24 h | modelled (against an assumption) |
| `rackCount` | Number of racks | int | count | — | — | inventory |

**Meters (v0.2):** The 24 h values (`pue24h`, `ref24h`, `co2Savings24h`) are calculated from the differences of the facility, IT and renewable energy
meters. These are the simulator's virtual meters (`EnergyMeter`). The meters reset when the simulator
restarts (§17 item 2); the schema therefore requires the reset time (`counterResetTime`) and the actual window.

KPI inputs (all assumed; not shown as numbers in the bar):

| Input | Value | Unit |
|---|---|---|
| Cooling COP (air) | 2.3 | — |
| Distribution loss ratio | 0.10 | — |
| Lighting | 1.5 | kW |
| PV system installed capacity | 20 | kWp |
| PV system capacity factor | 0.1541 (= 1350 / 8760) | — |
| Certified renewable share | 0 | — |
| Grid renewable share | 0 | — |
| Reference facility: COP 2.2, loss 0.1, lighting 2.0 kW, boiler efficiency 0.9, natural gas 0.202 kg CO₂/kWh | — | — |

## 12. Sustainability — renewables engine (D3.4)

8760-hour model year; all values modelled, on an annual basis.

### 12.1 RenewableEngineInput (all assumed, D3.4 §3 Table 3)

| Attribute | Value | Unit | Description |
|---|---|---|---|
| `pvPeakKw` | 20 | kWp | PV system installed capacity |
| `pvSpecificYield` | 1350 | kWh/kWp·year | Annual specific yield |
| `latitude`, `longitude` | 41, 29 | ° | Solar curve and solar time |
| `flexibleShare` | 0.08 | ratio | Largest shiftable share of daily energy |
| `maxHourReduction` | 0.2 | ratio | Largest share by which one hour can be reduced |
| `batteryKwh` | 30 | kWh | Battery capacity |
| `batteryKw` | 10 | kW | Battery power limit |
| `batteryRoundTrip` | 0.9 | ratio | Round-trip efficiency |
| `batterySocMin`, `batterySocMax` | 0.1, 0.9 | ratio | State-of-charge window |
| `referenceAnnualMwh` | 57.23 | MWh/year | D3.4 reference pool energy |
| `referenceMinKw`, `referenceMaxKw` | 4.93, 7.85 | kW | Reference load range |
| `referenceGridFactor` | 0.431 | kg CO₂/kWh | D3.4 grid factor |
| `loadMode` | d34 / site | enum | Load: the D3.4 reference pool or the room's mean over the last 1 h |

### 12.2 RenewableScenario (S0–S3)

S0 grid only; S1 PV direct; S2 S1 + job shifting; S3 S2 + battery.

| Attribute | Description | Type | Unit | Formula |
|---|---|---|---|---|
| `id`, `name` | Scenario identifier and name | string | — | — |
| `gridMwh` | Drawn from the grid | float | MWh/year | Σ grid kW / 1000 |
| `renewableMwh` | PV that meets the load (directly or from the battery) | float | MWh/year | — |
| `refPercent` | Renewable energy factor | float | % | 100 × Σ renewable / Σ load |
| `surplusMwh` | Unused PV (export or curtailment) | float | MWh/year | — |
| `co2T` | Annual CO₂ | float | t | grid MWh × factor |
| `co2SavingT` | CO₂ avoided relative to S0 | float | t | S0 CO₂ − scenario CO₂ |
| `shiftedMwh` | Shifted job energy | float | MWh/year | Σ max(old load − scheduled load, 0) |
| `batteryMwh` | Annual battery charge (in the API, not shown) | float | MWh | — |

Also: `loadMwh`, `loadMinKw`, `loadMaxKw`, `meanLoadKw`, `pvMwh` (annual PV, ≈ 27 MWh), `gridKgPerKwh`.
The published results of D3.4 Table 5 (`refPercent`, `co2T`) remain as a reference for comparison.

Monthly values: `loadMwh`, `pvMwh`, `S1RenewableMwh` etc. (MWh/month). 48-hour window: `pvKw`, `loadKw`,
`scheduledKw`, `gridKw`, `socPercent`, `batteryChargeKw`, `batteryDischargeKw` (hourly).

### 12.3 RenewableSignal ("now", the hour in the model year)

| Attribute | Description | Type | Unit | Formula |
|---|---|---|---|---|
| `shiftRecommendation` | run_now / defer / no_shift | enum | — | PV > load → run_now; defer if surplus will remain later in the day |
| `renewableAvailableKw` | Current PV | float | kW | — |
| `loadKw` | Current demand | float | kW | — |
| `residualGridKw` | Grid power needed | float | kW | max(load − PV, 0) |
| `renewableMatchRatio` | Share of demand met by PV | float | % | min(PV, load) / load |
| `batterySocPercent` | Battery state of charge (S3) | float | % | — |
| `surplusAheadKwh` | PV surplus until the end of the day | float | kWh | — |
| `carbonFactor` | Grid factor | float | kg/kWh | — |

## 13. Partner locations (from the site selector)

### 13.1 PartnerLocation

| Attribute | Description | Type | Unit |
|---|---|---|---|
| `id`, `name` | Location identifier and name | string | — |
| `kind` | rest / mqtt | enum | — |
| `status` | disconnected / ok / error; `error` text | enum, string | — |
| `sample` | Whether it is sample data | bool | — |
| `url`, `host`, `ip` | Endpoint address | string | — |
| `lastOk` | Last valid snapshot | float | s (unix) |
| `racks`, `devices` | Number of racks and devices | int | count |
| `cdu` | CDU shown | int | — |

### 13.2 REST partner site (iDT4GDC data contract v1; partner live)

Site: `facilityPowerKw` (= facility.total_power_kw), `itLoadKw`, `coolingPowerKw`, `gridCarbonIntensity`
(0.474 if not sent), `carbonRate` = max(total − renewable, 0) × factor, `renewableShareNow` =
renewable / total. Rack: `activePowerKw`, `inletTemp`, `outletTemp`, `humidity`. Device: `name`, `role`,
`manufacturer`, `model`, `uPosition`, `uHeight`, `status`, `gpuCount`, `powerW`, `cpuUtil`, `gpuUtil`,
`inletTemp`, `outletTemp`. If the partner has no rack positions, the layout is ours (assumed).

### 13.3 PartnerTwin (MQTT live twin)

| Attribute | Description | Type | Unit | Source |
|---|---|---|---|---|
| `simId` | Simulation identifier | string | — | every message |
| `itPowerKw` | Hall IT power | float | kW | `power` |
| `maxReturnTemp`, `supplyTemp` | Hottest CDU return, supply | float | °C | `power` |
| `jobsRunning`, `jobsPending` | Job counts | int | count | `system` |
| `cpuNodesRunning/Total`, `gpuNodesRunning/Total` | Busy nodes per pool (v0.2: the CPU and GPU pools are `ComputePool`; the subject of the observation is the pool) | int | count | derived from jobs |
| `coolingPowerKw` | Total CDU pump power | float | kW | `cdu/*` |
| `energyMwh` | IT energy since the start of the simulation | float | MWh | `system` |
| `carbonT`, `carbonRate` | Total CO₂; its rate | float | t, kg/h | `system` (rate derived) |
| `demoJobs[]` | Last 8 jobs (`jobId`, `state`, `nodeCount`) | list | — | `jobs/<id>` |

Cdu: `cduNumber`, `powerKw`, `returnTemp` (°C), `flow` (L/min; gpm × 3.785). Rack (box view):
`activePowerKw`, `cdu`, `nodesRunning`, `nodesTotal`.

## 14. FPGA development station and recorded results

Source: the FPGA team's recorded package (`config/integrations/fpga_results.json`) — measured (record).

| Class | Attribute | Description | Type | Unit |
|---|---|---|---|---|
| Notebook | `cpu`, `gpu`, `ram` | Intel Core 7 240H; RTX 5060 Laptop (8 GB); 32 GB | string | — |
| FpgaBoard | `name`, `detail` | AMD Kria KV260; Zynq UltraScale+ K26, bitstream fraud112 | string | — |
| Application | `application` | Fraud detection in bank transactions | string | — |
| Model | `name`, `trees`, `maxDepth`, `features`, `testSamples`, `accuracy`, `f1` (+ `precision`, `recall`) | XGBoost: 150 trees, depth 4, 112 features, 6141 samples, accuracy 0.9308, F1 0.8681 | string / int / float | — |
| Benchmark | `target` (cpu/gpu/fpga), `batch`, `medianMs`, `p95Ms`, `throughputPerS` | Latency and throughput by batch size (5 sizes) | int / float | ms, transactions/s |
| BenchmarkRun | `warmup`, `measured` | Number of warm-up and measurement calls (20 / 200) | int | count |
| EnergyReading | `target`, `batch`, `idleW`, `activeW`, `incrementalMjPerTx`, `scope` | GPU 7.06 / 20.644 W (NVML); FPGA 3.116 / 3.359 W (INA260, K26 module); CPU none | float | W, mJ/transaction |
| Validation | `samples`, `disagreements`, `flagged`, `flaggedFraud`, `fraud` | Agreement of the FPGA with the reference (0 disagreements in 6141) | int | count |

Relations: Notebook `cabledTo` FpgaBoard; Alveo server `cabledTo` Notebook; Benchmark `measuredOn` target;
Model `deployedOn` FpgaBoard.

## 15. AI studies

### 15.1 Extended XGBoost scheduling (cooling) — `cooling.html`

Offline study (`optimization/cooling_xgb.py`); synthetic training data; XGBoost proposes, physics verifies.
The whole page is simulation.

**Method (study settings, assumed):**

| Attribute | Value | Unit |
|---|---|---|
| `limitC` | 70 (CPU temperature limit) | °C |
| `marginC` | 3 | °C |
| `targetC` | 67 (limit − margin) | °C |
| `supplyGrid` | 18 … 28.5, step 0.5 | °C |
| `dutyGrid` | 0.2 … 1.0, step 0.05 | ratio |
| `baselineSupplyC`, `baselineCpuTargetC` | 18; 50 (old setting) | °C |
| `cop` curve | COP at 18 °C, slope, free-cooling COP, approach | —, 1/K, —, K |
| `samples`, `trainShare` | 18,300; 0.8 | rows, ratio |
| XGBoost | 300 trees, depth 5, learning rate 0.08 | — |

**Model (XGBoost, two of them):** a power model and a CPU temperature model. Features (`features_ext`): `u` (CPU
utilisation, 0–1), `idle` (W), `pmax` (W), `cores`, `fanW` (W), `tin` (inlet, °C), `duty` (fan duty). The basic model
does not see `tin` and `duty`. Targets: `p` (server power, W), `t` (CPU temperature, °C).

**ModelMetrics:** `powerRmseExt` 3.87 W; `tempRmseExt` 0.761 °C; `powerRmseBasic` 18.94 W (not shown).

**Climate:** `id` (mech, econ_cold, econ_mild), `label`, `outdoorMean`, `outdoorSd` (°C).

**Study geometry:** racks (`id`, `x`, `y`, `uHeight`), servers (`name`, `model`, `rack`, `uPosition`,
`uHeight`, `cores`, `idleW`, `maxW`, `fanW`, `th` thermal resistance K/W), fixed devices (`name`, `model`, `role`,
`powerW`), cooling unit (`name`, `model`, `airflow`, `capacityKw`, `x`, `y`), `powerScale` (`scenario` ws1,
`scenarioW` 14,850 W, `factor` 0.3973), `totalCores`.

**Test (workload):** `shareCores` (D4.5 Table 5 load, out of 1344 reference cores: 20, 56, 100, 200, 504, 680),
`cores` (scaled to the room), `eawaCores[]` (cores per server with the ECO-EAWA placement), `jointCores[]`.

**CoolingRun** (four runs: baseline old setting, xgboost same placement + XGBoost cooling, joint XGBoost placement
+ cooling, optimum physics search upper bound):

| Attribute | Description | Type | Unit |
|---|---|---|---|
| `tSup` | Supply air setting | float | °C |
| `cop` | Cooling unit COP | float | — |
| `freeFraction` | Free-cooling share of the year | float | ratio |
| `serverW`, `cpuW`, `fanW`, `leakW`, `fixedW`, `plantW`, `totalW` | Power components | float | W |
| `maxCpuC` | Hottest CPU | float | °C |
| `supplyRatio` | Supply / demand airflow | float | ratio |
| `racks[]` | `id`, `heatW`, `flow` (m³/s), `inletC[3]` (°C) | — | — |
| `servers.duty[]`, `tin[]`, `tCpu[]`, `pW[]`, `fanW[]`, `leakW[]` | Settings and results per server | float[] | ratio, °C, W |
| `predicted.tCpu[]`, `maxCpuC`, `totalW`, `serverW` | XGBoost prediction | float | °C, W |
| `verified` | Whether the physics check stayed within the limit | bool | — |

**SavingStep (waterfall):** `id` (baseline, plant, fan, leak, cpu, fixed, placement, xgboost), `w` (W).

**Source tables (reference):** ECO-Qube D4.4 Table 2 (fan duty, server power, CPU temperature; measured), D4.4
Tables 14–29 and D4.5 Table 5 (placement tests: random, ECO-EAWA measured; XGBoost predicted), XGBoost
simulation package results (range of change per climate %, placement contribution %, model RMSEs).

### 15.2 Job Placement - CPU/GPU/FPGA (`idt.html` tab)

All values come from the iDT4GDC D3.6 V1.8 tables or from the RD-FAXID paper (reference); the evidence class of each value
is in the document.

**EvidenceClass (value list):** measured, post_route, post_route_driver, literature, sil, rtl_sim, cpp_sim,
text, derived, datasheet.

| Class | Attributes | Unit | Source |
|---|---|---|---|
| ComputeTarget (Device) | `key` (cpu, gpu, kv260), `name` (AMD Ryzen 9 7940HS, NVIDIA RTX 4070 Laptop, AMD Kria KV260), `kind` (cpu, gpu, fpga), `priceUsd` (not shown) | USD | D3.6 |
| CallScenario | `id` (c, pynq, pynq_dma), `addedMs` (0.012 / 0.40 / 0.80), `label`, `evidence`, `note` | ms | D3.6 Table 17a |
| Target | `id` (cpu, gpu, kv260-c, kv260-pynq, kv260-pynq_dma), `device`, `scenario`, `evidence` | — | API |
| Run | `n` (1, 100, 10,000 samples/call), `latencyMs`, `energyUj` (per prediction), `iops` (= n / latency) | ms, µJ, predictions/s | D3.6 Table 17b |
| RouterRule | `deadlineMs` (4), `objective` (least energy among those meeting the deadline) | ms | D3.6 §7 |
| Decision (derived) | `chosen`, `meetsDeadline`, `deadlineMissed` | — | browser |
| SilStudy | `ratePerS` (700), `limitMs` (4); rows: `scenario`, `p99Ms`, `overLimitPercent`, `energyNj`, `split{fpga, cpu}` | requests/s, ms, %, nJ | D3.6 Table 17c |
| EngineResult | `id`, `kind`, `name`, `singleUs`, `throughputM`, `powerW`, `energyNj`, `evidence` | µs, M/s, W, nJ | D3.6 Table 16 |
| RatioRow | `comparison`, `latency`, `throughput`, `reading` | × | D3.6 Table 17 |
| IopsPoint | `n`, `device`, `iopsM` | M IOPS | D3.6 Table 17b, §6.3 |
| BatchFigures | `iopsPerWattK{batch}{device}`, `callEnergy1000{device}` | Kio/s/W, mJ | D3.6 §6.3 |
| SavingRow | `id`, `kind`, `name`, `energyNj`, `saving`, `perJouleM`, `ppwGain`, `evidence` | nJ, %, M/J, × | D3.6 Table 18 |
| DesignTable | `id` (t11, t13, t14, t15), `title`, `head`, `rows`, `evidence` | mixed | D3.6 Tables 11, 13–15 |
| PlacementRule | `workload`, `eligible`, `target`, `kind`, `why`, `evidence` | — | D3.6 Table 28 |
| Dataset (RD-FAXID) | `rows` 20,468, `features` 112, `legit` 15,030, `fraud` 5,438, `trees` 200, `paperTestRows` 4914 | count | D3.6 / paper |
| QualityRow | `side` (d36, paper), `device`, values (accuracy, precision, recall, F1, Cohen kappa), `evidence`, `source` | %, — | D3.6 Table 17d–e; paper Tables 2, 4 |
| RdfaxidRun | `n` (1, 100, 1000, 10,000), `latencyMs`, `energyUj`, `iopsM` | ms, µJ, M/s | D3.6 Table 17e |

Model data in D3.6 Table 11: ULB/MLG credit card transactions, 284,807 rows, 492 fraud cases, 30 features,
time-ordered 70%/30%; XGBoost 100 trees, depth 5, learning rate 0.1; floating-point AP 0.6642; FPGA format 16/6
fixed point; post-route: LUT, FF, BRAM, DSP, initiation interval, 0.52 µs latency, 2.76 W.

### 15.3 AutoRouter — `router.html`

A single recorded physical run by the partner (11 requests; Intel Core 7 240H, RTX 5060 Laptop, KV260). Energy
was not measured.

**EvidenceClass (this page):** measured_run, measured_profile, prediction, logical, measured_startup, parity,
config, not_measured.

| Class | Attributes | Type / unit |
|---|---|---|
| RouterRun | `source`, `kind` (recorded), `utcStart`, `utcEnd`, `sourceSha256{file}` | string, UTC |
| Platform | `cpu/gpu/fpga.name`, `detail`, `powerCondition`, `timingBoundary` | string |
| Model | `key` (transformer_five_token, xgboost112), `label`, `threshold` (0.93 / 0.5), `sha256` | string, float |
| Policy | `weights.latency` 0.8, `weights.queue` 0.2, `weights.energy` 0, `revision`, `ranking`, `deadlineQuantile`, `energyUsed`, `energyReason` | float, string, bool |
| Validation | `status`, `allDeadlinesGuaranteed`, `energyOptimization`, `fpgaInputMode`, `completedDeadlineMisses` … (not shown) | string, bool, int |
| Worker | `target`, `initializationMs`, `excludedFromRequestLatency`, `warmup[]{model, batch, calls, quality}` | ms |
| Profile | `model`, `target`, `runtime` (e.g. "ONNX Runtime 1.30.0 CUDA EP"), `batch` (1, 125, 1500), `runs`, `warmup`, `medianMs`, `p99Ms`, `qualityAfter.decisionMismatches`, `energyJ` (always empty) | int, ms, J |
| Request | `order`, `id`, `model`, `batch`, `deadlineMs` (4 / 8), `status` (completed / rejected), `target`, `reason`, `arrivalMs`, `decisionMs`, `enqueuedMs`, `predictedFinishMs`, `observedRequestMs`, `observedDeadlineMissed`, `quality.maxProbabilityDifference`, `quality.decisionMismatches`, `energyJ` (always empty) | ms, bool |
| Candidate | `target`, `excludedReason` (disabled, no_exact_batch_profile), `waitMs`, `medianMs`, `p99Ms`, `predictedFinishMs`, `feasible`, `score`, `queueUtilisation` | ms, bool |
| Attempt | `target`, `startedMs`, `finishedMs`, `executionMs`, `status` | ms |
| Event | `event` (worker_ready, request_received, decision, enqueued, execution_started, request_completed, request_rejected, administrative_disable, administrative_enable), `tMs`, `requestId`, `target`, `evidence`, `status`, `queueDepth` | ms |

Relations: Request `uses` Model, `hasCandidate` (each target), `assignedTo` target; Attempt `executedOn` target;
Profile (Model × target × batch) feeds the Candidate prediction; Event `refersTo` Request and target. The CPU / GPU
disable events are logical, not hardware failures.

### 15.4 Transformer — `transformer.html`

Two separate D3.6 experiments; no common axis.

**(a) KV260: INT8 Transformer and XGBoost-200 (D3.6 Table 17f, Figure 14g–i):**

| Attribute | Transformer | XGBoost-200 | Unit | Evidence |
|---|---|---|---|---|
| Model structure | 112 features = 16 tokens × 7, embedding 32, 1 encoder layer, 4 heads, FF 128, INT8 | 200 trees | — | text |
| Accuracy | 93.11 | 93.44 | % | cpp_sim |
| Latency (one call) | 39.2 | 1.24 | µs | rtl_sim |
| Throughput (pipeline) | 98,000 | 810,000 | /s | rtl_sim |
| Power (whole chip) | 3.64 | 2.81 | W | post_route |
| Energy / prediction | 37 | 3.5 | µJ | post_route |
| Single-transaction energy (with the C driver) | 186 | 38 | µJ | post_route_driver |
| LUT / DSP / BRAM | 77,370 (66%) / 174 / 44 | 40,741 (35%) / 0 / 2 | count | post_route |

DeviceCapacity (K26 SOM, AMD DS987 datasheet): LUT 117,120, DSP 1248, BRAM 144. Ratios: Transformer ≈30×
slower, ≈10× more energy. There is no Transformer result for Alveo U50.

**(b) Five-token ONNX Transformer, CPU / GPU (D3.6 Tables 23–27):**

| Class | Attributes | Unit |
|---|---|---|
| Model | 5 tokens, dimension 32, 4 heads, 2 layers, FF 64, dropout 0.1, threshold 0.93 | — |
| Token | merchant category, foreign transaction, location mismatch, device trust score, last 24 h velocity | — |
| Platform (Table 26) | operating system, WSL2 Ubuntu 22.04, Intel Core 7 240H, 32 GB, RTX 5060 Laptop, PyTorch 2.14.0+cu130, ONNX 1.22.0, ORT 1.30.0, test size 1500 | — |
| TestResult (Table 24) | `accuracy` 0.9760, `precision` 0.3158, `recall` 0.5455, `f1` 0.4000, `rocAuc` 0.9783, `averagePrecision` 0.4125 | — |
| Runtime (Table 27) | `id` (pt_cpu, onnx_cpu, pt_gpu, onnx_gpu), `kind`, `name`, `singleUs`, `p99Us`, `batchMs` (for 1500), `throughput`, `fileKb`, `energyUj` (not measured) | µs, ms, /s, KB |

### 15.5 Run:ai GPU sharing — `runai.html`

Offline simulation (`optimization/gpu_share.py`); synthetic data; no measurement. GPU hall: 32 servers, 4 racks
(G1–G4), 4 GPUs per server.

| Class | Attributes | Unit | Evidence |
|---|---|---|---|
| Node | `name` (G1-U01 …), `rack`, `u` | U | inventory |
| ServerSpec | `model` (SYS-740GP-TNRT, 4× A100), `gpu` (NVIDIA A100 80GB PCIe), `hostW` 150, `gpuIdleW` 50, `gpuMaxW` 300, `idleW` 350, `standbyW` 21 | W | inventory (model and GPU) / assumed (power values) |
| Mode | `key` A–E, `label` (Exclusive spread, Exclusive packed, Shared first fit, Shared XGBoost, Shared spread), `shared` | — | — |
| PowerCurveRun | `key` (concave, linear), `gamma` (0.7 / 1.0), `nodeModelRmseW` (9.0 / 7.46) | —, W | assumed / synthetic |
| DemandTest | `demandGpu` (8, 16, 32, 48, 64 / 128), `ref` (rule A, old cooling 18 °C, no parking), `modes{A–E}{nopark, park}` | GPU | assumed |
| Job | `fraction` (0.25 / 0.5 / 1.0; probability 0.4 / 0.3 / 0.3) | GPU | synthetic |
| Outcome | `placement[[job, server, GPU]]`, `util[server][GPU]`, `off[]`, `nodeW[]`, `serverW`, `fixedW` (250 W switch per rack), `plantW`, `totalW`, `tSup`, `maxGpuC`, `nodesOn`, `gpusBusy`, `vsRefPct` | W, °C, count, % | simulation |
| Study assumptions | GPU limit 85 °C, margin 3 °C, supply range, old setting (18 °C, GPU 65 °C) | °C | assumed |

XGBoost node power model (rule D only): features — the server's total GPU utilisation (0–4), number of active GPUs,
inlet temperature (18–36 °C); target — server power (W). 4000 samples, 80%/20%, depth 4, eta 0.1, 200 rounds.

Relations: Job `assignedTo` (Node, GPU) with a fraction; Node `inRack` G1–G4; Outcome `belongsTo` DemandTest × Mode
× park × power curve; rule D `uses` the XGBoost model.

v0.2 counterparts:
- Job → `BatchJob` + `GpuAssignment` (fraction).
- Node → simulated `Device` + `Mounting`.
- The 32 servers are a GPU `ComputePool`.
- Energy and carbon per job can be derived from the power per server (`nodeW`) and the allocation fraction.

### 15.6 Common concepts on the AI side

- **Model types:** XGBoost (cooling power / temperature models; the 30-feature ULB model; the 112-feature
  XGBoost-200 and the 150-tree XGBoost-112; the GPU node power model), INT8 Transformer (KV260), five-token ONNX /
  PyTorch Transformer.
- **Compute targets:** Ryzen 9 7940HS, RTX 4070 Laptop, KV260 (D3.6); Intel Core 7 240H, RTX 5060 Laptop, KV260
  (station, AutoRouter, Transformer b); Alveo U50 / U200 / U250 / U280 (paper only); A100 80GB (simulation);
  the room's CPU servers (simulation).
- **Datasets:** ULB/MLG credit card (D3.6 Table 11), bank fraud dataset with 112 features (RD-FAXID,
  D3.6 Table 17d–e; the page text states that Transformer (a) and the station model use the same data, not verified
  in the document), 1500-transaction test set (Transformer b; its name is not in the document), synthetic training data (cooling,
  GPU sharing).

---

## 16. Values produced but not shown in the IDT

They do not need to be added to the ontology; listed only for awareness:

- Room: `rhi`, `heatKw`, `coolingCapacityKw`, `coolingRemovedKw`, `supplyTemp`.
- Cooling unit: live `capacityKw`, `setpointCelsius`, `minAirflow`.
- Rack: rear air temperature (per U).
- Site: CUE, instantaneous PV power, the other D3.2 ratios (ERF, IRF, HUE, SHE, PES, CEF, PPW, APCren). There is no heat
  recovery at this site.
- Partner twin: `cost`, `pFlops`, `jobsCompleted`, `cduLossKw`, `cduSupplyTemp`, `cduPumpKw`.
- Cooling study: `cop`, `freeFraction`, `supplyRatio`, power components per server, the basic model's RMSE.
- Job Placement: `priceUsd`. AutoRouter: `validation`, `worker`, `score`, `queueUtilisation`.

## 17. Open points

Status updated for v0.2. "Resolved" means the schema side is resolved; where work remains on the data side,
it is stated separately.

1. **Two PUE definitions:** the instantaneous PUE in the bar is calculated in the browser by dividing by Σ rack power;
   the recording rule `dc:pue:ratio` divides by the IT power series. In the model both come from the same source; in the ontology a single `pue`
   definition with an "instantaneous / 24 h" time base is enough.
   — **Resolved:** A single `PowerUsageEffectiveness` property and a time window are used (schema specification §6.7).
2. **The 24 h KPIs** cover a window shorter than 24 hours after the simulator restarts (the meters reset).
   — **Resolved in the schema:** The actual window is held in the observation's time interval, and the meter reset time in the
   `counterResetTime` field (schema specification §16.2).
   — **Remaining work on the data side:** The simulator needs to record its reset time (§19).
3. **Unit of annual CO₂:** the code calculates MWh × kg/kWh; this is numerically equal to tonnes.
   — **Resolved:** Unit tonne (unit:TONNE).
4. **Source table attribution:** the cooling page text says "D4.4 Table 5" for the leakage current coefficient, while the source file
   identifies the fan experiment as "Table 2". Which one is correct must be verified from the document.
   — **Open.** The value's `sourceLocator` field depends on this.
5. **Documents not in the repository:** the ETKB 0.474 factor, D3.4 Table 3 / 5 and the D3.6 tables are referred to by name in the code;
   the documents themselves are not in the repository but in a team member's local folder.
   — **Partly resolved:** The documents are now referred to by the identifiers in §18 (`doc:d34`, `doc:d36` …); no file paths
   are written into the ontology. D3.4 and D3.6 (V1.8) are in the project folder (IDT4GDC). A shared location for the other documents
   must be decided.
6. **The inventory source is determined at run time:** NetBox if NetBox is reachable, otherwise the configuration file.
   The values are the same; `inventorySource` says which one it is.
   — **Resolved:** In v0.2 this information is written with PROV as the software agent (NetBox or configuration) the value
   came from.

## 18. Provenance targets — documents

Documents are not classes in the ontology; they are the `wasDerivedFrom` target of values.

| Identifier | Document | Which values |
|---|---|---|
| `d32` | iDT4GDC D3.2 | REF and CO₂ reduction definitions |
| `d34` | iDT4GDC D3.4 §3 Table 3, Table 5 | Renewables engine inputs and reference results |
| `d36` | iDT4GDC D3.6 V1.8 (Tables 11, 13–18, 17a–f, 23–28; §6.3, §7, §10) | Job Placement and Transformer pages |
| `rdfaxid` | RD-FAXID paper, ACM TRETS 17(4), 2024 | Quality and latency comparison, U50 values |
| `ds987` | AMD Kria K26 SOM datasheet (DS987) | KV260 resource capacity |
| `alveo-u50-ds` | AMD Alveo U50 datasheet | The card's maximum power of 75 W |
| `ecoqube-d44`, `ecoqube-d45` | ECO-Qube D4.4 (Tables 2, 14–29), D4.5 (Table 5) | Source tables of the cooling study |
| `xgb-package` | XGBoost simulation package README §6.1 | Package results |
| `room-2022` | Bitnet room paper (2022) | Cooling unit model and airflow, WS1 / WS2 load scenarios |
| `etkb-2022` | ETKB 2022 electricity consumption emission factor | 0.474 kg CO₂/kWh |
| `fpga-package` | The FPGA team's recorded package | Station results |
| `router-run` | iDT4GDC automatic router v1, verified run | AutoRouter data |
| `assumptions` | `config/assumptions.yaml` / `docs/varsayimlar.md` | All "assumed" values |

v0.2 notes:
- Each document has fields for version, publication date and publishing organisation. At present the version is known only for `d36`
  (V1.8); the others must be completed (§19).
- The value's location in the document ("Table 17b", "§6.3") is written per value in the `sourceLocator` field.
- These identifiers are defined in `ontology/idt-vocab.ttl` with the `doc:` prefix.

---

## 19. Data the v0.2 schema expects but that is not in the inventory

Space was reserved for these data in the schema specification v0.2. However, by the inventory's rule (data not here does not enter the
ontology as individuals), they are not instantiated until they are collected. As they are collected, they should be added to the relevant inventory section and
removed from this list. The § numbers in the "Place in the schema" column refer to the schema specification; those in the "Status" column refer to this document.

| Data | Place in the schema | Where it can be collected from | Status |
|---|---|---|---|
| Site time zone | `Site.timeZone` (§16.8) | Configuration; site location | Default "Europe/Istanbul"; must be verified |
| Real location (latitude, longitude, city) | `Site.latitude/longitude/city` | Configuration | 41 / 29 is the renewables engine's assumption (§12.1); whether it is the real site location must be verified |
| Serial number, asset tag | `Equipment.serialNumber`, `assetTag` (§16.6) | NetBox (if the `serial`, `asset_tag` fields are used) | None |
| Installation and decommissioning date | `Equipment.installDate`, `decommissionDate` | NetBox or asset register | None |
| Firmware versions (other than BMC) | `Equipment.firmwareRevision` | BMC / Redfish inventory | Present for BMC only (§9.1) |
| UPS → panel → power feed connection | `feeds` chain (§5.3) | Room single-line diagram | None; not assumed |
| Whether paths A and B are connected to the same UPS | `FailureDomain` (§16.3) | Room single-line diagram | None |
| Cable types (Alveo server ↔ notebook ↔ KV260) | `Cabling.connectionKind` (§16.7) | FPGA team | Only the route is present (§5.1 `cable_route`) |
| Network interfaces (port count, speed, medium) | `NetworkInterface`, `networkPortCount` (§16.7) | `networkDescription` text, NetBox interfaces | Partial (text only) |
| Network segment, IP plan | Outside the ontology (mapping / CMDB) | NetBox IPAM | Will not be included in the ontology |
| Latency and availability of the partner connection | `NetworkLatency`, `ConnectionAvailability` | `/api/idt/locations` polls | None |
| User or project that submitted the job; exit status | `Account`, `submittedBy`, `exitStatus` (§16.5) | Partner scheduler | None; awaiting a decision on whether to show it in the IDT |
| Job submission time, queue wait time | `submitTime`, `queueWaitTime` (§16.5) | Partner MQTT `jobs/<id>`; Run:ai simulation | Partial (AutoRouter has ms values relative to the run) |
| Meter reset time | `counterResetTime` (§16.2) | Simulator start time | None; the simulator needs to record it |
| Frequency, power quality (THD) | Reserved name (§16.10) | PDU / UPS measurement | None |
| Full list of Prometheus metric names | Mapping table (schema specification §11) | Codebase, ipmi_exporter configuration | None; needed for the mapping table |
| Document versions and dates | `SourceDocument.documentVersion`, `dcterms:issued` | The documents themselves | Present for D3.6 (V1.8) only |
| Physical existence of the PV system and the storage battery | `realizationKind` (physical / hypothetical) | Site information | Hypothetical for now; must be verified |
