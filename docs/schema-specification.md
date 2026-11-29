# IDT ontology — schema specification (v0.2)

This document is the specification of the ontology schema built on `data-inventory.md` (hereafter the **inventory**).
It does not replace the inventory. The inventory answers the question "what data exists"; this specification answers
"which class, relation and attribute express that data".

**The core rule is kept:** Every class, relation and attribute in the specification rests on a row of the inventory; its
data basis is given in the "Source §" column. A few concepts that the inventory does not name explicitly, but which the
inventory's data makes necessary (e.g. rack row, alert rule, organisations), are marked **(new)** and the row they rest
on is shown.

**Version:** v0.2. Additions from the comparison with other data centre ontologies are in §16 (Mapped,
WattSchema, devops-infra, Unified ODA).

**Status:** Draft. All standard alignments (Brick, SOSA, QUDT, PROV-O, ML-Schema) are **candidates**;
their IRIs must be verified against the versions to be used (§14).

---

## 0. Main changes relative to the inventory

| # | In the inventory | In the specification | Reason |
|---|---|---|---|
| 1 | Telemetry is listed as rack and device attributes (§6.2, §7.3, §8) | All of it is `Observation` + an **observable property catalogue** (§6) | The inventory's own §1 rule |
| 2 | Three separate evidence lists (§1, §15.2, §15.3) and values not in any list | A single SKOS concept scheme, with a mapping from the old codes (§3.1) | Consistency |
| 3 | Values with units are plain numbers | Every value with a unit is a `qudt:QuantityValue` node; evidence kind and provenance sit on this node (§2.2) | So that unit and provenance can be carried per value |
| 4 | D3.6 table structures made into classes (RatioRow, DesignTable, IopsPoint …) | `PerformanceMeasurement` and `ModelEvaluation` observations; derived tables are not stored (§8) | Document structure is not a domain class |
| 5 | Several classes for the same concept (ComputeTarget / Target / Platform / Runtime / Worker …) | `ComputePlatform` → `Processor` → `ExecutionConfiguration` (§8.2) | De-duplication |
| 6 | Foreign keys as strings (`roomId`, `pdu`, `rack`, `target`, `cdu`) | Object relations (§5) | So that the graph can be queried |
| 7 | Multi-party relations as plain relations (`mountedIn (+uPosition)`, `assignedTo (+fraction)`, `hasPlacement → (x,y,z)`) | `Mounting`, `Placement`, `GpuAssignment` intermediate classes (§2.3) | n-ary relation pattern |
| 8 | No agents or activities | `Organization`, `SoftwareAgent`, `SimulationRun`, `RecordedRun` (§4.7) | To be able to apply PROV-O properly |
| 9 | No distinction between real / simulated / hypothetical entities | `realizationKind` and `representsReal` (§2.4) | GPU hall, the cooling study's copy room, PV system |
| 10 | Engine and KPI inputs in a single "input" class | Distributed to the entities they belong to: PV system, battery, grid, emission factor, reference facility (§9) | A value is an attribute of the thing it belongs to |
| 11 | (v0.2) No timeseries identity, meter, redundancy, pool, job energy, network or time zone | `TimeseriesPoint`, `EnergyMeter`, `PowerPath` / `RedundancyGroup` / `FailureDomain`, `ComputePool`, `WorkloadAllocation` + energy per job, `NetworkInterface`, OWL-Time (§16) | Comparison with other ontologies |

---

## 1. Competency questions

The ontology must be able to answer these questions. Every question it cannot answer is a gap; every element that
serves no question is a candidate for removal.

| No | Question | Inventory § |
|---|---|---|
| CQ1 | In which rack, at which U, in which room and at which site is a device? | 6, 7 |
| CQ2 | Which power feed and PDU are the devices in K3 whose inlet temperature exceeds the alert threshold connected to? | 6.3, 7.3, 10 |
| CQ3 | What percentage of its capacity is a power feed's load; is the device's PSU redundancy met? | 6.3, 9.1 |
| CQ4 | What is the site's PUE at a given moment, on which time base and with which evidence? | 11 |
| CQ5 | Is a value measured, modelled or assumed; which document and table does it rest on? | 1, 18 |
| CQ6 | Which racks does a cooling unit serve, and what is its utilisation? | 8 |
| CQ7 | Which component does a BMC sensor monitor, what are its thresholds, and what are its latest state changes? | 9 |
| CQ8 | Which rule produced an alert, from which observation and in which window? | 10 |
| CQ9 | In which renewable scenario is annual CO₂ lowest; with which inputs and which emission factor? | 12 |
| CQ10 | Which algorithm is a model based on, which dataset was it trained on, and what accuracy does it give on which platform? | 14, 15 |
| CQ11 | Among the targets that meet the 4 ms deadline, which has the lowest energy (D3.6)? | 15.2 |
| CQ12 | In an AutoRouter run, why did a request go to that target; what were the candidates and the reasons for exclusion? | 15.3 |
| CQ13 | What is the measurement boundary of an energy or power value (whole chip, K26 module, NVML)? | 14, 15.4 |
| CQ14 | Which entity in the real room is an entity in a study a copy of? | 15.1, 15.5 |
| CQ15 | When did a partner location's latest valid data arrive; which racks and devices were reported? | 13 |
| CQ16 | If power path A fails, which devices lose power? (v0.2, §16.3) | 3, 6.3 |
| CQ17 | What is a job's share of energy and carbon; with which emission factor was it calculated? (v0.2, §16.5) | 13.3, 15.5 |
| CQ18 | In which store, and at which sampling interval, is K1's top inlet temperature series kept? (v0.2, §16.1) | 6.2, 9 |
| CQ19 | From which meters, and with which window after the last meter reset, was the 24 h PUE calculated? (v0.2, §16.2) | 11, 17 |
| CQ20 | How many nodes in a compute pool are busy right now? (v0.2, §16.4) | 13.3, 15.5 |

---

## 2. Modelling patterns

### 2.1 Namespaces and naming

| Prefix | IRI (proposed) | Content |
|---|---|---|
| `idt:` | `https://w3id.org/idt4gdc/ontology#` | Classes and properties (schema) |
| `idtv:` | `https://w3id.org/idt4gdc/vocab/` | SKOS concept schemes (evidence kind, status, role …) |
| `idtd:` | `https://w3id.org/idt4gdc/data/` | Instances (generated from data) |
| `doc:` | `https://w3id.org/idt4gdc/doc/` | Documents that are provenance targets (§10) |
| `sosa:`, `ssn:` | `http://www.w3.org/ns/sosa/`, `http://www.w3.org/ns/ssn/` | Observation |
| `qudt:`, `unit:`, `qk:` | `http://qudt.org/schema/qudt/`, `http://qudt.org/vocab/unit/`, `http://qudt.org/vocab/quantitykind/` | Quantity and unit |
| `prov:` | `http://www.w3.org/ns/prov#` | Provenance |
| `brick:` | `https://brickschema.org/schema/Brick#` | Building, space, equipment |
| `mls:` | `http://www.w3.org/ns/mls#` | Machine learning |
| `skos:`, `dcterms:` | standard | Vocabulary, document metadata |

The `w3id.org` address requires registration; the persistent namespace is a team decision (§14).

**Naming rules:**
- Classes `PascalCase`, properties `lowerCamelCase`, SKOS concepts `idtv:<scheme>/<code>`.
- Every element has an `rdfs:label` in both `@tr` and `@en`; it also carries a `skos:definition`. Formulas are also
  written in `skos:definition` or `rdfs:comment`; the ontology does not compute formulas.
- Units, statistics, phases, heights or indices are not written into attribute names. These are qualifiers of the observation.
  Example: `InletAirTemperature` + `heightLevel = top` instead of `inletTempTop`; FOI `Gpu` instead of `gpu<i>Power`;
  `Latency` + `statistic = p99` instead of `p99Ms`.
- Instance IRI pattern: `idtd:idt-bitnet/rack/K1`, `idtd:idt-bitnet/device/K4-U25`,
  `idtd:idt-bitnet/device/K4-U25/component/CPU1`. Even where the device name is unique only within the rack, the IRI is
  unique at site level.

### 2.2 Values with units and provenance per value

Every value that has a unit is a `qudt:QuantityValue` node:

- `qudt:numericValue` (xsd:decimal or xsd:double),
- `qudt:unit` (mandatory),
- `idt:evidenceKind` (mandatory, §3.1),
- `prov:wasDerivedFrom` (mandatory if the evidence kind is reference or assumed) and `idt:sourceLocator`
  (e.g. `"Table 17b"`).

Inventory values without units (name, U position, counts, status) are plain literals or SKOS concepts. Their evidence kind
is **inventory** by default.

Temperature **differences** (ΔT, margin, approach) are held with `unit:K`, absolute temperatures with `unit:DEG_C`.

### 2.3 n-ary relations (intermediate classes)

| Intermediate class | Connects | Values carried | Counterpart in the inventory |
|---|---|---|---|
| `Mounting` | Device → Rack or BladeEnclosure | `uPosition`, `bay` | `mountedIn (+uPosition, uHeight)`, `inBay` |
| `Placement` | Rack / CoolingUnit / BuildingElement → position | `x`, `y`, `z` (m), `yaw` (°) | `hasPlacement → (x, y, z, yaw)` |
| `GpuAssignment` | BatchJob → Gpu | `gpuFraction` | `assignedTo (+ GPU fraction)` |
| `ServerSetting` | CoolingSetting → Device | `fanDuty` | `servers.duty[]` |
| `RoutingCandidate` | InferenceRequest → ExecutionConfiguration | wait, prediction, eligibility, score | `Candidate` |
| `ScenarioOutcome` | SimulationRun × one or more Scenario | outcome values | `belongsTo Outcome → DemandTest × Mode × park × curve` |

`uHeight` is an attribute of the device type, not of the mounting (`DeviceType.uHeight`); it is not repeated on the mounting.

### 2.4 Real, simulated, hypothetical and partner entities

- `idt:realizationKind` (SKOS, `idtv:realization/`): `physical` (the Bitnet room, its racks and devices),
  `simulated` (the cooling study's copy room, the Run:ai GPU hall, the MQTT partner twin), `hypothetical`
  (reference facility, the assumed PV system and battery; to be verified in §14), `partner` (the REST partner site).
  It sits on Site and Equipment; if there is no value, `physical` is assumed.
- `idt:representsReal` (simulated → real): `K1` in the cooling study is a copy of the real `K1`.
  `owl:sameAs` is **not used**, because the copy's attributes differ (e.g. scaled power).
- `Site.dataSourceMode` (`sourceKind` in the inventory: simulated / replay / hybrid / partner) is the way the data is
  fed; it must not be confused with `realizationKind`.

### 2.5 Telemetry (SOSA)

Every `idt:Observation` (⊑ `sosa:Observation`) carries the following:

| Property | Cardinality | Description |
|---|---|---|
| `sosa:hasFeatureOfInterest` | 1 | Site, Room, Rack, Device, Component, CoolingUnit, Cdu, PowerFeed, ExecutionConfiguration … |
| `sosa:observedProperty` | 1 | An `idt:ObservableProperty` from the catalogue in §6 |
| `sosa:hasResult` | 1 | `qudt:QuantityValue` or a SKOS concept (for state observations) |
| `sosa:resultTime` | 1 | xsd:dateTime (in place of the inventory's `float s (unix)` fields) |
| `sosa:phenomenonTime` | 0..1 | Window or interval (24 h KPI, 10 min DCMI) |
| `sosa:madeBySensor` **or** `sosa:usedProcedure` | exactly one | Real or virtual BMC sensor, or modelling procedure (§4.5) |
| `idt:evidenceKind` | 1 | §3.1 |
| Qualifiers | 0..* | `idt:heightLevel`, `idt:phase`, `idt:statistic`, `idt:aggregation`, `idt:timeWindow` (xsd:duration), `idt:batchSize`, `idt:measurementBoundary` |

**v0.2 note:** Observations can be linked to a persistent measurement channel (`TimeseriesPoint`) with `fromPoint`. In that
case most of the fields above are taken from the point (§16.1).

**Implementation note:** Time series stay in Prometheus. The ontology defines the meaning of an observation; rather than
exporting every measurement to RDF, a virtual graph (e.g. OBDA) via the mapping table (§11), or snapshots only, is
recommended.

---

## 3. Controlled vocabularies (SKOS)

### 3.1 Evidence kind — `idtv:evidence/` (single scheme)

v0.2 addition: The `idt:EvidenceKind` class names the concepts of this scheme (a subclass of `skos:Concept`; defined as
"a concept with `skos:inScheme idtv:evidence`"). The range of the `idt:evidenceKind` relation is this class. This is not a
class tree; it only names the value list as the target of the relation.

| Top concept | Narrower concepts (`skos:narrower`) | Counterparts in the inventory |
|---|---|---|
| `Measured` (measured) | `MeasuredRun`, `MeasuredProfile`, `MeasuredStartup` | measured; measured; measured_run; measured_profile; measured_startup |
| `PartnerReported` (live from partner) | — | partner (live) |
| `Modelled` (modelled) | `Simulation`, `RtlSimulation`, `CppSimulation`, `SoftwareInTheLoop`, `PostRoute`, `PostRouteDriver`, `Prediction` | modelled; rtl_sim; cpp_sim; sil; post_route; post_route_driver; prediction |
| `Derived` (derived) | `Parity` (meaning to be verified) | derived; derived; parity |
| `Assumed` (assumed) | — | assumed |
| `Reference` (reference) | `Literature`, `Datasheet`, `DocumentText` | reference; literature; datasheet; text |
| `Inventory` (inventory) | — | inventory |
| `Design` (design / configuration) | `Configuration` | design; config |
| `ControlState` (control state) | `Logical` | "control state" (§8); logical (§15.3) |
| `NotMeasured` | — | not_measured; `energyJ` "always empty"; `energyUj` "not measured" |

Uses in the inventory to be corrected:
- "provenance" is not an evidence kind. The `inventorySource`, `source` and `hardwareSource` fields become PROV relations.
- Compound values such as "inventory + assumed" are not used; they are split per value. Example: the existence of the
  rack is `Inventory`, its contents `Assumed`.
- `NotMeasured` is not a valued result. No observation is produced; if needed, the fact that it was not measured is noted
  with `idt:measurementStatus`.

### 3.2 Other concept schemes

| Scheme | Values | Inventory § |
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
| `heightLevel` | top (1.75 m), middle (1.0 m), bottom (0.3 m) | 6.2 |
| `phase` | L1 (A), L2 (B), L3 (C) | 6.2 |
| `statistic` | single, mean, median, p95, p99, min, max, current | 9.1, 14, 15 |
| `aggregation` | min-over-window, count-over-window, energy-ratio, sum, mean | 10, 11 |
| `measurementBoundary` | whole-chip, k26-module (INA260), gpu-board (NVML), host, not-measured | 14, 15.4 |
| `processorKind` | cpu, gpu, fpga | 15.2 |
| `realization` | physical, simulated, hypothetical, partner | (new, §2.4) |
| `dataSourceMode` | simulated, replay, hybrid, partner | 4 |
| `buildingElementKind` | wall, floor_tile, slab, window, door, containment_door, containment_roof, cable_tray, cable_route, panel_stand, wall_panel, desk | 5.1 (active equipment removed, §4.2) |
| `shiftRecommendation` | run_now, defer, no_shift | 12.3 |
| `connectionProtocol` / `connectionStatus` | rest, mqtt / disconnected, ok, error | 13.1 |
| `requestStatus` | completed, rejected | 15.3 |
| `candidateExclusion` | disabled, no_exact_batch_profile | 15.3 |
| `routerEventType` | worker_ready, request_received, decision, enqueued, execution_started, request_completed, request_rejected, administrative_disable, administrative_enable | 15.3 |
| `routingObjective` | min-energy-within-deadline, weighted-latency-queue | 15.2, 15.3 |
| `callPath` | c, pynq, pynq_dma | 15.2 |
| `artifactFormat` | fpga-bitstream, fixed-point-16-6, int8, onnx, pytorch | 14, 15 |

---

## 4. Class hierarchy

Columns: **Class** · **Superclass** · **Alignment candidate** · **Source §** · **Note**.

### 4.1 Space

| Class | Super | Alignment | § | Note |
|---|---|---|---|---|
| `Site` | — | `brick:Site` | 0, 4 | `realizationKind`, `dataSourceMode` |
| `Building` | — | `brick:Building` | 5.1 | |
| `Room` | — | `brick:Room` | 5.2 | |
| `Aisle` (new) | — | `brick:Space` | 5.1 ("hot aisle 1.0 m, contained"), 5.2 `containment` | Containment information moved from the room to the aisle |
| `WorkArea` | — | `brick:Space` | 2 (Office) | The area of the station desk; part of the Room |
| `RackRow` (new) | — | — | 6 ("K1, K2, cooling unit, K3, K4") | For row and adjacency queries |

### 4.2 Equipment

| Class | Super | Alignment | § | Note |
|---|---|---|---|---|
| `Equipment` | — | `brick:Equipment` | 2 | |
| `Rack` | Equipment | local (counterpart in Brick to be verified) | 6 | |
| `Device` | Equipment | local | 7 | IT device; the role is given via `DeviceType` with SKOS, no subclass is created |
| `BladeEnclosure` | Device | local | 7.1 | Subclass because of a structural difference |
| `Blade` | Device | local | 7.1 | |
| `Component` | Equipment | local | 2, 9.5 | |
| `Cpu`, `Gpu`, `MemoryModule`, `Fan`, `PowerSupplyUnit`, `Drive`, `AcceleratorCard` | Component | `brick:Fan` (for Fan) | 7.3, 9.5 | Per-GPU observations are now linked to the `Gpu` component |
| `Bmc` | Component | `sosa:Platform` | 9.1 | Hosts the sensors |
| `PowerFeed` | Equipment | `brick:Electrical_Equipment` | 6.3 | |
| `Pdu` | Equipment | `brick:Electrical_Equipment` | 6.3 | |
| `Ups` | Equipment | Brick UPS class (name to be verified) | 5.1 (`ups`) | Moved from BuildingElement |
| `UpsBattery` | Equipment | `brick:Battery` | 5.1 (`battery`) | Not to be confused with `StorageBattery` |
| `PowerPanel` | Equipment | `brick:Panelboard` (candidate) | 5.1 (`power_panel`) | |
| `Luminaire` | Equipment | Brick lighting class | 5.1 (`light`), 11 (lighting 1.5 kW) | |
| `FireSuppressionSystem` | Equipment | Brick fire safety class | 5.1 | |
| `CoolingUnit` | Equipment | `brick:HVAC_Equipment` (candidate: `brick:CRAC`) | 8 | |
| `Cdu` | Equipment | `brick:HVAC_Equipment` | 13.3 | |
| `DevelopmentEquipment` | Equipment | — | 2, 14 | |
| `Notebook`, `FpgaBoard` | DevelopmentEquipment | — | 14 | `notebook` and `fpga_board` removed from `BuildingElement.kind` |
| `BuildingElement` | — | Brick or BOT building element | 5.1 | Passive elements only; type is `buildingElementKind` |
| `DeviceType` | — | local (product model) | 7.2 | Device, component, card and cooling unit models; `Equipment hasType DeviceType` |

### 4.3 Energy and emissions

| Class | Super | Alignment | § | Note |
|---|---|---|---|---|
| `EnergySystem` | Equipment | — | 2 | |
| `PvSystem` | EnergySystem | Brick PV class (candidate) | 11, 12.1 | `realizationKind` is an open question (§14) |
| `StorageBattery` | EnergySystem | `brick:Battery` | 12.1 | Battery of scenario S3 |
| `GridConnection` | EnergySystem | — | 11 | |
| `EmissionFactor` (new) | — | `qudt:QuantityValue` + metadata | 11, 12.1 | 0.474 (ETKB 2022), 0.431 (D3.4), natural gas 0.202 as separate instances |

### 4.4 Observation, event and alert

| Class | Super | Alignment | § |
|---|---|---|---|
| `Observation` | — | `sosa:Observation` | 1, 6–13 |
| `ObservableProperty` | — | `sosa:ObservableProperty` | 6 (catalogue) |
| `BmcSensor` | — | `sosa:Sensor` | 9.2 |
| `ModellingProcedure` | — | `sosa:Procedure` | 6.2, 7.3, 8 (room thermal model, power model, Magnus etc.) |
| `StateChangeEvent` | — | `prov:Activity` (instantaneous) | 9.4 |
| `BmcEvent` | StateChangeEvent | — | 9.4 |
| `AlertRule` (new) | — | — | 10 (rule table) |
| `Alert` | — | `prov:Entity` | 10 |

### 4.5 Scenario, study and outcome

| Class | Super | Alignment | § | Note |
|---|---|---|---|---|
| `Scenario` | — | — | 12, 15 | |
| `LoadScenario` | Scenario | — | 12.1 (`loadMode`, reference pool), 15.1 (Test, WS1), 15.5 (DemandTest) | |
| `OperatingStrategy` | Scenario | — | 12.2 (S0–S3), 15.1 (baseline / xgboost / joint / optimum), 15.5 (Mode A–E, park) | |
| `ClimateScenario` | Scenario | — | 15.1 (Climate) | |
| `SimulationAssumptionSet` | Scenario | — | 15.5 (PowerCurveRun: concave / linear, gamma) | |
| `ReferenceFacility` | Site (`hypothetical`) | — | 11 (reference facility) | |
| `Study` | — | `mls:Study`, `prov:Activity` | 15 | |
| `CoolingStudy`, `GpuShareStudy`, `DeviceSelectionStudy`, `RenewableStudy` | Study | — | 15.1, 15.5, 15.2, 12 | |
| `SimulationRun` | — | `prov:Activity`, `mls:Run` | 12, 13.3 (`simId`), 15.1, 15.5 | |
| `RecordedRun` | — | `prov:Activity` | 14, 15.3 | FPGA package, AutoRouter run |
| `RouterRun` | RecordedRun | — | 15.3 | |
| `ScenarioOutcome` | — | `prov:Entity` | 12.2, 15.1 (CoolingRun), 15.5 (Outcome) | |
| `CoolingSetting` | — | — | 3, 15.1 | `tSup` + fan ratio per server |

### 4.6 Artificial intelligence and computing

| Class | Super | Alignment | § | Replaces in the inventory |
|---|---|---|---|---|
| `Algorithm` (new) | — | `mls:Algorithm` | 15.6 | (XGBoost, Transformer instances) |
| `Task` | — | `mls:Task` | 14 (Application) | Application |
| `Model` | — | `mls:Model` | 14, 15 | Model (three separate definitions merged) |
| `ModelArtifact` (new) | — | `prov:Entity` | 14 (bitstream fraud112), 15.3 (`sha256`), 15.4 (`fileKb`) | The model's deployable file |
| `HyperParameterSetting` | — | `mls:HyperParameterSetting` | 14, 15 | trees, depth, learning rate … |
| `Dataset` | — | `mls:Dataset` | 15.2, 15.6 | Dataset |
| `Feature`, `FeatureGroup` | — | `mls:Feature` | 15.1 (`features_ext`), 15.4 (Token) | Token → FeatureGroup |
| `ModelEvaluation` | — | `mls:ModelEvaluation` | 14, 15 | QualityRow, TestResult, ModelMetrics, Validation (FPGA), Request.quality |
| `EvaluationMeasure` | — | `mls:EvaluationMeasure` | 14, 15 | accuracy, F1, RMSE … |
| `ComputePlatform` | Equipment | — | 14, 15.2–15.5 | Platform, Notebook (compute aspect), ServerSpec |
| `Processor` | Component | — | 15.2 | ComputeTarget |
| `Software` | — | `mls:Software`, `prov:SoftwareAgent` | 15.4 (Table 26) | PyTorch, ONNX Runtime, WSL2 Ubuntu |
| `CallScenario` | — | — | 15.2 | CallScenario |
| `ExecutionConfiguration` | — | — | 15.2–15.4 | Target, Runtime, Worker |
| `PerformanceMeasurement` | Observation | `sosa:Observation` | 14, 15 | Benchmark, BenchmarkRun, EnergyReading, Run, RdfaxidRun, EngineResult, IopsPoint, Profile, SilStudy, DesignTable (post-route) |
| `RoutingPolicy` | — | — | 15.2, 15.3 | RouterRule, Policy |
| `PlacementRule` | — | — | 15.2 (Table 28) | PlacementRule |
| `Workload` | — | — | 15 | |
| `InferenceRequest` | Workload | — | 15.3 | Request |
| `BatchJob` | Workload | — | 13.3 (`demoJobs`), 15.5 (Job) | Job |
| `ExecutionAttempt` | — | `prov:Activity` | 15.3 | Attempt |
| `RouterEvent` | StateChangeEvent | — | 15.3 | Event |

### 4.7 Agents and provenance

| Class | Super | Alignment | § | Examples |
|---|---|---|---|---|
| `Organization` (new) | — | `prov:Organization` | 0, 14, 18 | Bitnet, SmartDC, FPGA team, partner organisations, Manufacturer |
| `Manufacturer` | Organization | — | 7.2 | Dell, HPE, Supermicro, Fujitsu, AMD, NVIDIA, Intel, APC |
| `SoftwareAgent` | — | `prov:SoftwareAgent` | 4, 9 | IDT simulator, NetBox, AutoRouter v1, renewable engine |
| `SourceDocument` | — | `prov:Entity`, `dcterms:BibliographicResource` | 18 | d32, d34, d36 … |
| `PartnerConnection` | — | — | 13.1 | PartnerLocation (connection aspect) |

---

## 5. Object relations

Abbreviations: **F** functional (at most one value), **T** transitive, **S** symmetric, **inv** inverse relation.

### 5.1 Space and placement

| Relation | Domain → Range | Cardinality | Characteristics | Alignment | § |
|---|---|---|---|---|---|
| `hasPart` / `isPartOf` | Space → Space | 0..* | T, inv | `brick:hasPart` | 3 |
| `hasBuilding` | Site → Building | 0..* | ⊑ hasPart | | 3, 4 |
| `hasRoom` | Site → Room **and** Building → Room | 0..* | ⊑ hasPart | | 3 (Building link is new) |
| `hasAisle` | Room → Aisle | 0..* | ⊑ hasPart | | 5.1 |
| `hasWorkArea` | Room → WorkArea | 0..* | ⊑ hasPart | | 2 |
| `locatedIn` / `isLocationOf` | Equipment → Space | 0..1 | F, inv | `brick:hasLocation` | 3 |
| `hasMounting` | Device → Mounting | 0..1 | F | | 3, 7.1 |
| `mountedIn` | Device → Rack | 0..1 | chain: `hasMounting ∘ inRack` | | 3, 7.1 (v0.2 addition: direct predicate for the Device → Rack arrow on the diagram slide) |
| `inRack` | Mounting → Rack | 1 | F | | 3 |
| `inEnclosure` | Mounting → BladeEnclosure | 0..1 | F | | 3 (`inBay`) |
| `hasPlacement` | Equipment / BuildingElement → Placement | 0..1 | F | | 3, 6.1, 8 |
| `inRow` | Rack / CoolingUnit → RackRow | 0..1 | F | | 6 |
| `representsReal` | Equipment / Site → Equipment / Site | 0..1 | F | | 2.4 (new) |

Property chains: `hasMounting ∘ inRack ⊑ mountedIn` and `mountedIn ∘ locatedIn ⊑ locatedIn`. A device's rack and
room are not written separately; they are inferred (CQ1).

### 5.2 Structure and type

| Relation | Domain → Range | Cardinality | Characteristics | § |
|---|---|---|---|---|
| `hasType` | Equipment → DeviceType | 1 (Device), 0..1 (others) | F | 3 |
| `madeBy` | DeviceType → Manufacturer | 0..1 | F | 3 |
| `hasRole` | DeviceType → `idtv:deviceRole` | 0..1 | F | 3 (range is now a SKOS concept) |
| `hasComponent` | Device → Component | 0..* | ⊑ hasPart | 3 (`contains`) |
| `hasComponentType` | DeviceType → DeviceType | 0..* | | 7.2 (in place of the free-text `cpuModel`, `gpuModel`, `accelerator`, `bladeModel`) |
| `hasBmc` | Device → Bmc | 0..1 | F, ⊑ hasComponent | 3 |
| `cabledTo` | Equipment ↔ Equipment | 0..* | S | 3, 14 (the chain was split into two separate links) |

### 5.3 Power chain

| Relation | Domain → Range | Cardinality | Characteristics | Alignment | § |
|---|---|---|---|---|---|
| `feeds` / `isFedBy` | electrical equipment → electrical equipment | 0..* | inv | `brick:feeds` | 3 |
| `hasPowerFeed` | Rack → PowerFeed | 0..* (2 at Bitnet) | | | 3 |
| `installedIn` | Pdu → Rack | 1 | F | | 6.3 |

Chain: `Ups → PowerPanel → PowerFeed → Pdu → PowerSupplyUnit`. The inventory gives only the `PowerFeed → Pdu` and
`PSU → PowerFeed (single → A, dual → B)` links. The `Ups → PowerPanel → PowerFeed` step is **not explicit** in the
inventory and must be verified (§14). A PSU's feed is written as `Pdu feeds PowerSupplyUnit`; the A/B side is inferred
from the PDU.

### 5.4 Cooling

| Relation | Domain → Range | Cardinality | Alignment | § |
|---|---|---|---|---|
| `serves` | CoolingUnit → Room / Rack | 1..* | `brick:feeds` (air) | 3 |
| `servesRack` | Cdu → Rack | 0..* | | 13.3 (in place of Rack `cdu: int`) |
| `hasCdu` | Site → Cdu | 0..* | ⊑ hasPart | 3 |

### 5.5 Monitoring and alerts

| Relation | Domain → Range | Cardinality | Alignment | § |
|---|---|---|---|---|
| `hosts` | Bmc → BmcSensor | 0..* | `sosa:hosts` | 3 (`hasSensor`) |
| `monitorsComponent` | BmcSensor → Component / Device | 1 | | 3 (`monitors`) |
| `observes` | BmcSensor → ObservableProperty | 1 | `sosa:observes` | 9.2 |
| `madeBySensor` | Observation → BmcSensor | 0..1 | `sosa:madeBySensor` | 9 (new link) |
| `usedProcedure` | Observation → ModellingProcedure | 0..1 | `sosa:usedProcedure` | 6–8 |
| `onSensor` | BmcEvent → BmcSensor | 0..1 | | 9.4 (new link) |
| `onBmc` | BmcEvent → Bmc | 1 | | 9.4 (new link) |
| `triggeredByRule` | Alert → AlertRule | 1 | | 10 (new) |
| `raisedFor` | Alert → Equipment | 1 | | 3 |
| `basedOnObservation` | Alert → Observation | 0..* | `prov:wasDerivedFrom` | 10 (new) |
| `ruleProperty` | AlertRule → ObservableProperty | 1 | | 10 |

### 5.6 Energy and scenario

| Relation | Domain → Range | Cardinality | § |
|---|---|---|---|
| `hasEnergySystem` | Site → EnergySystem | 0..* | 2 (new link) |
| `usesEmissionFactor` | GridConnection / ScenarioOutcome / Observation → EmissionFactor | 0..1 | 11, 12 |
| `hasScenario` | Site → Scenario | 0..* | 3 |
| `comparedAgainst` | Site → ReferenceFacility | 0..1 | 11 (`co2Savings24h`) |
| `forScenario` | ScenarioOutcome → Scenario | 1..* | 3 (`belongsTo`) |
| `baselineScenario` | ScenarioOutcome → Scenario | 0..1 | 12.2 (relative to S0) |
| `prov:wasGeneratedBy` | ScenarioOutcome → SimulationRun | 1 | |
| `partOfStudy` | SimulationRun → Study | 0..1 | 15 |
| `proposedBy` | CoolingSetting → Model | 0..1 | 3 |
| `verifiedBy` | CoolingSetting → ModellingProcedure (physics model) | 0..1 | 3 (range class clarified) |
| `hasServerSetting` | CoolingSetting → ServerSetting | 0..* | 15.1 |

### 5.7 Artificial intelligence and computing

| Relation | Domain → Range | Cardinality | Alignment | § |
|---|---|---|---|---|
| `basedOnAlgorithm` | Model → Algorithm | 1 | (shortcut over the `mls:` chain) | 15.6 |
| `addressesTask` | Model → Task | 1..* | `mls:` | 14 |
| `trainedOn` | Model → Dataset | 0..* | `mls:hasInput` (training run) | 3 |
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

### 5.8 Provenance

| Relation | Domain → Range | Alignment |
|---|---|---|
| `prov:wasDerivedFrom` | QuantityValue / Observation / Entity → SourceDocument or another Entity | PROV-O |
| `idt:sourceLocator` (data attribute) | QuantityValue / Observation → xsd:string ("Table 17b", "§6.3") | |
| `prov:wasGeneratedBy` | Entity → Activity (SimulationRun, RecordedRun) | PROV-O |
| `prov:wasAttributedTo` | Entity → Organization | PROV-O |
| `prov:wasAssociatedWith` | Activity → Agent | PROV-O |
| `operatedBy` | Site → Organization | (new) |

---

## 6. Observable property catalogue

This catalogue replaces the tables in §5.2, §6.2, §6.3, §7.3, §8, §9, §11, §12.2–12.3 and §13 of the inventory.
Formulas are `skos:definition` notes. Units are QUDT candidates.

### 6.1 Rack (FOI: Rack), 5 s

| ObservableProperty | Unit | Qualifier | Evidence | Inventory name |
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
| `GpuThrottlingEventCount` | unit:NUM | aggregation = sum (cumulative) | Modelled | gpuThrottlingEventsTotal |

The rack `severity` value is not stored; it is the highest level among the open alerts for that rack (found by query).

For airflow, CFM (rack, device) and m³/s (cooling unit) are used side by side. Because the ontology carries the unit with
the value this causes no problem, but choosing a single unit for display is recommended.

### 6.2 Power feed (FOI: PowerFeed)

| ObservableProperty | Unit | Evidence | Inventory name |
|---|---|---|---|
| `ElectricalLoad` | unit:KiloW | Derived | loadKw |

`psus` (number of connected PSUs) is not stored; it is counted from the `isFedBy` links.

### 6.3 Device and component (FOI: Device, Gpu), 5 s

| ObservableProperty | FOI | Unit | Evidence | Inventory name |
|---|---|---|---|---|
| `ElectricPower` | Device | unit:W | Modelled | powerWatts |
| `CpuLoad`, `GpuLoad` | Device | unit:PERCENT | Modelled | cpuLoad, gpuLoad |
| `InletAirTemperature` | Device | unit:DEG_C | Modelled | inletTemp |
| `ExhaustAirTemperature` | Device | unit:DEG_C | Modelled | exhaustTemp |
| `GpuThrottled` | Device | xsd:boolean | Modelled | gpuThrottled |
| `OperationalState` | Device | `idtv:operationalState` | Modelled | operationalState |
| `ComponentTemperature` (statistic = max, component type = GPU) | Device | unit:DEG_C | Modelled | gpuTempMax |
| `ElectricPower`, `Utilization`, `ComponentTemperature` | **Gpu** | unit:W, unit:PERCENT, unit:DEG_C | Modelled | gpu<i>Power, gpu<i>Utilization, gpu<i>Temp |

`deltaT`, `utilization`, `humidity` and `carbonRate`, which are derived in the browser, are **defined but not stored**
(Derived; their formulas are in `skos:definition`). `CarbonEmissionRate` takes its unit according to the FOI: unit:GM-PER-HR
on a device, unit:KiloGM-PER-HR on a site. This solves the inventory's "same name, different unit" problem.

### 6.4 Cooling unit (FOI: CoolingUnit), 5 s

| ObservableProperty | Unit | Evidence | Inventory name |
|---|---|---|---|
| `SupplyAirTemperature` | unit:DEG_C | Modelled | supplyTemp |
| `ReturnAirTemperature` | unit:DEG_C | Modelled | returnTemp |
| `Airflow` | unit:M3-PER-SEC | Modelled | airflow |
| `HeatRemoved` | unit:KiloW | Modelled | loadKw (new name: meaning "heat removed") |
| `CoolingCapacityUtilization` | unit:UNITLESS | Modelled | utilization |
| `FanSpeedRatio` | unit:PERCENT | Modelled | fanSpeed |
| `RunningState` | xsd:boolean | ControlState | running |

### 6.5 Room (FOI: Room)

| ObservableProperty | Unit | Evidence | Inventory name |
|---|---|---|---|
| `SupplyToDemandAirflowRatio` | unit:UNITLESS | Modelled | supplyRatio |
| `RackCoolingIndexHigh`, `RackCoolingIndexLow` | unit:PERCENT | Modelled | rciHi, rciLo |
| `ReturnTemperatureIndex` | unit:PERCENT | Modelled | rti |
| `SupplyHeatIndex` | unit:UNITLESS | Modelled | shi |

### 6.6 BMC (FOI: the monitored component or device; `madeBySensor` mandatory)

| ObservableProperty | Unit | Qualifier | Evidence | Inventory |
|---|---|---|---|---|
| `InletAirTemperature`, `ExhaustAirTemperature` | unit:DEG_C | — | Modelled | Inlet / Exhaust Temp |
| `ComponentTemperature` | unit:DEG_C | FOI = Cpu / Gpu / MemoryModule / Drive | Modelled | CPU, GPU, DIMM, Drive Bay Temp |
| `FanSpeed` | unit:REV-PER-MIN | FOI = Fan | Modelled | FAN1…n |
| `SupplyRailVoltage` | unit:V | `idt:nominalVoltage` (12 / 5 / 3.3) | Modelled | 12V, 5V, 3.3V |
| `PresenceState` | xsd:boolean | FOI = PowerSupplyUnit | Modelled | PSUn Status |
| `InputPower` | unit:W | FOI = PowerSupplyUnit | Modelled | PSUn Power In; PsuReading.inputW |
| `InputCurrent` | unit:A | FOI = PowerSupplyUnit | Modelled | PSUn Current In |
| `ElectricPower` | unit:W | statistic ∈ {current, min, max, mean}, timeWindow PT10M | Modelled | DCMI `power.*` |
| `ChassisPowerState` | xsd:boolean | — | Modelled | chassisOn |
| `LoadRatio`, `ConversionEfficiency`, `OutputPower` | unit:UNITLESS, unit:UNITLESS, unit:W | FOI = PowerSupplyUnit | Derived / Assumed / Derived | PsuReading |

The sensor state (`state` 0/1/2) is not a separate observation; it is the comparison of the value with the thresholds. If it
is to be stored, it is held as `SensorState` (`idtv:sensorState`).

### 6.7 Site KPIs (FOI: Site)

| ObservableProperty | Unit | timeWindow | Evidence | Inventory |
|---|---|---|---|---|
| `PowerUsageEffectiveness` | unit:UNITLESS | instantaneous (none) / PT24H | Derived / Modelled | pue / pue24h |
| `FacilityPower` | unit:KiloW | — | Modelled | facilityPowerKw |
| `ITLoad` | unit:KiloW | — | Modelled | itLoadKw |
| `CoolingPower` | unit:KiloW | — | Modelled | coolingPowerKw |
| `CarbonEmissionRate` | unit:KiloGM-PER-HR | — | Modelled | carbonRate |
| `RenewableEnergyFactor` | unit:PERCENT | PT24H | Modelled | ref24h |
| `CarbonReductionVsReference` | unit:PERCENT | PT24H | Modelled | co2Savings24h (`comparedAgainst` ReferenceFacility) |
| `RenewableShareNow` | unit:UNITLESS | — | PartnerReported | (§13.2) |

For PUE, a single property and two time bases are used (inventory open point 1). `gridCarbonIntensity` is not an
observation; it is an `EmissionFactor` instance. `rackCount` is not stored; it is counted.

### 6.8 Renewable engine (FOI: Site; procedure = renewable engine; `forScenario` qualifier)

Hourly (48 h window): `PvPower`, `Load`, `ScheduledLoad`, `GridPower`, `BatteryChargePower`,
`BatteryDischargePower` (unit:KiloW), `BatteryStateOfCharge` (unit:PERCENT).
Monthly: `LoadEnergy`, `PvEnergy`, `RenewableEnergyUsed` (unit:MegaW-HR).

"Now" signal (`RenewableSignal`): `RenewableAvailablePower`, `Load`, `ResidualGridPower` (kW),
`RenewableMatchRatio` (%), `BatteryStateOfCharge` (%), `SurplusAheadEnergy` (unit:KiloW-HR) and
`ShiftRecommendation` (`idtv:shiftRecommendation`). The signal's `phenomenonTime` value is **the hour of the model year**;
its mapping to real time is written explicitly with the `idt:modelYearHour` (xsd:int, 0–8759) qualifier.

### 6.9 Partner locations

- **REST site:** Site, rack and device properties are the same as the properties in §6.1, §6.3 and §6.7; evidence
  `PartnerReported`. The device additionally has `CpuLoad` and `GpuLoad`.
- **MQTT twin** (FOI: Site, `realizationKind = simulated`):
  - `ITLoad` (kW) and `CoolingPower` (kW).
  - `JobCount` (unit:NUM; qualifier status: running / pending).
  - `BusyNodeCount` and `NodeCount` (qualifier pool: cpu / gpu).
  - `CumulativeITEnergy` (unit:MegaW-HR), `CumulativeCarbon` (unit:TONNE) and `CarbonEmissionRate`.
  - `ReturnLiquidTemperature` (statistic = max), `SupplyLiquidTemperature`.
- **CDU** (FOI: Cdu): `ElectricPower` (kW), `ReturnLiquidTemperature` (°C), `LiquidFlow` (unit:L-PER-MIN).
  The conversion from gpm is written in `skos:definition`.

---

## 7. Static data attributes

`Q(unit)` = `qudt:QuantityValue` (§2.2). The evidence column shows the value to be written in the value's `idt:evidenceKind` field.

### 7.1 Space

| Class | Attribute | Type | Cardinality | Evidence | § |
|---|---|---|---|---|---|
| Site | `identifier`, `rdfs:label` | xsd:string | 1 | Inventory | 4 |
| Site | `dataSourceMode` | idtv:dataSourceMode | 0..1 | — | 4 |
| Site | `realizationKind` | idtv:realization | 0..1 | — | 2.4 |
| Site | `latitude`, `longitude` | Q(unit:DEG) | 0..1 | Assumed | 12.1 |
| Site | `distributionLossRatio` | Q(unit:UNITLESS) | 0..1 | Assumed (0.10) | 11 |
| Room | `identifier`, `rdfs:label` | xsd:string | 1 | Inventory | 5.2 |
| Room | `supplyAirSetpoint` | Q(unit:DEG_C) | 0..1 | Assumed (21.0) | 5.2 |
| Room | `raisedFloorHeight`, `wallHeight`, `wallThickness` | Q(unit:M) | 0..1 | Design (0.40 / 3.0 / 0.12) | 5.1 |
| Aisle | `containmentType` | idtv:containmentType | 1 | Assumed (hot) | 5.2 |
| Aisle | `width` | Q(unit:M) | 0..1 | Design (1.0) | 5.1 |
| Placement | `x`, `y`, `z` | Q(unit:M) | 1 | Design | 6.1, 8 |
| Placement | `yaw` | Q(unit:DEG) | 0..1 | Design | 6.1 |
| BuildingElement | `elementKind` | idtv:buildingElementKind | 1 | Design | 5.1 |
| BuildingElement | `rdfs:label`, `rdfs:comment` (`info` in the inventory) | xsd:string | 0..1 | Design / Assumed | 5.1 |

Removed: `Site.hasBuilding` (bool; replaced by a relation), `Site.timestamp` (the observation's `resultTime` field),
`Site.rackView` and `BuildingElement.tone` (presentation), `Site.deviceIntegration` (replaced by `Device.integrationRole`),
`Site.inventorySource` and `BuildingElement.source` (PROV). The `min`, `max` and `points` geometry stays in the design
file; it can be added later with GeoSPARQL if needed.

### 7.2 Rack, device, type

| Class | Attribute | Type | Cardinality | Evidence | § |
|---|---|---|---|---|---|
| Rack | `identifier` | xsd:string | 1 | Inventory | 6.1 |
| Rack | `rackTypeLabel` | xsd:string | 0..1 | Inventory | 6.1 |
| Rack | `powerCapacity` | Q(unit:KiloW) | 0..1 | Assumed (8.0) | 6.1 |
| Rack | `rackUnits` | xsd:positiveInteger | 1 | Inventory (42) | 6.1 |
| Rack | `width`, `depth`, `height` | Q(unit:M) | 0..1 | Design (0.6 / 1.07 / 2.0) | 5.1 |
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
| DeviceType | `storageDescription`, `networkDescription` | xsd:string | 0..1 | Assumed | 7.2 (may later be opened up into components) |
| DeviceType | `lutCount`, `dspCount`, `bramCount` | xsd:nonNegativeInteger | 0..1 | Reference (DS987) | 15.4 (DeviceCapacity) |
| DeviceType | `ratedPowerLimit` | Q(unit:W) | 0..1 | Reference | 7.2 (Alveo U50 75 W) |
| DeviceType | `listPrice` | Q(unit:USD, name to be verified) | 0..1 | Reference | 15.2 (not displayed) |
| Component | `identifier` (CPU1, DIMM A, FAN3 …) | xsd:string | 1 | Inventory | 9.5 |

Removed:
- `Rack.roomId` → `locatedIn`; `Rack.gpuEquipped` → query; `Rack.provenance` → `rdfs:comment` with evidence per value.
- `netboxUrl` → mapping table.
- `Device.blades[]` → `Blade` + `Mounting`.
- `DeviceType.manufacturer` (string) → `madeBy`; `role` → `hasRole`.
- `cpuModel`, `gpuModel`, `accelerator`, `bladeModel` → `hasComponentType`; `hardwareSource` → PROV.

### 7.3 Power and cooling equipment

| Class | Attribute | Type | Evidence | § |
|---|---|---|---|---|
| PowerFeed | `identifier`, `feedSide` | xsd:string, idtv:feedSide | Modelled | 6.3 |
| PowerFeed | `powerCapacity` | Q(unit:KiloW) | Assumed (8.87; formula in `skos:definition`) | 6.3 |
| Pdu | `identifier` | xsd:string | Inventory / Assumed | 6.3 |
| Ups | `ratedApparentPower` | Q(unit:KiloV-A) | Assumed (20) | 5.1 |
| PowerPanel | `supplyCapacity` | Q(unit:KiloW) | Assumed (8.87) | 5.1 |
| CoolingUnit | `identifier` | xsd:string | Inventory | 8 |
| CoolingUnit | `coolingCapacity` | Q(unit:KiloW) | Assumed (18) | 8 |
| CoolingUnit | `maxAirflow` | Q(unit:M3-PER-SEC) | Measured (0.811; `room-2022`) | 8 |
| CoolingUnit | `formFactor` | idtv:formFactor | Assumed | 8 |
| CoolingUnit | `assumedCop` | Q(unit:UNITLESS) | Assumed (2.3) | 11 (KPI input) |
| Luminaire (total) | `ratedPower` | Q(unit:KiloW) | Assumed (1.5) | 11 |
| Bmc | `firmwareRevision` | xsd:string | Assumed | 9.1 |
| BmcSensor | `identifier`, `rdfs:label`, `sensorKind` | xsd:string, idtv:sensorKind | Inventory | 9.2 |
| BmcSensor | `lowerCritical`, `lowerNonCritical`, `upperNonCritical`, `upperCritical` | Q(sensor unit) | Assumed | 9.2 |

The cooling unit model (APC InRow RD ACRD100) is written as `hasType` → DeviceType (Reference, `room-2022`). The BMC
manufacturer is also written with `madeBy`.

Removed:
- `Bmc.available` / `reason`: `no_bmc` is the absence of a `hasBmc` link. `not_installed` and `no_data` are data pipeline states and go to the mapping layer.
- `eventWindowMinutes` and the event count limit are query parameters.
- `psuRedundant`: derived with a SHACL rule (§12).

### 7.4 Event and alert

| Class | Attribute | Type | § |
|---|---|---|---|
| BmcEvent | `prov:atTime` | xsd:dateTime | 9.4 |
| BmcEvent | `eventSource` | idtv:bmcEventSource | 9.4 |
| BmcEvent | `previousState`, `newState` | idtv:sensorState | 9.4 |
| BmcEvent | `valueAtChange` | Q(sensor unit) | 9.4 |
| AlertRule | `identifier` | xsd:string (thermal_delta_t …) | 10 |
| AlertRule | `warningThreshold`, `criticalThreshold` | Q | 10 |
| AlertRule | `evaluationWindow` | xsd:duration (PT1M, PT2M) | 10 |
| AlertRule | `aggregation` | idtv:aggregation (min-over-window, count-over-window) | 10 |
| Alert | `prov:generatedAtTime` | xsd:dateTime | **(new; not in the inventory)** |
| Alert | `severity` | idtv:alertSeverity | 10 |
| Alert | `observedValue` | Q | 10 |
| Alert | `rdfs:comment` | xsd:string | 10 (`description`) |

The `threshold` value in an alert instance is read from the rule and is not written again. The evidence kind is `Derived`.

---

## 8. Artificial intelligence studies — restructuring

### 8.1 From the old classes to the new pattern

| In the inventory (§) | In the specification |
|---|---|
| Model (14, 15.3, 15.4) | `Model` + `basedOnAlgorithm` + `HyperParameterSetting` + `ModelArtifact` |
| `accuracy`, `f1`, `precision`, `recall` as attributes of the model (14) | `ModelEvaluation` (value + measure + dataset + configuration) |
| QualityRow (15.2), TestResult (15.4), ModelMetrics (15.1), PowerCurveRun RMSE (15.5) | `ModelEvaluation` |
| Validation (14: 0 disagreements in 6141) | `ModelEvaluation`; measure `decisionDisagreements`, relative to the reference configuration |
| Validation (15.3, not displayed) | Optional attributes on `RouterRun` |
| Application (14) | `Task` |
| ComputeTarget, Target, Platform, Runtime, Worker, Notebook (compute aspect), ServerSpec | `ComputePlatform` → `Processor` → `ExecutionConfiguration` |
| CallScenario (15.2) | `CallScenario` (`addedLatency` Q ms) |
| Benchmark, BenchmarkRun, EnergyReading (14) | `PerformanceMeasurement` (`batchSize`, `statistic`, `warmupCalls`, `measuredCalls`, `measurementBoundary`) |
| Run, RdfaxidRun, IopsPoint, EngineResult (15.2) | `PerformanceMeasurement` |
| SilStudy (15.2) | `PerformanceMeasurement` (`requestRate` 700/s, `latencyLimit` 4 ms; properties `Latency` p99, `OverLimitShare`, `EnergyPerInference`, `ProcessorShare`) |
| Profile (15.3) | `PerformanceMeasurement` (evidence `MeasuredProfile`); input to the Candidate predictions (`prov:used`) |
| DesignTable (15.2: post-route LUT, FF, BRAM, DSP, II) | `PerformanceMeasurement` (properties `LutUsage`, `FfUsage`, `BramUsage`, `DspUsage`, `InitiationInterval`); text rows do not enter the ontology |
| Transformer table (a) (15.4) | `PerformanceMeasurement` and `ModelEvaluation` rows for two models × KV260 |
| RatioRow, SavingRow, BatchFigures (15.2), SavingStep (15.1), Decision (15.2) | **Not stored.** Derived from the measurements by query. If the figures in the document are to be kept for comparison: `PerformanceMeasurement` with `Derived` evidence + `idt:relativeTo` (the configuration compared against) |
| RouterRule (15.2), Policy (15.3) | `RoutingPolicy` |
| Request, Candidate, Attempt, Event (15.3) | `InferenceRequest`, `RoutingCandidate`, `ExecutionAttempt`, `RouterEvent` |
| Node (15.5) | `Device` (in the simulated GPU hall) + `Mounting`; `inRack` → `hasMounting/inRack` |
| Job (15.5) | `BatchJob` + `GpuAssignment` |
| Mode A–E, park (15.5) | `OperatingStrategy` instances |
| DemandTest (15.5), Test (15.1), powerScale WS1 (15.1) | `LoadScenario` |
| Climate (15.1) | `ClimateScenario` |
| CoolingRun (15.1), Outcome (15.5) | `ScenarioOutcome` (summary values) + `CoolingSetting`; the rack and server arrays become observations on the simulated entities |
| Method (15.1), Study assumptions (15.5) | Attributes of `CoolingStudy` and `GpuShareStudy` |
| Token (15.4) | `FeatureGroup` |
| DeviceCapacity (15.4) | `DeviceType` attributes (`lutCount` …) |

### 8.2 Compute structure

```
ComputePlatform (e.g. KV260 kit; Intel Core 7 240H + RTX 5060 laptop; Ryzen 9 7940HS + RTX 4070 laptop;
                 Dell R740 + Alveo U50; A100 server)
  └─ hasProcessor → Processor (processorKind: cpu | gpu | fpga)
        └─ ExecutionConfiguration (onProcessor + usesRuntime Software + viaCallPath CallScenario)
              e.g. kv260-c, kv260-pynq, kv260-pynq_dma, pt_cpu, onnx_cpu, pt_gpu, onnx_gpu
```

`ExecutionConfiguration` attributes: `identifier`, `initializationTime` Q(ms) (Worker), `warmupCalls`.

### 8.3 Attributes

| Class | Attributes |
|---|---|
| Model | `identifier`, `rdfs:label`, `decisionThreshold` (0.93 / 0.5), `artifactFormat` |
| ModelArtifact | `sha256`, `fileSize` Q(unit:KiloBYTE), `artifactFormat`, `fixedPointFormat` ("16/6") |
| HyperParameterSetting | `mls:specifiedBy` HyperParameter, `mls:hasValue`. HyperParameter instances: tree_count, max_depth, learning_rate, boosting_rounds, token_count, embedding_dim, encoder_layers, attention_heads, ff_dim, dropout, quantization |
| Dataset | `identifier`, `rowCount`, `featureCount`, `positiveCount` (fraud), `negativeCount`, `isSynthetic` (xsd:boolean), `splitDescription` ("time-ordered 70%/30%", "80%/20%") |
| ModelEvaluation | `mls:hasValue`, `idt:evidenceKind`, `prov:wasDerivedFrom`, `sourceLocator`, `idt:evaluationSide` (d36 / paper) |
| EvaluationMeasure (instances) | accuracy, precision, recall, f1, cohen_kappa, roc_auc, average_precision, rmse, decision_disagreements, max_probability_difference |
| PerformanceMeasurement | §2.5 + `batchSize`, `statistic`, `measurementBoundary`, `warmupCalls`, `measuredCalls`, `requestRate` |
| CallScenario | `identifier`, `addedLatency` Q(unit:MilliSEC) |
| RoutingPolicy | `deadline` Q(ms), `routingObjective`, `latencyWeight`, `queueWeight`, `energyWeight`, `revision`, `deadlineQuantile`, `energyUsed` (bool) |
| PlacementRule | `workloadDescription`, `eligibleProcessorKind`, `preferredProcessorKind`, `rationale` |
| RouterRun | `prov:startedAtTime`, `prov:endedAtTime` (UTC); source file digests in the mapping or PROV layer |
| InferenceRequest | `order`, `identifier`, `batchSize`, `deadline` Q(ms), `requestStatus`, `rejectionReason`, `arrivalOffset`, `decisionOffset`, `enqueuedOffset`, `predictedFinishOffset`, `observedLatency` (all Q(ms), relative to the run), `deadlineMissed` |
| RoutingCandidate | `candidateExclusion`, `waitTime`, `predictedMedianLatency`, `predictedP99Latency`, `predictedFinishOffset` (Q ms), `feasible`, `score`, `queueUtilisation` |
| ExecutionAttempt | `startedOffset`, `finishedOffset`, `executionTime` (Q ms), `attemptStatus` |
| RouterEvent | `routerEventType`, `timeOffset` Q(ms), `queueDepth`, `eventStatus`, `idt:evidenceKind` |
| BatchJob | `identifier`, `jobState`, `nodeCount` |
| GpuAssignment | `gpuFraction` Q(unit:UNITLESS) (0.25 / 0.5 / 1.0) |

No observation is produced for energy values that were not measured (`energyJ`, `energyUj` "not measured") (§3.1 `NotMeasured`).

### 8.4 Datasets (instances)

| Instance | Rows | Features | Note | Source |
|---|---|---|---|---|
| `ds:ulb-mlg-creditcard` | 284,807 (492 fraud) | 30 | time-ordered 70%/30% | d36 Table 11 |
| `ds:rdfaxid-bank-fraud` | 20,468 (15,030 / 5,438) | 112 | paper test set 4914 | d36, rdfaxid |
| `ds:station-test` | 6141 | 112 | relation to `ds:rdfaxid-bank-fraud` to be verified (`prov:wasDerivedFrom`?) | fpga-package |
| `ds:transformer-five-token-test` | 1500 | 5 tokens | name not in the document | d36 Tables 23–27 |
| `ds:cooling-synthetic` | 18,300 | 7 | synthetic, 80%/20% | 15.1 |
| `ds:gpu-node-synthetic` | 4000 | 3 | synthetic, 80%/20% | 15.5 |

---

## 9. Energy, emissions and scenarios

The inventory's `RenewableEngineInput` and KPI input table have been distributed to the entities the values belong to:

| Value | In the specification | Evidence | § |
|---|---|---|---|
| `pvPeakKw` 20, `pvSpecificYield` 1350 | `PvSystem.peakPower` Q(kWp), `PvSystem.specificYield` Q(kWh/kWp·year; local unit if not in QUDT) | Assumed | 11, 12.1 |
| PV system capacity factor 0.1541 | Not stored; derived (1350 / 8760) | Derived | 11 |
| `batteryKwh`, `batteryKw`, `batteryRoundTrip`, `batterySocMin/Max` | `StorageBattery` attributes | Assumed | 12.1 |
| `latitude`, `longitude` | `Site` | Assumed | 12.1 |
| `flexibleShare`, `maxHourReduction` | Attributes of the S2 and S3 `OperatingStrategy` | Assumed | 12.1 |
| `referenceAnnualMwh`, `referenceMinKw`, `referenceMaxKw` | `LoadScenario` (d34 reference pool) | Assumed (d34) | 12.1 |
| `loadMode` | Which `LoadScenario` instance was used (`prov:used`) | — | 12.1 |
| `referenceGridFactor` 0.431 | `EmissionFactor` instance (`doc:d34`) | Reference | 12.1 |
| Grid factor 0.474 | `EmissionFactor` instance (`doc:etkb-2022`, year 2022) | Reference | 11 |
| Certified and grid renewable share (0) | `GridConnection` attributes | Assumed | 11 |
| Cooling COP 2.3; distribution loss 0.10; lighting 1.5 kW | CoolingUnit, Site, Luminaire | Assumed | 11 |
| Reference facility: COP 2.2, loss 0.1, lighting 2.0 kW, boiler efficiency 0.9, natural gas 0.202 | `ReferenceFacility` attributes + natural gas `EmissionFactor` | Assumed | 11 |

**EmissionFactor attributes:** `value` Q(unit:KiloGM-PER-KiloW-HR), `referenceYear` (xsd:gYear),
`scopeDescription` (e.g. "Turkish grid, electricity consumption"), `prov:wasDerivedFrom`.

**ScenarioOutcome (renewable) attributes:**
- Energy, Q(unit:MegaW-HR) (annual; `timeWindow` P1Y): `gridEnergy`, `renewableEnergyUsed`, `surplusEnergy`,
  `shiftedEnergy`, `batteryChargeEnergy`, `loadEnergy`, `pvEnergy`.
- `renewableEnergyFactor` Q(%).
- `annualCo2` and `co2Saving` Q(unit:TONNE), `baselineScenario` S0.
- `loadMin`, `loadMax`, `meanLoad` Q(kW).
- `usesEmissionFactor`.

The published results in D3.4 Table 5 are separate `ScenarioOutcome` instances (evidence Reference, `doc:d34`). This way
they can be compared with the model result.

**ScenarioOutcome (cooling, CoolingRun):**
- `supplyAirSetpoint` Q(°C), `cop` Q, `freeCoolingFraction` Q.
- Power components `serverPower`, `cpuPower`, `fanPower`, `leakagePower`, `fixedPower`, `plantPower`, `totalPower`, Q(W).
- `maxCpuTemperature` Q(°C), `supplyToDemandAirflowRatio`, `physicsVerified` (bool).
- XGBoost predictions are a separate `ScenarioOutcome` (evidence Prediction) and are linked to the physics result with `prov:wasDerivedFrom`.

**ScenarioOutcome (GPU sharing):**
- `serverPower`, `fixedPower`, `plantPower`, `totalPower` Q(W).
- `supplyAirSetpoint`, `maxGpuTemperature` Q(°C).
- `nodesOn`, `gpusBusy` (int), `changeVsReference` Q(%).

**CoolingStudy attributes:**
- `cpuTemperatureLimit` 70, `temperatureMargin` Q(K) 3; `targetTemperature` is derived.
- `supplySetpointGrid` (min 18, max 28.5, step 0.5), `fanDutyGrid` (0.2 … 1.0, step 0.05).
- `baselineSupplySetpoint` 18, `baselineCpuTarget` 50.
- COP curve parameters.
- `sampleCount` 18,300, `trainShare` 0.8.

**GpuShareStudy:** `gpuTemperatureLimit` 85, `temperatureMargin` 3 K, `baselineSupplySetpoint` 18,
`baselineGpuTarget` 65.

**Additional type attributes for simulated equipment** (from the server and node cards in the studies):

| Attribute | Class | Type | Evidence | § |
|---|---|---|---|---|
| `fanPower` | DeviceType | Q(unit:W) | Assumed | 15.1 (`fanW`) |
| `thermalResistance` | DeviceType | Q(unit:K-PER-W) | Assumed | 15.1 (`th`) |
| `hostPower`, `idlePower`, `standbyPower` | DeviceType | Q(unit:W) | Assumed | 15.5 (150 / 350 / 21 W) |
| `idlePower`, `maxPower` | DeviceType (GPU type, A100 80GB PCIe) | Q(unit:W) | Assumed | 15.5 (50 / 300 W) |
| `fixedPower` (switch per rack) | Rack (simulated) | Q(unit:W) | Assumed | 15.5 (250 W) |

**Task instances:** fraud-detection (14, 15.2–15.4), server-power-prediction and cpu-temperature-prediction
(15.1; targets `p`, `t`), node-power-prediction (15.5).

**Additional observations for the partner site:**
- Racks in the box view (FOI: Rack): `ActivePower`, `BusyNodeCount`, `NodeCount`; the `servesRack` relation comes from the Cdu.
- `Cdu.identifier`: `cduNumber` in the inventory.

---

## 10. Provenance targets (SourceDocument)

The list in inventory §18 is kept. The following fields are added for each document:
- `dcterms:identifier`,
- `dcterms:title`,
- `idt:documentVersion` (present only for d36: V1.8; the others must be completed),
- `dcterms:issued`,
- `prov:wasAttributedTo` (Organization).

The location of the value in the document is written with `idt:sourceLocator` ("Table 17b", "§6.3", "Figure 14g").

The local personal path in inventory open point 5 was removed from the inventory (v0.2); it must not be written into the
ontology either. Documents should be referred to by their `doc:` identifiers; their locations (shared folder or
repository) should be held in the mapping layer. The D3.4, D3.6 and D3.6 V1.8 files are already in the project folder.

---

## 11. Mapping table (outside the ontology) — template

Inventory §1 requires the source field → ontology mapping to be kept separately. Template:

| Ontology element | Source system | Source field / metric / key | Transformation | Example |
|---|---|---|---|---|
| `Rack.identifier` | NetBox | `rack.name` | — | K1 |
| `Rack locatedIn Room` | NetBox | `rack.location` → location slug | slug → IRI | bitnet-room |
| `Mounting.uPosition` | NetBox | `device.position` | int | 25 |
| `Device hasType DeviceType` | NetBox | `device_type.slug` | slug → IRI | |
| `DeviceType madeBy` | NetBox | `manufacturer.name` | name → IRI | Dell |
| `DeviceType.idlePower` | NetBox | custom field `idle_power_w` | W | |
| `DeviceType.maxPower` | NetBox | power port `maximum_draw` | W | |
| `DeviceType.psuRating` | NetBox | custom field `psu_rating_w` | W | |
| `Placement.x/y/z`, `yaw` | NetBox | custom fields `x_m`, `y_m`, `z_m`, `yaw_deg` | m, ° | |
| `Rack.rackUnits` | NetBox | `u_height` | int | 42 |
| `PowerUsageEffectiveness` | Prometheus | recording rule `dc:pue:ratio` | — | (open point 1) |
| `TimeseriesPoint` (v0.2, §16.1) | Prometheus | metric name + labels; row key = the point's `seriesId` value | — | K1-inlet-top |
| BMC observations | Prometheus (ipmi_exporter) | *(metric names are not in the inventory — to be completed)* | | |
| Partner MQTT | MQTT | `power`, `system`, `cdu/<n>`, `jobs/<id>` topics | gpm × 3.785 → L/min | |
| `netboxUrl`, partner `url/host/ip`, source `sha256` | — | — | Held only in this table | |

The full list of Prometheus metric names is not in the inventory; it must be extracted from the code base to complete the
mapping table.

---

## 12. Validation rules (SHACL draft)

1. **Mounting:** `uPosition ≥ 1` and `uPosition + DeviceType.uHeight − 1 ≤ Rack.rackUnits`. The U ranges of two devices
   in the same rack do not overlap (except blades; their `bay` value is unique).
2. **Uniqueness:** Every `Device` has exactly one `hasType` value and at most one `hasMounting` value.
3. **Power feed:** At the Bitnet site, every rack has one `PowerFeed` on the A side and one on the B side (site-specific rule).
4. **Unit:** Every `qudt:QuantityValue` carries exactly one `qudt:unit` and one `idt:evidenceKind`.
5. **Provenance:** If the evidence kind is `Assumed`, `prov:wasDerivedFrom doc:assumptions` is mandatory. If it is
   `Reference`, a `SourceDocument` and `sourceLocator` are mandatory.
6. **Observation:** Every observation has exactly one `observedProperty`, `hasFeatureOfInterest`, `hasResult` and
   `resultTime`. **Exactly one** of the `madeBySensor` and `usedProcedure` values is present.
7. **Thresholds:** BMC thresholds follow the order `lowerCritical < lowerNonCritical < upperNonCritical < upperCritical`
   (those that are defined). In alert rules, `warningThreshold < criticalThreshold` holds for upper thresholds.
8. **Ratios:** Properties that are bounded by definition stay within their range. In [0, 1]: charge
   window, efficiencies, shares, allocation fraction, fan ratio and decision threshold. In [0, 100]: humidity, load,
   utilisation and state-of-charge percentages. The rule is applied per property, not per unit, because unit:UNITLESS
   does not always mean [0, 1] (COP, PUE and the load concentration index exceed 1). Percentage changes relative to the
   reference may be negative. (v0.2 correction; `ontology/idt-shapes.ttl`.)
9. **Battery:** `0 ≤ socMin < socMax ≤ 1`.
10. **PSU redundancy** (derivation rule): if `(psuCount − 1) × psuRating ≥ maxPower`, the device falls into the
    `idt:PsuRedundant` class.
11. **Routing:** A `RoutingCandidate` with `feasible = false` either carries `candidateExclusion` or satisfies the
    condition `predictedFinishOffset > deadline`.
12. **Partner data:** In the observations of a site with `realizationKind = partner`, the evidence kind is `PartnerReported`.
13. **Simulated copy:** The target of `representsReal` must have `realizationKind = physical`.
14. **Point consistency** (v0.2): Every `TimeseriesPoint` carries exactly one `observedProperty`, one `qudt:unit` and one
    `isPointOf`. For an observation linked with `fromPoint`, the FOI, property and qualifiers, where written, are the same
    as on the point.
15. **Redundancy** (v0.2): A group with `redundancyScheme = N+1` has at least 2 members. A group with `2N` has exactly
    2 `PowerPath` members.
16. **Job times** (v0.2): `submitTime ≤ startTime ≤ endTime`.
17. **Meter** (v0.2, warning level, SHACL-SPARQL): `CumulativeEnergy` does not decrease between two `counterResetTime` values.

---

## 13. Example (Turtle)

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

# Rack: inventory values plain, assumed value as a QuantityValue with provenance
rack:K1 a idt:Rack ;
    idt:identifier "K1" ;
    idt:locatedIn room:bitnet-room ;
    idt:rackUnits 42 ;
    idt:rowIndex 1 ;
    idt:powerCapacity [ a qudt:QuantityValue ;
        qudt:numericValue 8.0 ; qudt:unit unit:KiloW ;
        idt:evidenceKind ev:Assumed ;
        prov:wasDerivedFrom doc:assumptions ] .

# Device: mounting via an intermediate class; the room is inferred from the chain
dev:K4-U25 a idt:Device ;
    idt:identifier "K4-U25" ;
    idt:hasType type:dell-r740-alveo-u50 ;
    idt:hasMounting [ a idt:Mounting ; idt:inRack rack:K4 ; idt:uPosition 25 ] ;
    idt:hasComponent dev:K4-U25-CPU1 ;
    idt:hasBmc dev:K4-U25-bmc .

# Telemetry: modelled observation with a height qualifier
[] a idt:Observation ;
    sosa:hasFeatureOfInterest rack:K1 ;
    sosa:observedProperty op:InletAirTemperature ;
    idt:heightLevel hl:top ;
    sosa:usedProcedure proc:room-thermal-model ;
    sosa:hasResult [ a qudt:QuantityValue ; qudt:numericValue 23.4 ; qudt:unit unit:DEG_C ] ;
    sosa:resultTime "2026-11-27T10:00:05Z"^^xsd:dateTime ;
    idt:evidenceKind ev:Modelled .

# Model evaluation: accuracy is an attribute of the evaluation, not of the model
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

# Performance measurement: statistic, batch size and evidence subtype as qualifiers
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

## 14. Open points that need a team decision

1. **Namespace:** Will `w3id.org/idt4gdc` be registered, or will the institution's domain name be used?
2. **Standard versions:** The Brick, QUDT and ML-Schema versions must be chosen; the candidate IRIs in §4 (especially the
   Brick UPS, PV, lighting and fire classes, and `brick:CRAC`) must be verified against that version. Rack and Device remain local classes.
3. **Are the PV system and the battery real?** Because they are in the assumption register, `hypothetical` is proposed for
   now. If a physical PV system actually exists on site, it should be `physical`.
4. **Power chain:** The UPS → panel → power feed link must be verified in the real room (§5.3).
5. **Geometry of the cooling study:** Are the racks and servers an exact copy of the real room (`representsReal`), or a
   separate, scaled room?
6. **Run:ai GPU hall:** A separate simulated `Site`, or only a scenario entity within `GpuShareStudy`?
7. **`parity` evidence code** (§15.3): its meaning must be verified. If it is a measured consistency check, it should be
   moved under `Measured`.
8. **`ds:station-test` (6141) and the RD-FAXID test set (4914):** The relation between them must be verified (inventory
   §15.6 also has a "not verified in the document" note).
9. **D4.4 Table 5 / Table 2 attribution:** Inventory open point 4 still applies; the `sourceLocator` value depends on it.
10. **Storage strategy:** Will telemetry be served through a virtual graph (OBDA), or exported to RDF only as snapshots?
11. **Derived values:** Will values with `Derived` evidence (instantaneous PUE, device ΔT, capacity utilisation …) be
    stored, or only defined and calculated by query? The specification proposes the latter.
12. **Common point of failure** (v0.2): Are power paths A and B fed from the same UPS? If so, the UPS is a common
    `FailureDomain` (§16.3).
13. **Identity data** (v0.2): Are the serial number, asset number and installation date kept in NetBox? If so, they can be
    added to the inventory and the §16.6 attributes instantiated.
14. **Cable types** (v0.2): Of which type are the Alveo server–laptop and laptop–KV260 connections (USB, JTAG, Ethernet)?
    (§16.7)
15. **Location and time zone** (v0.2): Are latitude 41 and longitude 29 the site's real location? Is the time zone
    "Europe/Istanbul"? (§16.8)
16. **User and project data** (v0.2): Will the IDT show the job owner (user or project)? If so, the
    `Account` class is instantiated (§16.5).

---

## 15. Coverage check — where the inventory sections went

| Inventory § | In the specification | Status |
|---|---|---|
| 0 Scope | 4.1, 2.4 | Covered |
| 1 Warnings, evidence kinds | 2, 3.1 | Covered; evidence list merged |
| 2 Class tree | 4 | Reorganised |
| 3 Relations | 5 | All rows moved; `hasPlacement`, `mountedIn`, `assignedTo`, `belongsTo` became intermediate classes; `hasLocation` → `PartnerConnection connectsToSite` (§13.1) |
| 4 Site | 7.1 | Covered; four fields removed (with reasons) |
| 5.1 Building | 4.1, 4.2, 7.1 | Active elements moved to equipment; geometry out of scope |
| 5.2 Room | 6.5, 7.1 | Containment information moved to Aisle |
| 6.1–6.3 Rack, power feed | 6.1, 6.2, 7.2, 7.3 | Covered |
| 7 Device | 6.3, 7.2 | Covered; free texts became type links |
| 8 Cooling unit | 6.4, 7.3 | Covered |
| 9 BMC | 6.6, 7.3, 7.4 | Covered; PsuReading became an observation |
| 10 Alert | 4.4, 7.4 | Covered; AlertRule separated; timestamp added |
| 11 KPI | 6.7, 9 | Covered; inputs distributed to entities |
| 12 Renewable | 6.8, 9 | Covered |
| 13 Partner | 4.7, 6.9 | Covered. `PartnerConnection` attributes: `identifier`, `connectionProtocol`, `connectionStatus`, `errorText`, `isSample`, `lastValidSnapshotTime` (xsd:dateTime), `connectsToSite`. The `racks` and `devices` counts are found by query. `cdu` (displayed) is presentation information and does not enter the ontology |
| 14 FPGA station | 4.2, 8 | Covered. Notebook components (`cpu`, `gpu`, `ram`) are written with `DeviceType` + `hasComponentType` |
| 15.1–15.6 AI studies | 8, 9 | Covered; mapping in 8.1 |
| 16 Values not displayed | — | Same decision as the inventory: not added. Note: `cop`, `freeFraction`, `supplyRatio` also appear in the §15.1 table; optional on ScenarioOutcome |
| 17 Open points | 6.7 (1), 14 (4, 9), 10 (5) | No extra work needed for 2 and 3: the real extent of the 24 h window is written with `phenomenonTime`; the annual CO₂ unit is unit:TONNE |
| 18 Documents | 10 | Covered; version and location fields added |

---

## 16. Additions from the comparison with other ontologies (v0.2)

Ontologies compared:
- Mapped Datacenter Ontology,
- WattSchema Core v1.0,
- UPM devops-infra Data Center 1.0.0,
- Unified ODA Ontology (Khan and Bartolini, 2025).

The source of the physical security ontology could not be accessed; the proposals from it are not verified (§16.10).

**The inventory rule is kept.** The **data basis** of every addition is stated:
- **Present:** The inventory has data that corresponds to it; it is instantiated.
- **Partial:** Part of it is in the inventory. The missing part is defined as optional (0..1) in the schema, but it is not
  instantiated until data is added to the inventory.
- **None:** It only goes into the list of reserved names in §16.10.

### 16.1 Timeseries point (`TimeseriesPoint`)

**Source idea:** Mapped (`hasPoint` / `hosts`), WattSchema (`TelemetryPoint`, `TelemetryStream`), Brick timeseries
reference. **Data basis:** Present (the 5 s series in §6–8; §9 Prometheus).

It is the **persistent measurement channel** of one property of an entity. Individual observations are linked to this
channel. This way, while telemetry stays in Prometheus, the ontology can answer the question "which series measures what".

| Element | Definition | Cardinality | Alignment |
|---|---|---|---|
| `idt:TimeseriesPoint` (class) | Measurement channel for entity × property × qualifiers | — | `brick:Point` (candidate) |
| `hasPoint` / `isPointOf` | Equipment / Space / Site / ComputePool / EnergyMeter → TimeseriesPoint | 0..* / 1 | `brick:hasPoint` |
| `pointProducedBy` | TimeseriesPoint → BmcSensor or ModellingProcedure | 1 | Mapped `isHostedBy` distinction |
| `fromPoint` | Observation → TimeseriesPoint | 0..1 | |
| `observedProperty` | TimeseriesPoint → ObservableProperty | 1 | `sosa:observedProperty` |
| Qualifiers | `heightLevel`, `phase`, `voltageKind`, `statistic`, `aggregation` | 0..* | §2.5 |
| `qudt:unit` | Unit of the series | 1 | QUDT |
| `samplingInterval` | xsd:duration (e.g. PT5S) | 0..1 | |
| `idt:evidenceKind` | Default evidence kind of the series | 1 | §3.1 |
| `timeseriesReference` | → `idt:TimeseriesReference` (`storeId`, `seriesId`) | 0..1 | Brick timeseries reference (candidate) |

**Rules:**
- An observation linked with `fromPoint` takes its FOI, property, qualifier, unit and evidence information from the point.
  These are not written again on the observation; if they are written, they must be the same as on the point (§12 rule 14).
- The Prometheus metric name is held **in the mapping table, not on the point** (§11: point → metric). `seriesId` is only
  the key of the row in the mapping table.

```turtle
# The prefixes from §13 apply; additional prefix:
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

### 16.2 Energy meter and cumulative energy

**Source:** Mapped (`Electrical_Meter`, `Active_Energy_Sensor`), WattSchema (`UtilityMeterType`, `PQMeterType`).
**Data basis:** Present. 24 h PUE and REF are calculated from the difference of energy meters (§11); when the simulator
restarts, the meters are reset (§17 open point 2). The partner twin's `energyMwh` value is also cumulative energy (§13.3).

| Element | Definition | Alignment |
|---|---|---|
| `idt:EnergyMeter` ⊑ Equipment | Energy meter. At Bitnet these are the simulator's virtual meters (`realizationKind = simulated`) | Brick electrical meter class (candidate) |
| `meterScope` | SKOS `idtv:meterScope`: facility, it, cooling, lighting, renewable, grid | |
| `meters` | EnergyMeter → Site / Rack / PowerFeed / EnergySystem | `brick:meters` (candidate) |
| ObservableProperty `CumulativeEnergy` | unit:KiloW-HR; `aggregation = cumulative` | |
| `counterResetTime` | Time of the meter's last reset (xsd:dateTime); on the TimeseriesPoint | |

**PUE definition:** The `skos:definition` value of the 24 h PUE is updated as follows: "the ratio of the Δ`CumulativeEnergy`
value of the facility-scope meter to the Δ`CumulativeEnergy` value of the it-scope meter; window = max(PT24H, time
elapsed since the last reset)". The observation's `phenomenonTime` value carries the real window. This closes open point 2.

The IDT has no data for `Frequency` (Hz) and power quality (THD). These remain only as reserved names in §16.10.

### 16.3 Power path, redundancy group and failure domain

**Source:** WattSchema ("redundancy blocks", "failure domains"), Mapped (`Electrical_System`, `Standby_CRAC`).
**Data basis:** Present. Every rack has an A and a B power feed (§6.3). One of the PSUs is connected to A, the other to B (§3).
PSU redundancy (`psuRedundant`) is calculated (§9.1). There is a single cooling unit (§8).

| Element | Definition | Alignment |
|---|---|---|
| `idt:EquipmentGroup` | Superclass of equipment collections | Brick collection class (candidate) |
| `idt:PowerPath` ⊑ EquipmentGroup | A power path (path A, path B): the elements in the `feeds` chain | |
| `idt:RedundancyGroup` ⊑ EquipmentGroup | Members that back each other up. `redundancyScheme` (SKOS: N, N+1, 2N, 2N+1), `requiredCapacity` Q(kW) | |
| `idt:FailureDomain` ⊑ EquipmentGroup | Equipment that goes out of service together in a single failure | |
| `hasMember` | EquipmentGroup → Equipment / PowerPath | `brick:hasPart` (collection) |
| `onPath` | PowerFeed / Pdu / PowerSupplyUnit → PowerPath | |

**Bitnet instances:**
- One RedundancyGroup per device: its members are the device's PSUs, `redundancyScheme = N+1`. The inventory's
  `psuRedundant` rule is a special case of this: if the PSUs are on **different** PowerPaths, redundancy is also met at
  path level.
- Cooling: `IRC-R1` is a single-member RedundancyGroup with `redundancyScheme = N`. That is, there is no backup cooling.
- If paths A and B are fed from the same UPS, that UPS is a common FailureDomain. This depends on §14 open point 12.

### 16.4 Compute cluster and resource pool (`ComputePool`)

**Source:** Unified ODA (`HPCSystem` layer), devops-infra (`ResourceGroup`). **Data basis:** Present: the CPU and GPU
pools in the MQTT twin (§13.3), the Run:ai GPU hall (§15.5), the room servers in the cooling study (§15.6).

| Element | Definition |
|---|---|
| `idt:ComputePool` ⊑ EquipmentGroup | Compute nodes that are scheduled together |
| `poolKind` | SKOS: cpu, gpu, mixed |
| `hasPool` | Site → ComputePool |
| `hasMember` | ComputePool → Device |
| `scheduledBy` | ComputePool → Software (e.g. Run:ai, partner scheduler) |

The `BusyNodeCount` and `NodeCount` observations in §6.9 are now written with **FOI = ComputePool** instead of a pool qualifier.

### 16.5 Job life cycle and energy per job

**Source:** Unified ODA (`Job`, `JobMetric`, `User`, `groupId`, `exitCode`, queue waiting time).
**Data basis:** Partial.
- **Present:** partner jobs (`jobId`, `state`, `nodeCount`, §13.3), Run:ai jobs (fraction and placement, §15.5),
  AutoRouter request times (§15.3).
- **None:** user, project and exit code.

| Element | Definition | Data basis |
|---|---|---|
| `submitTime`, `startTime`, `endTime` | On Workload (xsd:dateTime) | Partial. AutoRouter's values in ms relative to the run (`arrivalOffset` …) are the relative form of these |
| `queueWaitTime` | Q(s); Derived (= start − submission) | Partial |
| `workloadState` | Merged SKOS: pending, running, completed, rejected, failed. `requestStatus` and partner `state` are mapped to it | Present |
| `idt:WorkloadAllocation` (n-ary) | Workload → {Device or Gpu, `fraction`, `time:Interval`} | Present. `GpuAssignment` becomes a subclass of it |
| `runsInPool` | Workload → ComputePool | Present |
| `submittedBy` → `idt:Account` (user or project), `exitStatus` | Optional in the schema | None; not instantiated |
| ObservableProperty `WorkloadEnergy` | unit:KiloW-HR; FOI = Workload; Derived | Present (the Run:ai results give power per server) |
| ObservableProperty `WorkloadCarbon` | unit:KiloGM; FOI = Workload; Derived; `usesEmissionFactor` | Present |

**Definitions:**
- `WorkloadEnergy` = Σ (device power × `fraction` × interval duration), over all allocations of the job.
- `WorkloadCarbon` = `WorkloadEnergy` × the emission factor at that time.

Because energy is not measured in AutoRouter (`NotMeasured`), these observations are not produced for requests.

### 16.6 Equipment identity data

**Source:** WattSchema, via OPC UA DI (`Manufacturer`, `Model`, `SerialNumber`, `SoftwareRevision`,
`NetworkAddress`). **Data basis:** Partial.
- **Present:** manufacturer and model (§7.2), BMC firmware (§9.1).
- **None:** serial number, asset number, installation and decommissioning date.

| Attribute | Class | Type | Data basis | Alignment |
|---|---|---|---|---|
| `firmwareRevision` | Equipment (generalised from Bmc) | xsd:string | Present (BMC) | OPC UA DI SoftwareRevision (candidate) |
| `serialNumber`, `assetTag` | Equipment | xsd:string | None | OPC UA DI SerialNumber (candidate) |
| `installDate`, `decommissionDate` | Equipment | xsd:date | None | |

The IRIs of the RDF counterpart of OPC UA DI must be verified against the version to be used.

### 16.7 Network layer (minimal)

**Source:** devops-infra (`NetworkSegment`, `IPNetwork`, `IPAddress`, `DataCenterConnection`: `bandwidth`, `delay`,
`packetLoss`). **Data basis:** Partial.
- **Present:** `networkDescription` text (e.g. "2× 10 GbE SFP+", §9.5), the network-switch role (§7.2), the address of
  the partner connection (§13.1).
- **None:** segment and IP plan.

| Element | Definition | Data basis |
|---|---|---|
| `idt:NetworkInterface` ⊑ Component | `interfaceSpeed` Q(unit:GigaBIT-PER-SEC), `mediaType` (SKOS: sfp-plus, rj45, …) | Present (the text is opened up into these elements) |
| DeviceType `networkPortCount` | xsd:nonNegativeInteger | Present |
| `idt:NetworkLink` | NetworkInterface ↔ NetworkInterface | None; optional in the schema |
| `connectionKind` | Type of the `cabledTo` link (SKOS: ethernet, usb, jtag, pcie, power). `cabledTo` becomes an `idt:Cabling` intermediate class | Partial: the cable route is present, the type is not (§14 open point 14) |
| PartnerConnection observations `NetworkLatency` (ms), `ConnectionAvailability` | | None; as a definition |

IP addresses and segments go **not into the ontology** but into the mapping or CMDB layer. This complies with both the
inventory rule and security. If needed, the devops-infra `network:` namespace is referenced with `rdfs:seeAlso`.

### 16.8 Location, time zone and time

**Source:** devops-infra (`Location`: city, region, timezone, lat/long), Unified ODA (`Time`), W3C OWL-Time.
**Data basis:** Present.
- Latitude and longitude are in the inventory (§12.1).
- The daily job coefficient and solar time depend on local time (§7.3, §12.1).
- 10 min, 24 h and model-year windows are used (§9.1, §11, §12).

| Element | Change |
|---|---|
| Site `latitude`, `longitude` | Alignment `wgs84_pos:lat` / `wgs84_pos:long` (same as devops-infra). The values (41, 29) are in the assumption register; to be verified |
| Site `timeZone` | xsd:string, in IANA format (e.g. "Europe/Istanbul"). Assumed; to be verified (§14 open point 15) |
| Site `city`, `region` | xsd:string, optional |
| `sosa:phenomenonTime` | Its value is `time:Instant` or `time:Interval` (`time:hasBeginning`, `time:hasEnd`). `idt:timeWindow` (xsd:duration) remains only as the nominal window |
| Model year | `idt:modelYearHour` is linked to an `idt:ModelYear` instance (8760 hours, time zone = Site time zone). This way the mapping of the "now" signal to real time is defined |

### 16.9 Voltage kind and phase

**Source:** WattSchema (`Phase_L1`, `Phase_L2`, `Phase_L3`, `Phase_LN`, `Phase_LL`).
**Data basis:** Present. The voltage is 400 V (§6.2). PSU current is calculated with V/√3 (§9.2). Power feed capacity is
calculated with √3 × 400 V × 16 A × 80% (§6.3).

- The `idtv:phase` scheme is extended: L1, L2, L3 (conductor); L1-N, L2-N, L3-N (line-to-neutral); L1-L2, L2-L3, L3-L1 (line-to-line).
- New qualifier `idtv:voltageKind`: line-to-line, line-to-neutral.
- Rack `Voltage` observation: `voltageKind = line-to-line` (400 V). The PSU `InputCurrent` definition explicitly uses
  V_LN = V_LL / √3.

### 16.10 If the scope grows: reserved names

These are concepts for which the IDT **has no data** today; they are not instantiated. If their names are reserved and
aligned now, adding them later will not break the structure.

| Concept | Reserved idt name | Alignment candidate (source) |
|---|---|---|
| Transformer, switchgear, circuit breaker | `Transformer`, `Switchgear`, `CircuitBreaker` | Mapped, WattSchema |
| Generator, ATS, STS | `Generator`, `AutomaticTransferSwitch`, `StaticTransferSwitch` | `brick:Generator`, `brick:Automatic_Transfer_Switch` (WattSchema equivalences) |
| Busway, remote power panel | `Busway`, `RemotePowerPanel` | Mapped, WattSchema |
| Protection and control | `protects`, `controls`, `Setpoint` class (today's setpoint attributes can be moved to it) | WattSchema |
| UPS and battery telemetry | `UpsOperatingMode`, `BatteryStringVoltage`, `BatteryRuntime` | WattSchema |
| Frequency, power quality | `Frequency`, `VoltageThd`, `CurrentThd` | Mapped, WattSchema |
| Cooling plant | `Chiller`, `CoolingTower`, `DryCooler`, `Crah`, `RearDoorHeatExchanger`, `CondenserUnit` (the outdoor unit of the ACRD100) | Mapped |
| Economiser | `Economizer` | Mapped. **Partial data basis:** the `econ_cold` and `econ_mild` climates in the cooling study and `freeFraction` (§15.1). Not present in the real room; if needed, added only as simulated equipment of the study |
| Leak and environmental monitoring | `LeakDetectionSystem`, `RackEnvironmentalMonitor` | Mapped |
| Operating documents | `OperatingProcedure` (SOP), `MethodOfProcedure`, `MaintenanceRecord`, `FirmwarePackage` | WattSchema. Distinct from `SourceDocument`, which is a provenance target; these are operational entities |
| Space types, tenant | `Floor`, `ElectricalRoom`, `BatteryRoom`, `Tenant` ⊑ Organization + `servesTenant` | Mapped |
| Physical security | `SecurityZone`, `AccessControlPoint`, `SecurityControl` (ISO/IEC 27002) | Source not verified |
| Additional standards | ASHRAE 223P, OPC UA DI, RealEstateCore, IFC | WattSchema's alignment set |

### 16.11 Strengths of the specification (unchanged elements)

The compared ontologies have no counterpart for the following elements; they are therefore kept as they are:
- Evidence kind and provenance per value (§2.2, §3.1).
- Binding QUDT units to every value.
- The SOSA-based observation model. Unified ODA uses its own `Sensor` and `SensorReading` classes.
- The distinction between scenario and simulation (§4.5).
- The ML model and its evaluation (§8).
- The renewable energy and emission factor model (§9).
- Modelling alerts and alert rules as classes. In WattSchema, an alarm is only an enum.
