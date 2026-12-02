# ILCD usage lens: conclusions

**Usage-derived** unless marked otherwise. Corpus: 10,259 ILCD process data
sets and 134,700 flow data sets from 10 providers (12 packages), retrieved May
2025; see `README.md` for provenance, metrics and calibration. The corpus is
dominated by EF-style packages (TianGong and Blonk hold 87 % of the processes)
and has no EPD data, so "never used" means "never used in this corpus".

Numbers below come from `common_targets.csv` and `information_content.csv`.
They were computed before the common schema applied them (164 targets
reached from an eILCD process or flow path), so some target names below
are from before that revision. The schema has since applied these
findings: the per-database documentation of section 1 moved to `Catalog`,
and the unused fields of section 4 that no other format or unsurveyed
ILCD dataset type needs were dropped (`ontology/common_schema.md`,
section 3). `common_targets.csv` is regenerated against the current
mapping, so it uses the current names.

## 1. Most ILCD documentation is per database, not per data set

38 common schema targets get their ILCD values only from fields which are
**constant per provider** (at least 90 % of a provider's data sets share one
value). These are the whole of:

- **Modelling approach**: `ModellingApproach.principle`, `.approaches`,
  `.modelling_constants`, `.method_details`, `.deviations_approaches`
- **Purpose and publication**: `Purpose.intended_applications`, `.project`,
  `.use_approval`; `Publication.copyright`, `.license_type`,
  `.access_restrictions`, `.registration_authority`
- **Review**: `Review.review_type`, `Review.details`, `ReviewScope.scope`,
  `ReviewScope.methods`, `QualityScore.indicator`
- **Completeness**: `Completeness.cut_off_principles`, `.product_model`,
  `.supported_impact_methods`, `CompletenessStatement.topic` / `.value`
- **Record metadata**: `DatasetRecord.format`, `.schema_version`,
  `.workflow_status`, `.metadata_only`, `TimeExtent.valid_until`
- **Exchange metadata**: `Flow.data_derivation`, `Flow.data_source_type`

For the common model this argues for **database-level (or collection-level)
metadata that data sets inherit**, rather than repeating these fields in every
activity record. They sat on `Activity` / `DatasetRecord`; the schema now
has them on `Catalog`.
Schema-derived note: ecoSpold 2 and olca also put most of these on the data set,
so the move would be a modelling decision, not a crosswalk fix.

The one exception in the modelling block is `deviationsFromLCIMethodPrinciple`
(`ModellingApproach.deviations_principle`), which varies within providers but
is **templated text**: 99 % of its values are in near-duplicate clusters, and
almost no word in them is new.

## 2. The prose that carries information about the data set is short

Fields whose informative values are mostly **specific text** (≥ 25 % of words
not found in other fields or in the provider's common vocabulary), and that are
not rare:

| Common target | ILCD field | Informative in |
|---|---|---|
| `Technology.applicability` | `technologicalApplicability` | 79 % of processes |
| `Representativeness.annual_production_volume` | `annualSupplyOrProductionVolume` | 13 % of processes |
| `Resource.description` | flow `generalComment` | 31 % of product flows |
| `Resource.synonyms` | flow `synonyms` | 26 % of product flows, 88 % of elementary flows |
| `StructuredName.base_name` | flow `baseName` | all product flows |

Process `baseName` is only **mixed text**: much of a process name is repeated in
its classification and other fields.

**Mixed text**, with some specific content in a templated or boilerplate
frame: `Technology.description`, process `generalComment`, `Purpose.use_advice`,
`Geography.description`, `Representativeness.data_selection` and
`.data_treatment`, `QuantitativeReference.functional_unit`.

`modelDescription`, `samplingProcedure` and
`deviationsFromSelectionAndCombinationPrinciples` are specific when filled in,
but that is rare: informative in 2 %, 1 % and < 0.1 % of processes.
`TimeExtent.description` (`timeRepresentativenessDescription`) is used in 47 %
of processes and is **templated** (94 % of values contain a year, which is
already in `referenceYear`).

This supports the `DocumentationNote(topic, text)` design of the common
schema (section 2):
technology description, applicability, data selection and treatment, use advice
and the geography description are the topics with real content; the others can
be notes or database-level text.

## 3. Structured data is hiding in prose

Shares of informative values matching a pattern (`has_*` columns):

- `annualSupplyOrProductionVolume`: 84 % contain a quantity with a unit, 74 %
  a year. A structured `(amount, unit, year)` would serve better than text.
- `functionalUnitOrOther`: 81 % contain a quantity.
- `technologyDescriptionAndIncludedProcesses`: 41 % quantities, 54 % years,
  22 % URLs or DOIs.
- `modelDescription`: 44 % quantities.
- Process `common:other` (TianGong): 98 % email addresses, i.e. contact data.

## 4. On paper only

13 targets are reached only from eILCD paths that **no surveyed data set
uses**: `AllocationFactor.co_product` and `.fraction` (exchange-level
allocation), `Flow.function_type`, `Flow.internal_id`, `Flow.sources`
(per-exchange data sources), `Measure.comment`, `PropertyValue.data_derivation`,
`FlowObject.technical_specification`, `Technology.pictogram`,
`Geography.sub_locations`, `Location.latitude` / `.longitude`, `Concept.scheme`.

Three more are present but **only ever hold placeholders**:
`ModellingApproach.deviations_constants`,
`Representativeness.uncertainty_adjustments`, `Activity.sub_dataset_id`. Four
have fewer than three uses in any provider (`Completeness.deviations_cut_off`,
`Geography.latitude_longitude`, `Publication.unchanged_republication`,
`Review.other_details`).

Whether these are paper-only *across formats* needs usage data from the other
lineages, which this corpus doesn't have. Exchange-level allocation and
per-exchange sources are the first candidates to check against ecoSpold 2 data.

## 5. What varies by data set

36 targets vary within providers and are not rare: name parts, location,
reference year, classification, reference flow, flow properties and amounts,
CAS number and formula, data sources, reviewers and report, versions, time
stamps and identifiers. "Varies" is not the same as "informative about the
product": identifiers, versions and time stamps vary by construction (bw_ilcd
marks them `auto`). The rest are the core that every ILCD data set fills with
its own content.

## 6. How far the scripted metrics can be trusted

At field level the scripted metrics agree with the model-assisted
classification (Spearman 0.80–0.87 for the token, g3, near-duplicate and
compression-ratio metrics), and the tiers separate cleanly: classified fields
in `specific text` have 80 % specific or misplaced content, `constant per
provider` fields 2 %. At value level they are much weaker (AUC 0.70–0.75 for
the token metric, about 0.5 for compression within a field). Use them to triage
fields, not to judge individual values. Absolute novel bytes is confounded with
value length and should not be used on its own.

## Open questions

- Do contacts, sources, flow properties and unit groups show the same
  per-database pattern? Not surveyed yet.
- Would an EPD corpus (ÖKOBAUDAT) change the "on paper only" list? EPD data
  uses the eILCD extensions and probably different documentation fields.
- The calibration labels are model-assisted and only partly spot-checked.
