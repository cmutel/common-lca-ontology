# AGENTS.md

Guidance for AI coding agents (and other automated tools) working in this repository.

## What this project is

A research project asking: **can we find a common ontology for the data schemas used in life cycle assessment (LCA)?**

We compare five exchange formats:

| Format | Schema technology | Where its definition lives in this repo |
|---|---|---|
| eILCD (extended ILCD, SDK v2.1.1) | XML / XSD | `software/eILCD-SDK_v2.1.1/schemas/`, docs in `.../doc/` |
| ecoSpold 1 | XML / XSD | `inventories/_vendor/ecospold1_xsd/` (from upstream pyecospold; the copy in `software/pyecospold/` has only `XmlNamespace.xsd`) |
| ecoSpold 2 | XML / XSD | `software/documentation_on_ecospold2_format.v1.0.13/`, `software/pyecospold/pyecospold/schemas/v2/` |
| olca-schema (openLCA) | JSON-LD, defined in YAML | `software/olca-schema/yaml/` |
| TIDAS (TianGong LCA Data System) | JSON Schema, ILCD-derived | `software/tidas-toolkit/assets/tidas/schemas/`, docs in `software/tidas/content/docs/` |

The analysis has **two equally important lenses**:

1. **Schema (normative):** what each format *specifies*: entities, fields, cardinalities, types, controlled vocabularies, identifiers, and semantics given in the official documentation.
2. **Usage (empirical):** how each format is *actually populated* in real datasets. For example, ILCD is very expressive, but most published datasets fill only a small fraction of its documentation fields. A field that exists in the schema but is essentially never used carries a different weight for a common ontology than a field that is always present.

The eventual output is a proposed shared conceptual model, plus crosswalks from each format to it. It should say which concepts are core (used everywhere), which are format-specific, and which exist on paper only.

Two format lineages matter when comparing:

- ILCD → eILCD and TIDAS. TIDAS is ILCD 1.1 serialized as JSON, with stricter constraints; see `results/tidas_vs_eilcd/conclusions.md`. Vellum is a third ILCD descendant, but a profile rather than a separate format (see below).
- ecoSpold 1 → ecoSpold 2.

olca-schema is a separate, software-driven model, but openLCA imports and exports all the others.

The **BONSAI core ontology** (Ghose et al. 2021; Turtle in `software/bonsai-ontology/core/`) is a sixth schema, but a *reference ontology*, not an exchange format. The common schema is built on it. It is mapped like the formats (`mappings/rules/bonsai.csv`) but kept out of the cross-format counts. No one publishes LCA data in BONSAI, so it has no usage lens. Similarities within a lineage are inherited, so they are weaker evidence of a shared ontology than similarities across lineages.

## Ground rules

- **Keep "the schema says" separate from "the data shows".** When writing notes, tables, or code, label every claim as schema-derived or usage-derived. Never infer usage from the schema or vice versa.
- **Cite precisely.** Refer to schema elements by their path (XPath for XML formats, JSON property path for olca-schema and TIDAS), and state the schema version. Example: `processDataSet/processInformation/dataSetInformation/common:UUID` (eILCD SDK 2.1.1).
- **`software/` and `literature/` are read-only.** They contain third-party code, schemas, sample data, and papers. Don't edit, reformat, or "fix" anything there. Put our own work in the top-level directories described in `README.md`.
- **Record provenance.** Any usage statistic must say which datasets it was computed from: database, version, number of datasets, and any sampling or filtering. New third-party material needs a note of its source URL, version or commit, and retrieval date.
- **Mind licensing.** Some LCA databases (e.g. ecoinvent) have restrictive licenses. Do not commit licensed dataset contents. Commit only derived, aggregate statistics, and only where the license allows it. The one exception is `examples/bafu_2026_v1/`: a single converted BAFU dataset, shared as Modified Data under BAFU's terms of use (not MIT), with the changes listed in its `README.md`. Keep any further examples to that standard.
- **Be careful with domain terminology.** The formats use overlapping words with different meanings, for example "process" vs. "activity", "exchange", "flow", "reference product", "elementary flow", "flow property", "unit group", and "parameter". Don't assume two fields with the same name mean the same thing. Establishing equivalence is the point of this project.
- **Don't guess.** If a schema detail is uncertain (versions, optionality, extension mechanisms), check the source files or flag it as an open question instead of stating it as fact.

## Notes on the third-party material

- `software/eILCD-SDK_v2.1.1/ILCD/` holds example ILCD datasets (processes, flows, flow properties, unit groups, contacts, sources, a life cycle model). They show how the format is filled in, but they are samples, not a usage corpus.
- `software/pyecospold/` is an incomplete copy of a Python library for reading and writing ecoSpold 1 and 2: it has the ecoSpold 2 XSDs and test data (`data/v1`, `data/v2`) but no Python code and no ecoSpold 1 XSDs. The ecoSpold 1 XSDs are vendored in `inventories/_vendor/ecospold1_xsd/` (see its `PROVENANCE.md`).
- `software/tidas/` is the TIDAS documentation site.
- `software/tidas-toolkit/` is the Rust `tidas` CLI (conversion, validation). `assets/tidas/schemas/` holds the pinned TIDAS JSON Schemas (version in `assets/spec/spec-pin.json`), and `assets/eilcd/schemas/` holds the full ILCD 1.1 XSD set. The eILCD SDK folder has only the life cycle model XSD and the common XSDs. `contracts/` holds schemas for the tool's own reports, not for LCA data.
- `software/tidas-sdks/` holds the TIDAS SDKs (https://github.com/tiangong-lca/tidas-sdks): Python `tidas-sdk` 0.2.16 in `sdks/python/` and TypeScript `@tiangong-lca/tidas-sdk` 0.4.1 in `sdks/typescript/`. Both bundle TIDAS spec 0.2.3 (pin in `scripts/ci/tidas-spec-pin.json`). Their schemas (`sdks/python/src/tidas_sdk/schemas/`, `sdks/typescript/src/runtime-assets/tidas/schemas/`) are byte-identical to those in `tidas-toolkit`. The TypeScript SDK also has Chinese-language schemas in `schemas_zh/`. The local copy has no commit recorded.
- `software/vellum/` is Vellum (Cauldron Solutions, BSD-3), a fork of the ILCD 1.1 XSDs (Build 983) that makes targeted fixes driven by usage. `vellum-schemas/` holds the modified XSDs, `ilcd-schemas/` the unmodified ILCD baseline it forked from, and `tests/` holds pytest checks for each change. Treat it as an ILCD profile alongside TIDAS and EF, not as a sixth format. Things to know:
  - Its `readme.md` contains a usage survey of published ILCD data: 10,259 processes, 134,700 flows and 1,212 flow properties from 10 providers, retrieved May 2025. This is the same corpus and survey as our ILCD usage lens in `results/ilcd_usage/` (bw_ilcd field survey, see its `README.md`), so cite the numbers from there, with their provenance, rather than from the Vellum readme.
  - TIDAS and Vellum go in opposite directions. TIDAS makes ILCD's recommended documentation fields required; Vellum relaxes the schema to match practice and fixes field types. Apart from the CAS pattern, their changes don't overlap.
  - The `vellum-schemas/` XSDs don't compile as XSD 1.0 (`xmllint`). Three errors: `minOccurs`/`maxOccurs` on the global `synonyms` element, `targetNamespace` on the local `unitName` attribute, and a complex `GIS` type used as an attribute type. The tests pass only because they load the schemas as XSD 1.1 in lax mode.
  - The readme says every Vellum document is valid ILCD. That doesn't hold for the `synonyms` and `GIS` changes.
  - Its bundled ILCD copy still has the old 6-digit CAS pattern, but the toolkit's current ILCD bundle already uses `[0-9]{2,7}`.
  - Provenance: upstream is presumably `github.com/cauldron/vellum` (linked from its readme). The copy here has no commit or version information; record the commit when it is next updated.
- `software/bonsai-ontology/` is a git clone of https://github.com/BONSAMURAIS/ontology at commit `482fe241f74548a5e26faea3f44f186975fc04b9` (2022-04-12), retrieved 2026-10-20. `core/ontology_v0.2.ttl` is BONSAI core v0.2 (2022-03-15), the version Ghose et al. (2021) cite; `ontology_v0.1.ttl` is kept for history. The repository is BSD 3-Clause, but the Turtle header declares CC BY 3.0. Known defects are listed in `mappings/rules/bonsai_gaps.md`.
- The TIDAS repositories contain their own `AGENTS.md` files. Those are meant for contributors to those projects and don't apply here.

## Working conventions

- Analysis code: Python preferred; keep scripts small and re-runnable.
- Mappings and field inventories: plain-text tabular formats (CSV/TSV) or YAML, so they diff well.
- Ontology drafts: a standard serialization (e.g. Turtle/OWL or LinkML), with prose rationale alongside.
- Notes and findings: Markdown.
