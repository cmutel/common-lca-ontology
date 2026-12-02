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

## Where things stand

This is work in progress.

- **Common schema:** a LinkML schema in [`ontology/common_schema.yaml`](ontology/common_schema.yaml) with its rationale in [`ontology/common_schema.md`](ontology/common_schema.md), built on the BONSAI core ontology and on W3C vocabularies (DCAT, PROV-O, SKOS). It includes concepts from Brightway's graph schema ([`bw_interface_schemas`](https://github.com/brightway-lca/bw_interface_schemas)): functional flows and a calculation profile. Section 17 summarises how much of each format it covers.
- **Crosswalks:** every field of every format is mapped to the common schema, or recorded as structural, unmapped or dropped with a reason. The hand-written rules are in `mappings/rules/`; `mappings/<format>_to_common.csv` is generated from them.
- **Schema lens:** field inventories for all six schemas (`inventories/`), and a TIDAS vs. eILCD comparison (`results/tidas_vs_eilcd/`).
- **Usage lens:** done for ILCD process and flow data sets only (10,259 processes and 134,700 flows from 10 providers; [`results/ilcd_usage/`](results/ilcd_usage/)). The schema applies it. ecoSpold and olca data have not been surveyed yet.
- **Side study:** lineage records from the Brightcon 2026 hackathon, compared with OpenLineage (`results/lca_lineage_openlineage/`).

Every result folder has a `conclusions.md` or `assessment.md` with the findings and their provenance.

## Reproducing the results

The scripts are Python. Run them with `uv run scripts/<name>.py`: those with third-party dependencies declare them inline (PEP 723), and the rest need only the standard library. Most of them read the third-party schemas in `software/`, which are not in this repository; `AGENTS.md` lists where to get each one and which version.

| Script | Reads | Writes |
|---|---|---|
| `compare_tidas_eilcd.py` | TIDAS and ILCD schemas | `results/tidas_vs_eilcd/` |
| `extract_inventories.py` | ecoSpold 1/2, olca-schema, BONSAI schemas | `inventories/` |
| `apply_mappings.py` | `ontology/common_schema.yaml`, inventories, `mappings/rules/` | `mappings/<format>_to_common.csv`, `results/mapping_coverage.csv`, `results/schema_usage.csv` |
| `mapping_stats.py` | generated mappings | the tables in section 17 of the schema (printed, pasted by hand) |
| `ilcd_information_content.py` | extracted ILCD values (kept outside the repository) | `results/ilcd_usage/information_content.csv`, calibration files |
| `ilcd_usage_join.py` | ILCD usage results, eILCD mapping | `results/ilcd_usage/eilcd_fields.csv`, `common_targets.csv` |
| `validate_openlineage_events.py` | example events, OpenLineage schemas (downloaded) | validation report on screen |
| `build_example.py` | one BAFU 2026 v1 ecoSpold 1 file (not in the repository) | `examples/bafu_2026_v1/cogen_heat_jakobsberg.yaml` |
| `build_docs.py` | `ontology/common_schema.yaml` and `.md`, generated mappings, `results/schema_usage.csv`, ILCD usage results, the example (validated) | `build/linkml/common_schema.owl.ttl`, `build/docs/`, `build/mkdocs.yml` |

`apply_mappings.py`, `mapping_stats.py` and `ilcd_usage_join.py` need only the files in this repository.

### Documentation site

A browsable site with the whole schema on one page ("Schema at a glance":
class hierarchy, a class diagram per section, every class with its
fields), and one page per schema section and per class: fields,
crosswalks from every format (schema-derived) and ILCD usage (usage-derived).
`.github/workflows/docs.yml` builds it and deploys it to GitHub Pages. To
build it locally:

```
uv run scripts/build_docs.py                    # OWL and Markdown in build/
uvx zensical build -f build/mkdocs.yml          # site in build/site/
uvx zensical serve -f build/mkdocs.yml          # or preview at http://localhost:8000
```

Site settings are in `docs_src/mkdocs.yml`. The site is built with
[Zensical](https://zensical.org), the successor to Material for MkDocs, which
reads the same configuration.

## Directory layout

`literature/` and `software/` hold third-party material. They are kept
locally and are not in the git repository. `AGENTS.md` gives the source
and version of each item.

```
.
├── AGENTS.md                  # Instructions for AI agents working in this repo
├── README.md                  # This file
├── LICENSE                    # MIT, for our own work (see below)
├── scripts/                   # Analysis code (e.g. compare_tidas_eilcd.py)
├── results/                   # One subdirectory per analysis: generated output
│   │                          #   (CSV, JSON) plus a hand-written conclusions.md
│   ├── tidas_vs_eilcd/        # TIDAS vs. eILCD schema comparison
│   ├── lca_lineage_openlineage/  # Brightcon 2026 lineage records vs. OpenLineage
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
├── examples/      # Worked example: one BAFU 2026 v1 dataset in the common schema (BAFU terms of use, not MIT)
├── mappings/      # Crosswalks to the common schema: rules/ (hand-written rules,
│                  #   conventions, gap notes) and <format>_to_common.csv (generated)
├── ontology/      # Draft common schema (common_schema.yaml, LinkML) and its rationale (common_schema.md)
└── data/          # (planned) real-world datasets for usage analysis (licensed data git-ignored);
                   #   the ILCD corpus and its extracted values are kept outside the repo,
                   #   see results/ilcd_usage/README.md
```

## Conventions

- Schema elements are referenced by path (XPath or JSON property path) together with the schema version.
- Every usage statistic states the datasets it was computed from.
- Third-party material in `software/` and `literature/` is never modified. Licensed data (e.g. ecoinvent) is not committed; only aggregate, license-compatible results are.

## License

Our own work in this repository (scripts, inventories, mappings, the common
schema and the results) is released under the [MIT License](LICENSE).

The third-party material is not covered by it. The worked example in
`examples/bafu_2026_v1/` is a converted BAFU dataset, shared under BAFU's
terms of use (see its `README.md`). The ecoSpold 1 XSDs in
`inventories/_vendor/` keep their upstream license (source in their
`PROVENANCE.md`). `software/` and `literature/` are not distributed with this
repository. The field inventories and mappings describe third-party schemas
and quote their element names, and the ILCD usage results are aggregate
statistics computed from published data sets. No data set contents are included.
