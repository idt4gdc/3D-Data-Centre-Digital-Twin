# IDT ontology — Turtle / OWL files (v0.2, draft)

Source: [`../docs/schema-specification.md`](../docs/schema-specification.md) (v0.2). These files are the
machine-readable form of that specification. A Turkish version of this page is in [`README.tr.md`](README.tr.md).

| File | Content |
|---|---|
| `idt-ontology.ttl` | OWL 2 schema: classes, object and datatype properties, quantity properties, annotation properties |
| `idt-vocab.ttl` | SKOS concept schemes (including evidence kind), observable property catalogue (`op:`), reference individuals for algorithms, tasks, evaluation measures, hyperparameters and procedures, provenance documents (`doc:`), local units |
| `idt-shapes.ttl` | SHACL rules (schema specification §12, rules 1–17) |
| `idt-examples.ttl` | Example data that shows the patterns (Bitnet K1/K4, K4-U25, emission factors, FPGA model, GPU pool, D3.6 Table 17b batch benchmark) |

All labels, definitions and comments are given in both Turkish (`@tr`) and English (`@en`).

## Design decisions

- **Alignment:** `rdfs:subClassOf` is stated only for core classes of SOSA, PROV-O, ML-Schema, QUDT and OWL-Time.
  Brick and OPC UA DI matches are **candidates**, so they are recorded as `idt:alignmentCandidate` annotations, not
  as logical axioms.
- **External ontologies are not `owl:imports`-ed.** The external terms used are only declared. When working with a
  reasoner, load SOSA, PROV-O and ML-Schema separately.
- **Values with units** are `qudt:QuantityValue` nodes, linked through sub-properties of `idt:hasQuantity`. The
  evidence kind and provenance sit on that node. For SHACL to see them, the nodes must be typed explicitly with
  `a qudt:QuantityValue`.
- **`idt:locatedIn` is not functional:** because of its property chain (`mountedIn ∘ locatedIn`), OWL 2 DL does not
  allow it to be functional. Its uniqueness is checked with SHACL. `idt:mountedIn` is itself defined by the chain
  `hasMounting ∘ inRack`.
- **SKOS qualifiers** (`idt:evidenceKind`, `idt:phase` …) are grouped under `idt:conceptQualifier`; their range is
  `skos:Concept`. `idt:EvidenceKind` names the concepts of the evidence scheme and is the range of `idt:evidenceKind`.

## Validation status

- **Parsing:** all four files parse without errors (N3.js 1.17.2 and Oxigraph 0.4.11).
- **Consistency:**
  - Every `idt:` term used in the vocabulary and the examples is declared in the schema.
  - Every schema term has `@tr` and `@en` labels.
  - Every concept, `op:`, `doc:`, `ref:` and `proc:` term used is defined in the vocabulary.
  - The examples have no domain or range violations.
- **Not done yet:**
  - **The SHACL rules have not been run.** They should be tested with a SHACL engine (for example pySHACL or Apache
    Jena SHACL); so far they were reviewed by hand against the example data.
  - **No consistency check with an OWL reasoner** (for example HermiT in Protégé).
  - **QUDT unit IRIs** should be verified against the QUDT release that will be used.

Example validation command (with pySHACL installed):

```bash
pyshacl -s idt-shapes.ttl -e idt-ontology.ttl -i rdfs -a idt-examples.ttl
```

Note: `-a` enables SHACL-AF rules (rule 10, PSU redundancy). For the concept schemes to be visible, merge
`idt-vocab.ttl` into the data graph (in pySHACL, by combining it with the example file).
