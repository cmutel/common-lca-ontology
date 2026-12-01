# Field inventories (schema-derived)

One row per field path in each format's schema, produced by
`uv run scripts/extract_inventories.py`. Columns: `path`, `min`, `max`
(`n` = unbounded), `type`, `enum` (`|`-separated), `note`, `doc` (the schema's
own documentation text).

| File | Format and version | Source |
|---|---|---|
| `ecospold1_dataset.csv` | ecoSpold 1, process dataset (`EcoSpold01Dataset.xsd`) | `_vendor/ecospold1_xsd/` |
| `ecospold1_elementary.csv` | ecoSpold 1, elementary variant (`EcoSpold01ElementaryDataset.xsd`) | same |
| `ecospold1_impact.csv` | ecoSpold 1, impact variant (`EcoSpold01ImpactDataset.xsd`) | same |
| `ecospold2_activity.csv` | ecoSpold 2 v1.0.13, `ecoSpold/activityDataset` | `software/documentation_on_ecospold2_format.v1.0.13/Schemas/datasets/` |
| `ecospold2_childactivity.csv` | same, `ecoSpold/childActivityDataset` (identical paths, other namespace) | same |
| `ecospold2_masterdata_*.csv` | ecoSpold 2 v1.0.13 master data files | `.../Schemas/MasterData/` |
| `olca_schema.csv` | olca-schema (YAML type definitions): one row per class, property and enum | `software/olca-schema/yaml/` |
| `bonsai_core.csv` | BONSAI core ontology v0.2 (reference ontology): one row per class and per domain class + property (`Class.property`; `max` = 1 for functional properties) | `software/bonsai-ontology/core/ontology_v0.2.ttl` |

eILCD and TIDAS inventories are in `results/tidas_vs_eilcd/fields_*.csv`
(`scripts/compare_tidas_eilcd.py`).

Flattening rules (shared with `compare_tidas_eilcd.py`): attributes are
`@name`, simple content is `#text`, wildcards are `<any>`, recursion stops at
the first repeated type. Elements with `maxOccurs="0"` and attributes
prohibited by `xsd:redefine` (ecoSpold 1 elementary variant) are dropped.
