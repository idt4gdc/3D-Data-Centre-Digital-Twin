# 3D Data Centre Digital Twin

A web-based **3D digital twin of a small edge data centre**, developed in the iDT4GDC project. It draws the Bitnet data
room (racks K1–K4, three APC InRow coolers, a NetBox inventory of 102 devices: 61 CPU servers / 2,664 cores and
10 GPU servers / 30 GPUs) in the browser from live NetBox data, colours every device by status, power, utilization,
carbon and temperature, and links a set of interactive simulation pages about the room. Three UK rooms (London,
Reading, Edinburgh) are shown from a partner's live twin, with Forecasting and Scheduling dashboards in Grafana.

The whole stack starts with one `docker compose` command.

<p align="center">
  <img src="assets/Screenshot_2.png" alt="The 3D Bitnet Room: racks K1–K4 behind the glass wall, the test desk with a laptop and a KV260 FPGA, and the office wall monitor" width="100%">
  <br>
  <sub><b>3D Bitnet Room.</b> Racks K1–K4 behind the glass wall, the test desk (laptop and KV260 FPGA) and the office
  wall monitor with live room status and IT load. The top band shows device counts synced from NetBox.</sub>
</p>

> **IDT Ontology:** the OWL 2 ontology that describes every value of this twin, its documentation and the in-browser
> SPARQL Query Lab are described in **[README_ONTOLOGY.md](README_ONTOLOGY.md)**.

**Everything in the simulation pages is a simulation or a prediction. Nothing was measured in the new room, and the
GPU servers were not available.** Device power values are modelled estimates (see
[Power values](#power-values-and-the-thermal-model)). Read [Assumptions and limits](#7-assumptions-and-limits) before
quoting any number.

A Turkish summary is in [README_TR.md](README_TR.md).

---

## 1. Features

**3D Bitnet Room** (`app/twin3d/`, three.js)

- The room, racks, devices (by U position), InRow coolers, UPS and office, built from the NetBox site `idt-bitnet`.
- **Filters:** Status (running / offline / failed, refreshed every 15 s), Power (draw as a share of rated power),
  Utilization, Carbon (facility power, PUE and CO₂ of the whole room) and Temperature (inlet and exhaust air from the
  live thermal model).
- **Rack panel and device modal:** a click on a rack lists its devices; a device opens a modal with Overview,
  Hardware, Power, Temperature (now + last 24 h) and IPMI tabs, all from NetBox and the thermal model.
- **Top band and office wall monitor:** room summary, IT load and its scope, alarms; every figure states how many
  devices it covers.
- **Room switcher:** Türkiye (Bitnet Room) and United Kingdom (London, Reading, Edinburgh rooms).

<table>
  <tr>
    <td width="33%" align="center" valign="top">
      <img src="assets/Screenshot_6.png" alt="Rack panel of rack K4 with occupancy, power and the device list" width="100%">
      <br><sub><b>Rack panel.</b> A click on a rack shows its occupancy, power and devices from top U to bottom.</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <img src="assets/Screenshot_9.png" alt="Status filter: the out-of-service server K4-U22 pulled out of its rack with a red LED" width="100%">
      <br><sub><b>Status filter.</b> The out-of-service server K4-U22 is pulled out of its rack with a red LED; the top band gives the fault reason.</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <img src="assets/Screenshot_19.png" alt="Power filter: servers coloured by power draw, top band with IT load 32.6 kW and PUE 1.72" width="100%">
      <br><sub><b>Power filter.</b> Each server coloured by its draw as a share of rated power; IT load, PUE and the most loaded devices on top.</sub>
    </td>
  </tr>
</table>

**Pages** (left menu, `app/pages/`)

| Page | File |
|---|---|
| Ontology (IDT Ontology Query Lab) | `ontology/` |
| Job Placement/Scheduling: 200 / 600-Core Placement | `bitnet_200core.html` |
| Job Placement/Scheduling: Cooling Optimization | `bitnet_cooling.html` |
| Job Placement/Scheduling: Simulated GPU Sharing | `bitnet_gpu.html` |
| Device Selection (CPU/GPU/FPGA) | `bitnet_device_selection_v2.html` |
| AutoRouter | `bitnet_autorouter.html` |
| Sustainability | `bitnet_sustainability.html` |

Not in the menu but reachable by URL: `bitnet_device_selection.html`, `bitnet_transformer.html`,
`bitnet_transformer_v2.html`, `bitnet_auto_router.html`, `bitnet_oda_3b.html` (room view, in Turkish).

**UK rooms** (`app/twin3d/hall.html?site=london|reading|edinburgh`): one box per rack, coloured by rack power from the
partner's twin (read-only over MQTT), with IT power, coolant temperatures, jobs and busy nodes in the top band. The
Forecasting and Scheduling pages (`uk_forecasting.html`, `uk_scheduling.html`) frame the partner's Grafana dashboards.

**Grafana** (`grafana/`): the partner's Forecasting and Scheduling dashboards, and Bitnet's dashboards (Overview,
Sustainability, AI Optimisation, GPU-FPGA Acceleration, Extended XGBoost, GPU Sharing, Project KPIs) fed by
Prometheus.

## 2. Architecture

```
browser ──► twin3d (app/netbox_server.py, port APP_PORT)
              ├─ static files: /twin3d/ (3D room), /pages/ (simulation pages)
              ├─ read-only NetBox proxy ─────────────► netbox ─► postgres, redis
              ├─ /thermal/... ───────────────────────► results_exporter (thermal model, IPMI view)
              ├─ /twin/locations/... ────────────────► twin_mqtt ─► partner's MQTT broker (read-only)
              ├─ /grafana/ (GET + dashboard queries) ─► grafana ─► prometheus ─► results_exporter, twin_mqtt
              │                                               └► partner-postgres (read-only user)
              └─ /scheduler/ (writes need an API key) ► partner-scheduler ─► partner-postgres
```

| Service (`docker-compose.yml`) | Folder | Role | Host port |
|---|---|---|---|
| `postgres`, `redis`, `netbox` | `netbox/` | NetBox 4.7.2, restored from `netbox/netbox_v5.dump` on first start | `127.0.0.1:${NETBOX_PORT:-8091}` |
| `twin3d` | `app/` | Static file server and read-only proxy; the NetBox token stays on the server | `${APP_PORT:-8503}` |
| `twin_mqtt` | `twin_mqtt/` | Reads the UK rooms' live state from the partner's MQTT broker, never publishes | none |
| `results_exporter` | `results_exporter/` | Recorded results, live room metrics and the thermal model as Prometheus metrics | none |
| `prometheus` | `prometheus/` | Stores the metrics (30 days) | `127.0.0.1:${PROMETHEUS_PORT:-9091}` |
| `grafana` | `grafana/` | Dashboards; anonymous viewer, embedding allowed | `127.0.0.1:${GRAFANA_PORT:-3011}` |
| `partner-postgres`, `partner-simulator`, `partner-scheduler`, `partner-forecast-replay` | `partner/` | Copies of the partner's simulator, scheduler, database schema and forecast replay | none |

The browser never sees a key: NetBox, MQTT, Grafana and scheduler credentials are read from `.env` by the
containers only.

## 3. Start everything

Docker Desktop (with the compose plugin) is the only requirement. From the repository root:

```
cp .env.example .env              # fill in every value; .env is git-ignored and must stay private
docker compose up -d --build
```

- 3D room: http://localhost:8503/twin3d/ (the other pages are linked from its menu and are also at `/pages/...`).
- NetBox: http://localhost:8091. User `admin`; the password is `NETBOX_SUPERUSER_PASSWORD` in `.env`.
- Grafana: http://localhost:3011/grafana/, or through the 3D app at `/grafana/`.
- On the first start the database is restored from `netbox/netbox_v5.dump` (only the Bitnet room, site
  `idt-bitnet`), which takes 1–2 minutes. Later starts reuse the Docker volume. The values in `.env` must match the
  NetBox backup (see `netbox/README.md`).
- Stop with `docker compose down` (data is kept). Go back to the backup with `docker compose down -v`.
- After front-end changes: `docker compose up -d --build twin3d`.
- NetBox, Prometheus and Grafana listen on 127.0.0.1 only; the 3D app listens on `APP_PORT` on all interfaces.

**Grafana read-only user:** Grafana reads the partner database as `grafana_ro` (SELECT only), created by
`partner/postgres-init/002-grafana-readonly.sh` when the database is first created. On an existing database, run
that script once inside `partner-postgres` with `GRAFANA_PG_PASSWORD` set.

**Tests:** `python -m pytest -q` (`tests/`: twin_mqtt state and metrics, forecast replay, scheduler proxy; no Docker
or network needed).

## 4. Repository layout

```
docker-compose.yml   the whole stack (one command)
.env.example         template of every key and port (copy to .env, which stays private)
app/                 web app container: netbox_server.py (static files + read-only proxy), Dockerfile
  twin3d/            the three.js 3D room (data live from NetBox) and the UK rooms (hall.html)
  pages/             the interactive simulation pages (embedded data) and the ontology Query Lab
netbox/              NetBox database backup (netbox_v5.dump, older versions in old/) + first-start restore script
twin_mqtt/           UK rooms' live data service
results_exporter/    Prometheus exporter: recorded results, live room metrics, thermal model
prometheus/          Prometheus configuration and recording rules
grafana/             Grafana image, provisioning, dashboards and the scripts that generate them
partner/             copies of the partner's simulator, scheduler, database init scripts and forecast replay
simulations/         offline analyses, not part of any container
tests/               pytest suite
docs/                working notes (Turkish)
assets/              screenshots used in this README
ontology/, demo/     IDT Ontology and its Query Lab (see README_ONTOLOGY.md)
```

| Folder in `simulations/` | Content |
|---|---|
| `data/` | Inputs and results as JSON (`devices_bitnet.json` = NetBox-derived inventory; `newroom200/600.json`, `cooling_opt.json`, `gpu_share.json`). |
| `placement/` | Extended-XGBoost placement trained on the real Bitnet room IPMI data, applied to the new room. |
| `cooling_cfd/` | OpenFOAM case generators, exported fields and the cooling-energy calculation. |
| `gpu/` | GPU sharing + idle-server-off simulation. |
| `xgb_cooling_bitnet_room/` | Earlier study: extended-XGBoost cooling optimisation (Bitnet room reduced-order model) and the node-off study on the new inventory. |
| `build/` | Templates and script that rebuild the cooling and GPU pages (written to `app/pages/`). |
| `netbox_tools/` | `export_devices.py`: rebuilds `data/devices_bitnet.json` from the running NetBox. `seed_power_demo.py`: writes the per-device power draw (`power_draw_w`) that the 3D Power filter colours by, until PDU/IPMI telemetry fills the same field. `seed_utilization.py`, `seed_pue.py`: the utilization and energy fields. |

**Where new things go:** a page for the web app goes in `app/pages/` (and gets a line in `app/twin3d/js/menu.js`).
A new analysis gets its own folder in `simulations/` and reads or writes `simulations/data/`. A new service goes in
`docker-compose.yml`, with its files in a top-level folder of its own (like `netbox/`). Secrets go only in `.env`, with
an empty line added to `.env.example`. An external dataset goes in `simulations/datasets/<name>/` unchanged, as
received (scripts default to that path; the folder is git-ignored).

### Power values and the thermal model

- Device power (`power_draw_w` in NetBox) is a **modelled estimate, not a measurement**: the linear power model
  `P = P_idle + u × (P_max − P_idle)` (Fan, Weber and Barroso, 2007), with `P_idle` and `P_max` from NetBox and `u`
  from the placement and GPU-sharing simulations. The team agreed on an IT load of 32.6 kW. The proper replacement is
  Redfish/IPMI readings.
- No room sensor can be read, so `results_exporter/thermal.py` computes each running device's inlet and exhaust air
  temperature from the OpenFOAM profile of the room and the device's power. Limits follow ASHRAE TC 9.9
  (recommended inlet ≤ 27 °C, allowable A1 ≤ 32 °C). Real readings can replace it without changing the UI.
- Carbon: facility power = IT + IT/COP + UPS loss + fixed overhead, PUE = facility / IT,
  CO₂ = facility × 0.469 kg/kWh (Türkiye). The inputs are NetBox custom fields on the room's location.

## 5. Main simulation results

**A. Real-data check of the extended XGBoost** (Bitnet room IPMI data: 6 tests x Random/ECO-EAWA x 24 servers, 288 points; each test held out in turn). Gain of ECO-EAWA over Random:

| Test (cores) | 1 (20) | 2 (56) | 3 (100) | 4 (200) | 5 (504) | 6 (680) |
|---|---|---|---|---|---|---|
| Measured | 3.2% | 7.3% | 15.0% | 11.5% | 27.1% | 20.2% |
| XGBoost predicted | 3.8% | 8.3% | 12.4% | 10.8% | 24.9% | 21.9% |
| XGBoost own placement (predicted) | 4.6% | 7.9% | 15.3% | 9.6% | 28.1% | 21.2% |

**B. CPU placement in the new room** (BT = whole-room IT power, kW; Base = random spread, mean of 3,000 draws):

| Cores | Base | Extended XGBoost | Change |
|---|---|---|---|
| 200 | 19.96 | 18.16 | -9.0% |
| 600 | 24.39 | 19.88 | -18.5% |

**C. Cooling optimisation (OpenFOAM, one InRow cooler off, supply air raised until the hottest rack inlet is 27 C, the top of the ASHRAE recommended range):**

| | 200 cores | 600 cores |
|---|---|---|
| Supply air, Base to Optimised | 18.0 to 25.3 C | 18.0 to 25.2 C |
| Hottest rack inlet | 20.3 to 27.0 C | 20.5 to 27.0 C |
| Total (BT + cooling), kW | 26.68 to 22.66 (-15.1%) | 32.59 to 24.83 (-23.8%) |

**D. GPU sharing with idle servers off** (10 or 20 jobs, 1 GPU requested each; GPU servers kW):

| | Base | Idle off | Realistic sharing |
|---|---|---|---|
| 20 jobs | 4.39 | 2.73 (-37.8%) | 3.02 (-31.3% power, -25.9% energy) |
| 10 jobs | 3.66 | 1.26 (-65.7%) | 2.24 (-39.0% power, -34.2% energy) |

"Realistic" follows the literature (EaCO, Helios CES, WattWiser): at most 3 jobs per GPU, +7.8% runtime for shared jobs, one spare server on, 5-minute boot.
"Idle off" is a theoretical maximum.

**E. Node power-off study** (`xgb_cooling_bitnet_room/node_off_bitnet*.json`): switching idle CPU/GPU servers to a 10 W standby saves 66% of total power at 20% utilisation, 43% at 50% and about 9% at 90% (no headroom). The saving comes from powering servers off, not from the XGBoost model (basic and extended behave the same).

**F. Extended-XGBoost cooling optimisation:** gains from the Bitnet room reduced-order model applied to the new room: total -6.2% (chiller only), -9.4% (mild free cooling), -5.0% (cold); only -1.0% if the supply temperature is held at 18 C. About 90% of the gain comes from raising the supply temperature.

**G. Formula-based variant** (`placement/eawa_formula_xgb.py`): ECO-SERVERPOWER formula from ECO-Qube D2.5 plus XGBoost; exploratory, superseded by A.

## 6. How to reproduce

All paths below are relative to `simulations/`; run the commands from there.

**Inventory from NetBox (optional; `data/devices_bitnet.json` is already shipped):** start the stack (section 3), then run `python3 netbox_tools/export_devices.py`. It reads the keys from the root `.env` and rebuilds the inventory from site `idt-bitnet` ("Bitnet odasi", racks K1-K4); for the 94 devices with a power draw the content and order match the shipped file.

Python 3.10+ with `numpy`, `pandas`, `xgboost` and `scikit-learn`. Docker is needed only to rerun OpenFOAM (`opencfd/openfoam-default:2412`).

```
# GPU simulation and pages
python3 gpu/gpu_share.py                         # writes data/gpu_share.json
python3 build/build_pages.py                     # rebuilds app/pages/bitnet_cooling.html and app/pages/bitnet_gpu.html

# Real-data XGBoost and new-room placement (Bitnet room IPMI dataset in datasets/, see section 8;
# ECO_DATA overrides its path)
python3 placement/build_table.py                 # builds placement/table.pkl
python3 placement/xgb_real.py                    # leave-one-test-out validation (table A)
C=200 python3 placement/newroom_placement.py     # and C=600; writes data/newroom{C}.json

# Cooling energy from the shipped OpenFOAM results
python3 cooling_cfd/cooling_energy.py            # writes data/cooling_opt.json

# Node-off study on the new inventory
cd xgb_cooling_bitnet_room && PLANT=mech OUT=node_off_bitnet_mech.json python3 node_off_bitnet.py
```

Rerunning OpenFOAM (about 2 minutes per case with 8 cores):

```
cd cooling_cfd
python3 make_bitnet_case.py  --name base --t-supply 18   --iters 6000
python3 make_bitnet_case.py  --name ext  --t-supply 28.5 --power-scale 1.02609 --iters 6000
python3 make_bitnet_case2.py --name b200 --t-supply 18   --iters 6000 --rack-kw 5.882 5.179 5.487 3.412
python3 make_bitnet_case2.py --name b600 --t-supply 18   --iters 6000 --rack-kw 5.733 8.040 5.653 4.967
python3 make_bitnet_case2.py --name o200_s --t-supply 25.3 --iters 6000 --rack-kw 5.187 4.749 5.119 3.109 --off c3
python3 make_bitnet_case2.py --name o600_s --t-supply 25.2 --iters 6000 --rack-kw 5.187 5.179 6.400 3.109 --off c3
./run_cases.sh base ext b200 b600 o200_s o600_s  # Docker run + field export to fields/
```
`--rack-kw` gives the heat of racks K1..K4 in kW. The cases `o200_27` and `o600_27` were first trials at 27 C supply (hottest inlet 28.7 C), then lowered to 25.3/25.2 C.

## 7. Assumptions and limits

1. **No measurement in the new room.** Models are learned on the Bitnet room IPMI dataset's OCP servers (56 logical CPUs, 24 servers) and scaled to each server of the new room by its rated power (0.94 x NetBox maximum draw).
2. **NetBox values:** `cpu_cores`, `gpu_count` and `idle_power_w` are labelled assumptions. Much of the 200/600-core gain comes from the ProLiant RL300 (128 cores, 520 W, about 3.8 W per core): in a run without the RL300 servers the CPU-server gain fell from 16% to 9% (200 cores) and from 30% to 18% (600 cores).
3. **Hyper-threading:** the Bitnet room fit has a step of about 100 W at 50% load; it was removed (power may not fall as load rises). RL300 is assumed to be Ampere without SMT (not verified) and gets a linear power curve.
4. **Cooling:** chiller COP = 3.0 + 0.15 x (T_supply - 18) is an assumption and drives most of the cooling saving. Cooler fan power uses the fan affinity law. Extra server fan power at a warmer inlet is not modelled, and the Bitnet room IPMI data does not cover 18 C inlets.
5. **OpenFOAM:** rack delta-T of 15 K and an open roof gap at x = 0-0.3 m are assumptions. Residuals reached about 2.5e-3, not the 1e-4 target. The mesh is 0.1 m.
6. **GPU:** real use of a requested GPU is assumed to be 30%. GPU types are treated as equal in the idle-off column. Sharing interference is only represented by the +7.8% runtime of the realistic case.
7. **Known data problems in the ECO-Qube sources:** the Test 4 ECO-EAWA core list does not match the measured power (the loaded servers are 8, 11, 12 and 22; it was re-aligned in `build_table.py`), and the report labels for Test 6 are swapped (the row called Random is the consolidated ECO-EAWA run).
8. The XGBoost models are trained on a small sample (288 points; only 8 between u = 0.5 and 0.75), so the curve shape in that range is poorly supported.

## 8. Data and sources

- **Bitnet room IPMI dataset** (ECO-Qube): expected at `simulations/datasets/eco-cube-ai4sec-main/` (measurements in `data_retrieval/data/Test1..Test6`, the owner's AI notebooks in `ai_tests/`). Third-party data: it is **not** included in this repository and must not be redistributed without the owner's consent. It holds 12 runs (6 tests x ECO-EAWA/Random), 32 servers, 15 minutes at 10 s sampling.
- Core distributions per test come from ECO-Qube D2.5/D4.4 (Tables 14-28).
- NetBox export of the Bitnet room: `data/devices_bitnet.json` (name, rack, U position, model, rated power, cores, GPUs, idle power).
- APC InRow ACRC301S: up to 40 kW cooling, 1.51 m3/s airflow, 805 W fan power at maximum (manufacturer pages; the 40 kW is a headline figure).
- Literature used for the realistic GPU case: EaCO (arXiv 2412.08294), Helios cluster energy saving (arXiv 2109.01313), WattWiser (NSF PAR 10488323).

## Licence

This project is licensed under the [MIT License](LICENSE).

Third-party code: Oxigraph 0.4.11 in `demo/vendor/oxigraph-0.4.11/` and `app/pages/ontology/vendor/oxigraph-0.4.11/`,
licensed MIT OR Apache-2.0 (see [`demo/vendor/oxigraph-0.4.11/NOTICE.md`](demo/vendor/oxigraph-0.4.11/NOTICE.md)).
three.js (MIT) is loaded from a CDN. NetBox, PostgreSQL, Redis, Prometheus and Grafana run from their official images
under their own licences.
