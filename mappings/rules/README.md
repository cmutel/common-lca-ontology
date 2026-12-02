# Mapping rules: conventions

One CSV per format (`eilcd.csv`, `tidas.csv`, `ecospold1.csv`, `ecospold2.csv`,
`olca.csv`, and `bonsai.csv` for the BONSAI reference ontology) maps every field in that format's schema inventory to the common
schema in `ontology/common_schema.yaml`. `scripts/apply_mappings.py` applies the
rules, writes `mappings/<format>_to_common.csv` (one row per field) and fails
on any unmatched field, unknown target or unused rule.

All mappings are **schema-derived**: they say what a field *means* according
to the format's schema and documentation, not how it is filled in practice.

## Columns

| Column | Content |
|---|---|
| `dataset` | regex on the inventory's dataset name (e.g. `processes`, `activity`, `masterdata_units`); empty = any |
| `pattern` | regex that must match the **whole** field path, as written in the inventory |
| `target` | `Class.field`, or `Class` for an element that *is* an instance of a class; several targets separated by `;` |
| `relation` | see below |
| `reason` | for `dropped` only: why the field is left out (see below); empty otherwise |
| `note` | the transformation (for `close`), what is lost (for `related`), the proposed field (for `unmapped`), or details of the reason (for `dropped`) |

Rules are applied top to bottom; the first match wins. Put specific rules
before general ones. Every rule must match at least one field.

## Relations (source field → schema target)

| Relation | Meaning | Example |
|---|---|---|
| `exact` | Same meaning; value carried over as is (string → `LangString` counts as as-is) | ILCD `common:UUID` → `Resource.id` |
| `close` | Same meaning; value needs a defined transformation — say which in `note` | ILCD allocated fraction in % → `AllocationFactor.fraction` (÷100) |
| `narrower` | The source field is more specific than the target; the target holds it but loses the specificity | a free-text field for one kind of restriction → a general description |
| `broader` | The source field is more general than the target | a general comment that the schema would split |
| `related` | Overlapping meaning, lossy in either direction — say what differs in `note` | |
| `label` | Denormalised copy of data held by a referenced resource (the name next to an ID) | ILCD `common:shortDescription` in a reference; ecoSpold 2 `personName` next to `personId` |
| `structural` | No content of its own: grouping containers, ordering indexes, XML plumbing | ILCD `processInformation` |
| `unmapped` | Content with no place in the schema *yet*. `note` starts with `GAP:` and proposes a field | |
| `dropped` | Content deliberately left out of the schema. `reason` says why, `note` gives details | ecoSpold 2 text variable `@name` (reason `authoring`) |

`unmapped` is a to-do; `dropped` is a decision. Every field still gets a
row in `mappings/<format>_to_common.csv`, so a reader can tell an omission
from an oversight.

## Reasons for dropping a field

| Reason | Meaning |
|---|---|
| `authoring` | A mechanism of the format's editing tools, not content. Example: ecoSpold 2 text variable names; their values are substituted into the text |
| `undocumented` | The format does not say what the field means |
| `declared-unused` | The format's own documentation says the field is not used. This is a schema-derived statement, not a usage measurement |
| `observed-unused` | Published data never fills the field with content: never used, only placeholders, or too few informative values. This is a usage-derived statement; the note cites the survey (for ILCD: `results/ilcd_usage/`) |
| `out-of-scope` | Content the common schema deliberately does not cover |

The list is checked by `scripts/apply_mappings.py` (`REASONS`).

## Shared patterns

- **Containers.** An element that corresponds to an instance of a schema
  class (an exchange, a review, a person) maps to that class (`target =
  Flow`, relation `exact` or `close`). A purely grouping element
  (`processInformation`, `flowData`, `administrativeInformation`) is
  `structural`.
- **Multilingual text.** The element maps to the text field;
  `#text` maps to the same target; `@xml:lang` → `LangString.lang` (`exact`).
- **References** (ILCD `GlobalReferenceType`, ecoSpold 2 `...Id` attributes,
  olca `Ref`): the reference element and its identifier (`@refObjectId`,
  `@id`) map to the schema field that holds the reference, relation `exact`.
  `@type` (which kind of dataset) is `structural` (the schema field's type
  fixes it). `@version` → `related`, note "version-pinned reference; the
  schema's Ref is an IRI and would need the version in it". `@uri` → the
  same field, `close`, note "IRI of the reference". `common:shortDescription`
  → `Resource.name` of the referenced resource, relation `label`.
  `common:subReference` → same field, `related`, note "points into part of the
  referenced dataset".
- **Text with parts** (ecoSpold 2 `TTextAndImage`): one rule per field
  whose pattern also covers the `text`, `imageUrl` and `variable` children,
  all mapping to the field's text target, relation `close`, note saying that
  parts are joined, variables substituted and images turned into Markdown
  links (schema section 2). `@index` is `structural`; `variable/@name` is
  `dropped` (reason `authoring`).
- **Single-lineage documentation prose** (schema section 2) maps to
  `<Class>.notes;DocumentationNote.text`, relation `close`, note
  `documentation note, topic "<topic>"` with a topic from the schema's
  "documentation topics" scheme (section 16).
- **Extension points** (`<any>`, ILCD `common:other`, olca
  `otherProperties`) → `Resource.extensions`, relation `related`, note
  "format extension point".
- **Serialisation plumbing** (`@version` of the dataset root = schema
  version → `DatasetRecord.schema_version`; `@xmlns*`; olca `@type`) →
  `structural` unless it carries content.
- **Enumerations** become SKOS concepts: an enumerated field maps to the
  `Ref[Concept]` field, relation `close`, note "code → concept in scheme X".
- **ecoSpold 2 context IDs** (`...ContextId`, `contextName`,
  `requiredContext`) → `DatasetRecord.catalog` (the dataset's own context)
  or `Catalog.required` (required contexts).
- **ecoSpold 2 `...OverwrittenByChild` flags** → `Activity.parent`, relation
  `related`, note "inheritance: child overrides parent value".
- **Uncertainty** subtrees repeat under every quantity; map them with one
  rule per distribution field using a pattern like
  `.*/uncertainty/lognormal/@mu`.

## Where the schema does not fit

Use `unmapped` with a `GAP:` note naming the field you would add, and list
the gap in `mappings/rules/<format>_gaps.md` with the paths concerned. Do not
edit the schema or the script to make a rule pass.
