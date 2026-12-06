# IDT Ontology

> Part of the [3D Data Centre Digital Twin](README.md). This page covers the ontology and its Query Lab only.

An OWL 2 ontology for the **IDT digital twin** of a small edge data centre, developed in the iDT4GDC project.
It describes every value the IDT demo shows or uses — the room, racks, devices, power and cooling equipment,
telemetry, scenarios and simulation studies, and AI inference workloads — and records, for **each value**, its unit,
its evidence kind (measured, modelled, assumed, reference …) and the document it comes from.

**Status:** draft, version 0.2. The namespace `https://w3id.org/idt4gdc/` is a proposal and is not registered yet.

**Try it:** the [Query Lab](demo/) runs SPARQL queries against the ontology and its example data directly in the
browser (see [Query Lab](#query-lab) below).

---

## Repository layout

| Path | Content |
|---|---|
| [`ontology/idt-ontology.ttl`](ontology/idt-ontology.ttl) | OWL 2 schema: 113 classes, 247 object properties, 88 datatype properties |
| [`ontology/idt-vocab.ttl`](ontology/idt-vocab.ttl) | 37 SKOS concept schemes (including the evidence-kind vocabulary), 93 observable properties, reference individuals (algorithms, tasks, evaluation measures, procedures), source documents, local units |
| [`ontology/idt-shapes.ttl`](ontology/idt-shapes.ttl) | 17 SHACL validation rules |
| [`ontology/idt-examples.ttl`](ontology/idt-examples.ttl) | Example instances: the Bitnet room, racks K1/K4, server K4-U25, emission factors, an FPGA model, a GPU pool, and the D3.6 Table 17b batch benchmark |
| [`ontology/README.md`](ontology/README.md) | Design decisions and validation status of the Turtle files |
| [`docs/schema-specification.md`](docs/schema-specification.md) | Full schema specification: competency questions, modelling patterns, every class, property and vocabulary with its source, SHACL rules, open decisions |
| [`docs/data-inventory.md`](docs/data-inventory.md) | Data inventory: every value the IDT demo shows or uses, with type, unit, formula and evidence kind |
| [`docs/tr/`](docs/tr/) | Turkish originals of both documents ([`ontoloji-sema-taslagi.md`](docs/tr/ontoloji-sema-taslagi.md), [`ontoloji-veri-envanteri.md`](docs/tr/ontoloji-veri-envanteri.md)) |
| [`demo/`](demo/) | IDT Ontology Query Lab: a static web page with an in-browser SPARQL engine |

All documentation is available in English and Turkish. Every ontology term carries Turkish and English labels,
definitions and comments (`@tr`, `@en`).

## Design in brief

- **One pattern for every value.** Telemetry is never a fixed attribute: it is a `sosa:Observation` with a feature of
  interest, an observed property, a `qudt:QuantityValue` result and the sensor or modelling procedure that produced it.
  Long-lived series are `idt:TimeseriesPoint`s that link an entity to its telemetry store.
- **Provenance per value.** Every quantity carries `idt:evidenceKind` (one SKOS scheme of ten kinds with sub-kinds)
  and, for assumed or reference values, `prov:wasDerivedFrom` a source document plus `idt:sourceLocator`
  (for example "Table 17b").
- **Real, simulated, hypothetical and partner assets are kept apart** (`idt:realizationKind`, `idt:representsReal`).
- **Physical twin:** site, building, room, aisle, rack, device, component, mounting (with U position), power path
  (`feeds` chain from UPS to PSU), redundancy groups, cooling units, energy meters.
- **AI studies:** models, algorithms, datasets and evaluations follow ML-Schema; benchmarks are
  `idt:PerformanceMeasurement`s on an `idt:ExecutionConfiguration` (processor + runtime + call path).

### Standards reused

| Standard | Used for | Link |
|---|---|---|
| W3C SOSA/SSN | Observations, sensors, procedures | https://www.w3.org/TR/vocab-ssn/ |
| W3C PROV-O | Provenance | https://www.w3.org/TR/prov-o/ |
| QUDT | Units and quantity values | https://qudt.org/ |
| W3C SKOS | Controlled vocabularies | https://www.w3.org/TR/skos-reference/ |
| ML-Schema | Models, datasets, evaluations | https://www.w3.org/community/ml-schema/ |
| W3C OWL-Time | Time windows | https://www.w3.org/TR/owl-time/ |
| Brick Schema | Alignment candidates only (`idt:alignmentCandidate`) | https://brickschema.org/ |

### Related ontologies that informed version 0.2

| Ontology | What we took | Link |
|---|---|---|
| Mapped Datacenter Ontology | Timeseries points, energy meters, space types | https://docs.mapped.com/ontology/domain/datacenter |
| WattSchema Core v1.0 | Power paths, redundancy, electrical phases | http://wattschema.org/news/white-paper/ |
| devops-infra Data Center Ontology (UPM) | Location, time zone, minimal network layer | https://oeg-upm.github.io/devops-infra/ontology/data-center/index-en.html |
| Khan and Bartolini, Unified ODA Ontology (2025) | Compute pools, job lifecycle | https://arxiv.org/abs/2507.06107 |
| Suman et al., ODAbler, ICPE '24 Companion | Operational data analytics with simulation | https://doi.org/10.1145/3629527.3652897 |

## Query Lab

`demo/` is a static page: no server-side code. It loads the three Turtle files from `ontology/` into
[Oxigraph](https://github.com/oxigraph/oxigraph) 0.4.11 compiled to WebAssembly, which runs in a Web Worker so a slow
query never freezes the page (queries stop after 10 seconds). It comes with ten example questions, including:

- Where is each device installed? (rack, U position, room, site)
- Which values are assumed or cited, and from which document?
- Does batching make the GPU more efficient than the KV260? (D3.6 Table 17b)

The engine does **no OWL reasoning**: inferred links such as `idt:mountedIn` are followed through property paths.

### Publish it with GitHub Pages

1. In the repository, open **Settings → Pages**.
2. Under **Build and deployment**, choose **Deploy from a branch**, branch `main`, folder `/ (root)`, and save.
3. After a minute the Query Lab is live at `https://<user>.github.io/<repository>/demo/`.

### Run it locally

The page must be served over HTTP (opening the file directly does not work, because browsers block Web Workers and
file reads on `file://`). From the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\demo\serve.ps1
```

or, with Python installed: `python -m http.server 8766`. Then open http://localhost:8766/demo/.

## Example query

```sparql
PREFIX idt: <https://w3id.org/idt4gdc/ontology#>

SELECT ?device ?rack ?uPosition ?room ?site
WHERE {
  ?d a idt:Device ; idt:identifier ?device ; idt:hasMounting ?m .
  ?m idt:inRack ?r ; idt:uPosition ?uPosition .
  ?r idt:identifier ?rack ; idt:locatedIn ?rm .
  ?rm idt:identifier ?room .
  OPTIONAL { ?s idt:hasRoom ?rm ; idt:identifier ?site . }
}
```

## Validation status

- All four Turtle files parse (N3.js and Oxigraph); every `idt:` term used in the vocabulary and examples is declared
  in the schema, and every schema term has Turkish and English labels.
- **Not yet done:** running the SHACL rules with a SHACL engine, checking consistency with an OWL reasoner, and
  verifying QUDT unit IRIs against a chosen QUDT release. For example, with pySHACL
  (merge `idt-vocab.ttl` into the data graph so the vocabularies are visible):

```bash
pyshacl -s ontology/idt-shapes.ttl -e ontology/idt-ontology.ttl -i rdfs -a ontology/idt-examples.ttl
```

## Licence

This project is licensed under the [MIT License](LICENSE).

Third-party code in `demo/vendor/oxigraph-0.4.11/` is Oxigraph, licensed MIT OR Apache-2.0
(see [`demo/vendor/oxigraph-0.4.11/NOTICE.md`](demo/vendor/oxigraph-0.4.11/NOTICE.md)).
