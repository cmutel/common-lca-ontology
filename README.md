# Common LCA Ontology

Is there a common ontology underlying the data formats used in life cycle assessment (LCA)?

This project compares five LCA data exchange formats:

- **eILCD**: the extended ILCD format, used by the European Platform on LCA, the Environmental Footprint, and ILCD-based databases
- **ecoSpold 1**: the format of ecoinvent v1–v2
- **ecoSpold 2**: the format of ecoinvent v3
- **olca-schema**: the openLCA JSON-LD data model
- **TIDAS**: the TianGong LCA Data System, a JSON Schema format derived from ILCD

The **BONSAI core ontology** (Ghose et al. 2021) is mapped alongside them as a
reference ontology. It is not an exchange format and no data is published in
it, so it has a schema view only.

We look at each format in two ways:

1. **What the schema says:** the entities, fields, types, cardinalities, identifiers, and controlled vocabularies each format defines.
2. **How the format is actually used:** which fields are populated in real-world datasets, and how. Schemas can be much richer than practice. ILCD, for example, has extensive documentation fields, but few data providers use the full format.

Combining the two lets us separate the **core concepts** that every format has and every data provider uses from **format-specific** and **paper-only** features. That separation is the basis for a proposed common ontology and for crosswalks between the formats.

## Directory layout

`literature/` and `software/` hold third-party material. They are kept
locally and are not in the git repository. `AGENTS.md` gives the source
and version of each item.

```
.
├── AGENTS.md                  # Instructions for AI agents working in this repo
├── README.md                  # This file
├── scripts/                   # Analysis code (e.g. compare_tidas_eilcd.py)
├── results/                   # One subdirectory per analysis: generated output
│   │                          #   (CSV, JSON) plus a hand-written conclusions.md
│   ├── tidas_vs_eilcd/        # TIDAS vs. eILCD schema comparison
│   └── ilcd_usage/            # Usage lens for ILCD processes and flows: field survey,
│                              #   information metrics, join to the common schema
├── literature/                # Papers and reference documents
│   ├── Documentation ECS2 to ILCD.pdf
│   └── Ghose et al. 2021 (J. Ind. Ecol.): core ontology for LCSA on the Semantic Web
└── software/                  # Third-party schemas, docs, and tools (read-only)
    ├── eILCD-SDK_v2.1.1/      # eILCD: life cycle model + common XSDs (schemas/),
    │                          #   docs (doc/), sample datasets (ILCD/)
    ├── documentation_on_ecospold2_format.v1.0.13/
    │                          # ecoSpold 2: format description, XSDs, master data schemas
    ├── pyecospold/            # Partial copy of the pyecospold library: ecoSpold 2 XSDs
    │                          #   (pyecospold/schemas/v2/) and test data (data/)
    ├── olca-schema/           # openLCA schema: type definitions in yaml/, examples/, docs/
    ├── bonsai-ontology/       # BONSAI core ontology (Turtle, core/ontology_v0.2.ttl)
    ├── tidas/                 # TIDAS specification website (docs in content/docs/)
    └── tidas-toolkit/         # `tidas` Rust CLI; assets/ holds the pinned TIDAS JSON
                               #   Schemas (assets/tidas/) and the full ILCD 1.1 XSD
                               #   set (assets/eilcd/)
```

Our own work:

```
├── inventories/   # Per-format field inventories extracted from the schemas
│                  #   (scripts/extract_inventories.py); _vendor/ holds the ecoSpold 1 XSDs
├── mappings/      # Crosswalks to the common schema: rules/ (hand-written rules,
│                  #   conventions, gap notes) and <format>_to_common.csv (generated)
├── ontology/      # Draft common schema and its design rationale (common_schema.md)
└── data/          # (planned) real-world datasets for usage analysis (licensed data git-ignored);
                   #   the ILCD corpus and its extracted values are kept outside the repo,
                   #   see results/ilcd_usage/README.md
```

## Conventions

- Schema elements are referenced by path (XPath or JSON property path) together with the schema version.
- Every usage statistic states the datasets it was computed from.
- Third-party material in `software/` and `literature/` is never modified. Licensed data (e.g. ecoinvent) is not committed; only aggregate, license-compatible results are.
