# ecoSpold 1: gaps, enumerations and schema issues

> **Status:** written against schema draft 0.1. Draft 0.2 resolves most gaps and schema issues listed here; `ontology/common_schema.md` section 19 lists the changes, and the current rules in this directory reflect them. Items still open are in section 18 of the schema.
>
> **Since then**, `@validationId` (reason `undocumented`) and `@energyValues` on elementary and impact datasets (reason `declared-unused`) are relation `dropped`, no longer `unmapped`.

Companion to `mappings/rules/ecospold1.csv`. All statements are
**schema-derived** from the vendored XSDs in
`inventories/_vendor/ecospold1_xsd/` (pyecospold commit 8a6a864; xsd:schema
`version="1.2"`, appinfo `internalSchemaVersion` 1.0). Paths are given
relative to the file root `ecoSpold/`. No usage data went into this file.

## The three inventory variants

| Inventory dataset | XSD | What it describes |
|---|---|---|
| `dataset` | `EcoSpold01Dataset.xsd` | A unit process, multioutput process or terminated system (LCI result): `metaInformation` + `flowData` (exchanges, allocation). |
| `elementary` | `EcoSpold01ElementaryDataset.xsd` | **One elementary flow** (pollutant emission or resource extraction), described by `metaInformation` only. `flowData` is prohibited (`maxOccurs="0"`), as are `geography`, `technology`, `timePeriod`, `representativeness`, `source`, `validation` and `dataGeneratorAndPublication`; `dataEntryBy/@person` is prohibited by `xsd:redefine`. `dataSetInformation/@type` = 3. The `referenceFunction` is the flow definition (name, unit, category = compartment, CAS, formula). |
| `impact` | `EcoSpold01ImpactDataset.xsd` | **One LCIA impact category** (`TDataset` doc: "information about one individual impact category"). The `referenceFunction` names the category and the unit of the factors; each `exchange` is one characterisation, damage or weighting factor for one elementary flow ("Only inputs from and outputs to nature are allowed"). `allocation`, `technology` and `representativeness` are prohibited. `@type` = 4. There is no element for the LCIA *method*: an `ImpactMethod` can only be inferred. |

## Gaps (relation `unmapped`)

| Proposed field | Paths | Why |
|---|---|---|
| `DatasetRecord.validation_id` (`lca:validationRun`), only if the meaning is confirmed | `@validationId` (all three variants) | Undocumented integer on the root element (no annotation). Its companion `@validationStatus` is mapped `related` to `DatasetRecord.workflow_status`. Meaning uncertain; needs confirmation before adding a field. |
| `Completeness.infrastructure_included: bool` (`lca:infrastructureIncluded`) | `dataset/metaInformation/processInformation/referenceFunction/@infrastructureIncluded` (dataset) | Whether an activity imported as an LCI result (or, after calculation, an LCI result) includes infrastructure. No schema field states whether capital goods are within the system boundary. |
| `ImpactCategory.reference_amount: Measure` (`lca:referenceAmount`) | `dataset/metaInformation/processInformation/referenceFunction/@amount` (impact) | "Amount of reference flow (... impact category)"; always 1 in ecoinvent (XSD). ImpactCategory has only a reference unit. Low priority: only needed if factors can be stated per a non-unit amount. |
| `FlowObject.energy_values`, `ImpactCategory.energy_values` (`lca:energyValues`, Ref[Concept]) | `dataset/metaInformation/processInformation/dataSetInformation/@energyValues` (elementary, impact) | Required attribute in all variants, but `ModellingApproach` (holding `energy_values`) only hangs off `Activity` / `LifeCycleModel`. Low priority: XSD says default 0 and "not actively used in ecoinvent". |

## Enumerations

Codes and meanings are from the XSD documentation and `appinfo/options`.

| Path (under `ecoSpold/dataset/`) | Variants | Codes | Schema field (scheme) |
|---|---|---|---|
| `metaInformation/processInformation/dataSetInformation/@type` | all | 0 System non-terminated (not used in ecoinvent); 1 Unit process (also LCI results received as such); 2 System terminated (cumulative LCI result, calculated within ecoinvent); 3 Elementary flow; 4 Impact category; 5 Multioutput process | dataset: `Activity.activity_kind` ('activity kinds'); 3 → class `FlowObject` + `FlowObject.flow_type` = elementary ('flow types'); 4 → class `ImpactCategory` |
| `metaInformation/processInformation/dataSetInformation/@energyValues` | all | 0 Undefined (default, "not actively used"); 1 Net values; 2 Gross values | `ModellingApproach.energy_values` ('energy values'); gap for elementary/impact |
| `metaInformation/processInformation/dataSetInformation/@languageCode`, `@localLanguageCode` | all | ISO 639-1 two-letter codes (enumerated in `TISOLanguageCode`); defaults `en` / `de` | `DatasetRecord.default_language`; `DatasetRecord.languages` + `LangString.lang` (not a SKOS scheme: BCP 47 tag) |
| `metaInformation/administrativeInformation/dataEntryBy/@qualityNetwork` | all | 1 ecoinvent (only code) | `Agent.member_of` (an organisation Agent, not a concept) |
| `metaInformation/administrativeInformation/dataGeneratorAndPublication/@dataPublishedIn` | dataset, impact | 0 Data as such not published (default per xsd `default="0"`, although appinfo calls 2 the default); 1 Data of some unit processes or subsystems published; 2 Published entirely in `referenceToPublishedSource` | `Publication.publication_scope` ('publication scopes', not listed in schema §16) |
| `metaInformation/administrativeInformation/dataGeneratorAndPublication/@accessRestrictedTo` | dataset, impact | 0 Public; 1 ETH Domain; 2 ecoinvent 2000; 3 Institute (given by `companyCode` + `countryCode`). 1, 2: clients see LCI results but not unit process raw data; 3: only the administrator has full access | `Publication.access_level` ('access levels', not listed in §16) |
| `metaInformation/administrativeInformation/dataGeneratorAndPublication/@countryCode`, `.../person/@countryCode` | countryCode of person: all; of dataGenerator: dataset, impact | ISO 3166 two-letter codes (`TISOCountryCode`) | `Agent.location` (Location) |
| `metaInformation/modellingAndValidation/source/@sourceType` | dataset, impact | 0 Undefined (default); 1 Article; 2 Chapters in anthology; 3 Separate publication; 4 Measurement on site; 5 Oral communication; 6 Personal written communication; 7 Questionnaires | `Source.source_type` ('source types', not listed in §16) |
| `flowData/exchange/inputGroup` | dataset, impact | 1 Materials/Fuels; 2 Electricity/Heat; 3 Services; 4 FromNature; 5 FromTechnosphere (ecoinvent uses only 4 and 5) | `Flow.role` ('flow roles') + `Flow.direction` = INPUT; impact: `CharacterisationFactor.direction` (only 4 allowed) |
| `flowData/exchange/outputGroup` | dataset, impact | 0 ReferenceProduct; 1 Include avoided product system; 2 Allocated by-product (products of multioutput processes); 3 WasteToTreatment; 4 ToNature (ecoinvent uses 0, 2, 4; avoided products are negative inputs, waste treatment is an input from technosphere) | `Flow.role` ('flow roles') + `Flow.direction` = OUTPUT, 0 → `Flow.is_reference`; impact: `CharacterisationFactor.direction` (only 4 allowed) |
| `flowData/exchange/@uncertaintyType` | dataset, impact | 0 undefined; 1 lognormal (called default in appinfo; no xsd default); 2 normal; 3 triangular; 4 uniform | class of `Measure.uncertainty` ('uncertainty types'): `Undefined`, `LogNormal`, `Normal`, `Triangular`, `Uniform` |
| `flowData/allocation/@allocationMethod` | dataset | -1 Undefined (default); 0 Physical causality; 1 Economic causality; 2 Other method (incl. physical parameters such as mass, energy, exergy, and non-economic parameters) | `AllocationFactor.method` ('allocation methods') |

Not XSD enumerations but closed code lists held in external files (named by
the root attributes `@validCategories`, `@validUnits`, `@validRegionalCodes`,
`@validCompanyCodes`, each mapped to `ConceptScheme.source`):
`category`/`subCategory` (+ `local*`) → `Classification.path` or
`FlowObject.compartment` and `Concept.label`; `unit` → `Unit`;
`geography/@location`, `exchange/@location` → `Location.code`;
`companyCode` → `Agent.short_name`. `referenceFunction/@statisticalClassification`
holds NACE codes (revision unspecified).

## Schema issues

1. **`Resource.id` says "UUID in all five formats".** ecoSpold 1 has no UUID.
   `dataset/@number` is an integer that the XSD only requires to be unique
   within the file (`pkIndexNumber`). A UUID must be minted, e.g. from the
   identifying attributes, and the number kept in `other_ids`.
2. **No dataset-internal key for embedded resources.** Persons and sources
   are embedded in each dataset and referenced by local integers
   (`person/@number`, `source/@number`). Only `Flow` has `internal_id`. These
   keys were mapped to `other_ids` (close). A general `Resource.local_id`, or
   a note that local keys are resolved at conversion time, would be cleaner.
3. **Open question 1 (flow object identity) is answered by the XSD, and the
   answer differs by kind.** `referenceFunction/@name` doc: elementary flows
   are identified by name + unit + category + subCategory; processes (and
   hence their products) by name + unit + location + infrastructureProcess;
   impact categories by name + location + unit + category + subCategory. The
   schema's proposed key (name, category, subCategory, unit) is wrong for
   products: it should include location and infrastructureProcess and leave
   out category.
4. **`exchange/@location` is effectively a provider key.** For intermediate
   exchanges, name + unit + location + infrastructureProcess select the
   supplying process dataset. `Flow.provider` is a `Ref[Activity]`, and the
   schema cannot record a provider given only by such a key. It is mapped
   to `FlowObject.location` (close).
5. **`ImpactCategory` has no geography.** ecoSpold 1 gives a regional code
   for the region the method was developed for. The schema has only
   free-text `impact_location` / `intervention_location`, whose ILCD meanings
   (where the impact happens, where the interventions happen) ecoSpold 1 does
   not distinguish. A `Ref[Location]` validity field would fit better.
6. **No LCIA method container in ecoSpold 1.** Each impact dataset is one
   category, and the method has to be inferred. The XSD does not say how.
   ecoinvent practice seems to put the method in `category` and the impact
   category in `subCategory`, but this is unverified and usage-derived, not
   schema-derived.
7. **Uncertainty prose in §6 does not cover ecoSpold 1.** It says "ecoSpold
   stores lognormal variance of ln(x)", which is true for ecoSpold 2 only.
   ecoSpold 1 `@standardDeviation95` holds GSD² (lognormal), like ILCD, or
   2·SD (normal). The XSD's rule "meanValue × SDg² = 97.5 % value" makes
   `@meanValue` the geometric mean (median) for lognormal exchanges. That
   conflicts with `Measure.value`'s doc "mean". The XSD does not say whether
   the value includes the pedigree-based additional uncertainty, so the
   basic vs. widened split in `LogNormal` cannot be filled.
8. **§1 and §16 vocabulary lists are incomplete for ecoSpold 1:**
   - The uncertainty row in §1 says "4 types"; ecoSpold 1 has 4 distributions plus 0 = undefined.
   - 'activity kinds' lists only unit process and system terminated. It lacks system non-terminated and multioutput process.
   - There are no schemes for source types, publication scopes or access levels, although `Source.source_type`, `Publication.publication_scope` and `Publication.access_level` exist.
9. **Local-language names are modelled two ways.** `FlowObject.other_names`
   (`lca:localName`, doc "ecoSpold 1 localName") vs. a language-tagged
   `Resource.name` for `Activity` / `ImpactCategory`. ecoSpold 1 `localName`
   is simply the name in `localLanguageCode`, so a tagged `name` would do
   everywhere. `other_names` looks redundant.
10. **Energy-value convention only on activities** (see Gaps). `ModellingApproach`
    cannot be attached to `FlowObject` or `ImpactCategory`.
11. **Pedigree scores are hidden in free text.** `exchange/@generalComment` carries
    the pedigree score string (six indicators, scores 1–5) according to the
    XSD. The schema's `QualityScore` fits, but there is no `DQSystem` for the
    ecoinvent v1/v2 pedigree matrix to reference. That is master data
    outside the format.
12. **Inventory cardinalities differ from the XSD:**
    - `referenceFunction/synonym` and `allocation/referenceToInputOutput` are shown as 1..1 in the inventories, but they sit in `xsd:sequence minOccurs="0" maxOccurs="unbounded"`, so they are 0..n.
    - The XSD documentation of `dataSetInformation/@timestamp` contradicts itself ("date when dataset is created" vs. appinfo "time of last editing"), so `created` vs. `modified` is undecidable. It is mapped `related`.
