# Brightcon 2026 lca-lineage: lineage schemas and OpenLineage compliance

## Provenance

- **Source:** <https://github.com/Depart-de-Sentier/brightcon-2026-material/tree/main/hackathon/lca-lineage>, commit `794d90f2c2dbb90f0c56ba8cc527fa1494aa8ef6` (2026-10-08), retrieved 2026-10-20. I downloaded the code, docs and mapping files, the export `manifest.json`, one migration report, the first 300 kB of each audit JSONL file, `MasterData/Context.xml` and one exported `.spold` file. I didn't download the raw EcoSpold 1 files or the PDF reports.
- **OpenLineage reference:** core spec `2-0-2` (<https://openlineage.io/spec/2-0-2/OpenLineage.json>), facet schemas from `OpenLineage/OpenLineage` `main` (latest release 1.54.0), and `website/docs/spec/naming.md`, all retrieved 2026-10-20.
- **Files in this folder:**
  - `extracted_schemas.yaml`: every lineage record type, with fields, the file that writes it, and whether it was confirmed in committed output (`observed`) or read only from code (`code`).
  - `openlineage_crosswalk.csv`: field-by-field mapping to OpenLineage.
  - `example_events/`: the two OpenLineage events from the hackathon docs. `scripts/validate_openlineage_events.py` validates them.

## 1. What the folder contains

The hackathon declared **no lineage schema**. `schemas/candidates/` and `examples/` contain only placeholder READMEs. The one explicit standard is OpenLineage, and it appears only in `docs/how_to_openlineage.md`. That page describes setting up Marquez and gives two RunEvents written by hand and sent with `curl`. No code in the folder emits OpenLineage events: a search for `openlineage`, `runId` and `marquez` finds only three Markdown files.

What does exist is a detailed lineage practice, built ad hoc into the BAFU 2026 repair → map → export pipeline. It produces 12 record types that are effectively schemas, at three levels:

| Level | Record type | Written by | Evidence |
|---|---|---|---|
| Pipeline run | OpenLineage RunEvent (example) | hand-written, `docs/how_to_openlineage.md` | observed |
| Pipeline run | Repair-step report (8 steps) | `repair_*.py`; `reports/generated/` | code only (gitignored) |
| Pipeline run | Final validation report | `validate_collection.py` | code only |
| Pipeline run | Export run manifest | `import_export_ecospold2.py` → `manifest.json` | observed |
| Dataset | Migration-stage report (24 stages) | `audit/migrations/after-*.json` | observed |
| Dataset | Source-metadata record | `audit/source-metadata.jsonl` | observed |
| Dataset / data point | Mapping rule file (bw2io migration format, plus `bafu *` provenance keys) | `schemas/mappings/*.json` | observed |
| Data point | Excluded-exchange record | `audit/excluded-exchanges.jsonl` | observed |
| Data point | Retained-inventory record | `audit/retained-inventory.jsonl(.gz)` | code only (see §4) |
| Data point | In-XML repair comment `<!-- BAFU schema repair: {json} -->` | `repair_metadata.py`, `repair_exchange_numbers.py`, `repair_schema.py` | observed |
| Data point | Lineage embedded in the EcoSpold 2 output (`generalComment` "Source: …", exchange `comment` "BAFU mapping audit: {…}", `validContext`) | `ecospold2_export.py` | observed |
| Data point | Exchange source/pedigree metadata parsed from comments | `metadata_extractors.py` | code only |
| Data point | Documentation-status edge (GSA / contribution scan) | `Metadata_Phylogeny.py` | code only |

Features shared across these records:

- **Content addressing.** Every input and output file is identified by its SHA-256, and so are the scripts, XSDs and mapping files. Repair reports chain `input_sha256` → `output_sha256`.
- **Reversible, recorded changes.** Each record-level change carries the original value, the replacement, a reason and an action, both in the run report and as an XML comment next to the changed element.
- **Per-exchange provenance keys** on mapping targets: `bafu original biosphere`, `bafu conversion assumption`, `bafu energy conversion`, `bafu elemental conversion` and `bafu unit assumption`. They record the original label and the conversion basis, and these keys go through to the exported XML comments.
- **Position pointers back to the source:** source filename, zero-based `source_exchange_index`, verbatim `source_exchange_xml`, and a deterministic UUIDv5 namespace (`export_context_uuid`).

Gaps shared across these records:

- **Identifiers.** There are no run IDs, no job identifiers, and no git commit for the code; the manifest records script hashes instead.
- **No links between runs.** The export manifest doesn't reference the repair reports, and the repair reports don't reference each other. The chain can only be rebuilt by matching directory paths and checksums.
- **Machine-specific paths.** Absolute local paths are recorded (`/home/tfardet/...`, `file:///home/laurenz/...`), so they don't identify anything outside one machine.
- **No authorship on mapping rules.** Rules have no ID, author, approver or date. The rationale is in `docs/*.md`, and only the 9 `bafu conversion assumption` rules link to it explicitly.

## 2. Compliance of the OpenLineage example events

I validated both events against `OpenLineage.json` 2-0-2 `RunEvent` with format checking, and checked each facet against its own schema. To reproduce:

```bash
uv run --no-project --with jsonschema --with rfc3339-validator --with rfc3987 \
  python scripts/validate_openlineage_events.py results/lca_lineage_openlineage/example_events/*.json
```

| Check | Result |
|---|---|
| Required fields (`eventTime`, `producer`, `schemaURL`, `run.runId`, `job.namespace`, `job.name`) | present |
| `eventType` values, one START plus one terminal event per run | conformant |
| `run.runId` = `"run-1"` | **fails**: the spec requires `format: uuid`. The doc says the local Marquez accepted it, but a consumer that validates strictly may reject it, and the ID isn't globally unique. |
| `DocumentationJobFacet`, `DatasourceDatasetFacet` content | valid |
| Facet `_schemaURL` versions `1-0-0` | minor: these versions reference core `1-0-2`, while the event declares `2-0-2`. `1-0-1` matches. |
| Input dataset naming | **non-conformant** with Naming.md. A local file should use namespace `file` and its full path as name. Here the directory URI is the namespace and the filename is the name, so the same file gets different identities on different machines. |
| Output dataset `sentier-importers` / `parsed` | **non-conformant**: the namespace is the job namespace, not a datasource. The name says nothing about the storage location. |
| `dataSource` facet on the output | **misused**: it points to BAFU's website as the datasource of a derived intermediate. |
| `producer` | formally valid, but it names `sentier-importers` for events that were sent with curl |
| Recommended facets (`jobType`, `processing_engine`, dataset `version`, `schema`, `outputStatistics`) | absent |

**Verdict:** the events have the structure of OpenLineage 2-0-2 events, but they don't validate because of the `runId`, and their dataset identities don't follow the naming spec. They are a proof that Marquez can be reached, not a lineage record of the BAFU pipeline: one invented job, `bafu.parse`, which doesn't match any real script.

## 3. How the in-house schemas fit OpenLineage

OpenLineage models **runs of jobs that read and write datasets**, at file or table granularity. Finer detail is optional: column-level lineage (`ColumnLineageDatasetFacet`, and the new `LineageFacet` 1-0-0, which covers entities and fields). OpenLineage has **no concept of row, record or data-point lineage**. Judged against that model:

**Pipeline-run records fit well.** The table below lists the main correspondences; the full mapping is in `openlineage_crosswalk.csv`.

| In-house | OpenLineage |
|---|---|
| `started_at` / `finished_at` / `status` | START / COMPLETE / FAIL events with `eventTime` |
| input and output dirs, mapping files, biosphere catalog, audit files | input and output Datasets, with the SHA-256 in `DatasetVersionDatasetFacet.datasetVersion` |
| `repair_all.py`'s 8 steps plus validation | 9 jobs, each run carrying `ParentRunFacet` that points to a `repair_all` run; consecutive steps are linked by the intermediate directories |
| `roundtrip`, `schema_valid`, `inventory_unchanged` | `DataQualityAssertionsDatasetFacet` or `TestRunFacet` |
| record counts | `outputStatistics.rowCount` (the per-exchange-type breakdown needs a custom facet) |
| `versions` | `processing_engine` (one engine only; other versions go in a custom facet) |
| `errors[]` | `errorMessage` (one message per run; per-file errors go in a custom facet) |
| script hashes | `sourceCodeLocation`. This needs a repo URL and git commit, which the pipeline doesn't record. |

To be compliant, these records need things they currently lack: a UUID per run, stable job names, `file`-namespace dataset naming with relative or repository paths, and events emitted at run start and end rather than one report written at the end.

**Dataset-level records fit partly.** The migration-stage reports and mapping files become input datasets with versions. Linked and unlinked counts would go in `DataQualityMetrics*` or a custom facet. Column lineage can say that `amount` in the output comes from `amount` in the input, transformed with a `multiplier`. It can't say that rule 17 rescaled the exchange in row 46 of file X.

**Data-point records are out of OpenLineage's scope.** The `bafu *` provenance keys, the in-XML repair comments, the excluded- and retained-exchange audits, the exchange source/pedigree metadata and the documentation-status edges describe individual exchanges. OpenLineage can carry them only in custom facets, which OpenLineage consumers can't interpret, or as audit datasets referenced from the run. This is the part the hackathon cares about most: "traceable datapoints", per issue #42. For record-level derivation a better fit is W3C PROV-O, used next to OpenLineage. PROV-O has `prov:wasDerivedFrom` and `prov:qualifiedDerivation` with activity, agent and plan. The in-band XML comments and EcoSpold 2 comments already work like PROV derivations serialized as strings.

## 4. Issues found in the material

These are facts about the repository at commit `794d90f`:

1. **Missing audit file.** The README and `docs/bafu-2026-ecospold2-export.md` say `audit/retained-inventory.jsonl.gz` and `compression-manifest.json` are committed. Neither is in the tree, so the manifest's `retained-inventory.jsonl` checksum can't be verified, and the XML comments that point to that file go nowhere.
2. **Reports not committed.** `reports/generated/` is gitignored, so none of the repair-step or validation reports is published. Their schemas here come from code only.
3. **Different database.** `Metadata_Phylogeny.py` is hard-coded to the project `310_feedback_CC_copy` and ecoinvent 3.10 consequential, not to BAFU. Its "documented" test is a heuristic: a source-like field is present or the comment is at least 45 characters long.
4. **Version mismatch.** The export README says validation used pyecospold 2.0.14 XSDs, but the manifest records `pyecospold` 4.0.1. The XSD hashes in the manifest are the reliable record.

## 5. Relevance to the common LCA ontology

- The lineage these records capture is **pipeline lineage around** the LCA formats. It isn't stored in the formats' own provenance fields; EcoSpold 2 `administrativeInformation`, for example, isn't used for it. Lineage is pushed into free-text `comment` and `generalComment`, because ecoSpold 2 has no structured slot for "this exchange was derived from source row N by rule R". That is evidence of a gap in the formats, based on how they are used.
- The per-exchange provenance keys are a concrete list of candidate concepts for a data-point provenance class in the common model: original label, conversion basis and factor, source quantity unit, reference conditions, and a documentation link.
