# ecoSpold 2 → common schema: gaps, enumerations, schema issues

> **Status:** written during the first mapping pass. The current schema resolves most gaps and schema issues listed here, and the current rules in this directory reflect them. Items still open are in section 18 of the schema.
>
> **Since then**, the schema has removed `RichText` and `TextVariable`. Text fields are assembled on import (schema section 2), and `variable/@name` is `dropped`. That supersedes gap 1 and schema issue 1. Gap 2 (`Activity.scenario_description`) became a documentation note (topic "macro-economic scenario").

Scope: ecoSpold 2 v1.0.13 (ecoinvent 3), activity dataset and the 17 master
data files. Rules: `mappings/rules/ecospold2.csv`. Result:
`mappings/ecospold2_to_common.csv`. The child activity dataset
(`childactivity`) is mapped by path substitution from the `activity` rules.

Everything here is **schema-derived**, from the XSDs in
`software/documentation_on_ecospold2_format.v1.0.13/Schemas/` and the format
description in `.../Format description/*.html`. It makes no claim about which
fields are filled in practice.

## Gaps (relation `unmapped`)

| # | Proposed field | ecoSpold 2 paths | Why |
|---|---|---|---|
| 1 | `Activity.general_comment: RichText` (`lca:generalComment`), or make `Resource.description` a `RichText` | `ecoSpold/activityDataset/activityDescription/activity/generalComment/imageUrl`, `.../imageUrl/#text`, `.../variable`, `.../variable/#text`, `.../variable/@name` | `generalComment` is `TTextAndImage`, but `Resource.description` is `list[LangString]`. The text parts map (relation `close`); the images and text variables have no slot. `@index` is `structural`. |
| 2 | `Activity.scenario_description: list[LangString]` (`lca:scenarioDescription`) | `ecoSpold/activityDataset/activityDescription/macroEconomicScenario/comment`, `.../comment/#text` | A dataset-specific text on how a macro-economic child departs from its parent's default scenario. `Activity.macroeconomic_scenario` is only a `Ref[Concept]`. |
| 3 | `DatasetRecord.generated_at: datetime` (`prov:generatedAtTime`) | `ecoSpold/activityDataset/administrativeInformation/fileAttributes/@fileTimestamp` | When the file itself was written. This is not the dataset's creation time (`@creationTimestamp` → `created`) or its last edit (`@lastEditTimestamp` → `modified`). |
| 4 | `ConceptScheme.applies_to: list[str]` (`lca:appliesToClass`) | `validClassificationSystems/classificationSystem/@type` | Says what kind of resource a classification may be applied to (1 = activities, 2 = products, 3 = both). |
| 5 | `ConceptScheme.definition: list[LangString]` (`skos:definition` / `dcterms:description`) | `validClassificationSystems/classificationSystem/comment` | `ConceptScheme` has no description field. |
| 6 | class `Catalog` (`dcat:Catalog`) with title and description, referenced from `DatasetRecord.source_context` | `validContext/name`, `validContext/comment` | The schema holds context IDs only, as `Identifier`s. There is nowhere to describe a context (a database or quality-network namespace for master data). |
| 7 | `default_variable_name: str` (`lca:defaultVariableName`) on `FlowObject`, `QuantityKind` and `Parameter` | `validElementaryExchanges/elementaryExchange/@defaultVariableName`, `validIntermediateExchanges/intermediateExchange/@defaultVariableName`, `validParameters/parameter/@defaultVariableName`, `validProperties/property/@defaultVariableName` | The variable name suggested for a new exchange, property or parameter created from this master-data entry. |

## Enumerations

The codes and meanings come from `EcoSpold02.html` and, for master data,
`EcoSpold02Sources.html` and `EcoSpold02Classifications.html`. Each field maps
with relation `close` and the note "code → concept in scheme X". The only
exceptions are the unmapped field noted below and the integer
`@inheritanceDepth`.

| Path | Codes | Schema field (scheme) |
|---|---|---|
| `activityDescription/activity/@type` | 1 = unit process; 2 = system terminated (aggregated LCI result) | `Activity.activity_kind` ("activity kinds"): 1 → unit process, 2 → LCI result |
| `activityDescription/activity/@specialActivityType` | 0 = ordinary transforming activity (default); 1 = market activity; 2 = IO activity; 3 = residual activity; 4 = production mix; 5 = import activity; 6 = supply mix; 7 = export activity; 8 = re-export activity; 9 = correction activity; 10 = market group | `Classification` of `Activity` ("special activity types") |
| `activityDescription/activity/@energyValues` | 0 = undefined (default); 1 = net (lower) heating value; 2 = gross (higher) heating value | `ModellingApproach.energy_values` ("energy values") |
| `activityDescription/activity/@inheritanceDepth` | integer, the maximum number of parent datasets; in the ecoinvent context 0 = not a child, 1 = geography child, 2 = temporal child, 3 = macro-economic scenario child | `Activity.inheritance_depth` (integer, no scheme; see schema issues) |
| `activityDescription/technology/@technologyLevel` | 0 = undefined (market activities); 1 = new; 2 = modern; 3 = current (default); 4 = old; 5 = outdated | `Classification` of `Activity` ("technology levels") |
| `flowData/intermediateExchange/inputGroup` | 1 = materials/fuels; 2 = electricity/heat; 3 = services; 5 = from technosphere (unspecified) | `Flow.role` ("flow roles"); any input group → `Flow.direction = INPUT` |
| `flowData/intermediateExchange/outputGroup` | 0 = reference product; 2 = by-product; 3 = material for treatment; 5 = stock additions | `Flow.role` ("flow roles"); any output group → `Flow.direction = OUTPUT`; 0 → also `Flow.is_reference = true` and `QuantitativeReference.flows` |
| `flowData/elementaryExchange/inputGroup` | 4 = from environment | `Flow.role` ("flow roles"), `Flow.direction = INPUT` |
| `flowData/elementaryExchange/outputGroup` | 4 = to environment | `Flow.role` ("flow roles"), `Flow.direction = OUTPUT` |
| `administrativeInformation/dataGeneratorAndPublication/@accessRestrictedTo` | 0 = public; 1 = licensees; 2 = results only (licensees see LCI results but not unit process raw data); 3 = restricted (only the company in `@companyId`/`@companyCode` and the database administrator) | `Publication.access_level` (scheme "access levels"; not listed in schema §16) |
| `administrativeInformation/dataGeneratorAndPublication/@dataPublishedIn` | 0 = data as such not published elsewhere (default); 1 = data of some unit processes or subsystems published; 2 = data published entirely in the published source | `Publication.publication_scope` (scheme "publication scopes"; not listed in schema §16) |
| `.../uncertainty` and `.../productionVolumeUncertainty` (choice of child element) | `lognormal`, `normal`, `triangular`, `uniform`, `beta`, `gamma`, `binomial`, `undefined` | class of `Measure.uncertainty` ("uncertainty types") |
| `.../pedigreeMatrix/@reliability` | 1 = verified data based on measurements; 2 = verified data partly based on assumptions OR non-verified data based on measurements; 3 = non-verified data partly based on qualified estimates; 4 = qualified estimate (e.g. by industrial expert); 5 = non-qualified estimate (default) | `QualityScore.value`, indicator "reliability" (`Distribution.quality`) |
| `.../pedigreeMatrix/@completeness` | 1 = representative data from all sites relevant for the market, over an adequate period; 2 = from >50 % of sites, adequate period; 3 = from only some sites (<<50 %) OR >50 % of sites but shorter periods; 4 = from only one site OR some sites but shorter periods; 5 = representativeness unknown or data from a small number of sites AND shorter periods | `QualityScore.value`, indicator "completeness" |
| `.../pedigreeMatrix/@temporalCorrelation` | 1 = < 3 years difference to the dataset's time period; 2 = < 6 years; 3 = < 10 years; 4 = < 15 years; 5 = age unknown or > 15 years | `QualityScore.value`, indicator "temporal correlation" |
| `.../pedigreeMatrix/@geographicalCorrelation` | 1 = data from area under study; 2 = average data from a larger area including it; 3 = data from area with similar production conditions; 4 = data from area with slightly similar production conditions; 5 = data from unknown OR distinctly different area | `QualityScore.value`, indicator "geographical correlation" |
| `.../pedigreeMatrix/@furtherTechnologyCorrelation` | 1 = data from enterprises, processes and materials under study; 2 = processes and materials under study but different enterprises; 3 = processes and materials under study but different technology; 4 = data on related processes or materials; 5 = related processes on laboratory scale or from different technology | `QualityScore.value`, indicator "further technological correlation" |
| `validSources/source/@sourceType` (master data) | 0 = undefined (default); 1 = article; 2 = chapters in anthology; 3 = separate publication; 4 = measurement on site; 5 = oral communication; 6 = personal written communication; 7 = questionnaires | `Source.source_type` (scheme "source types"; not listed in schema §16) |
| `validClassificationSystems/classificationSystem/@type` (master data) | 1 = activity classification; 2 = product classification; 3 = activity and product classification | unmapped: gap 4 |

The master-data files are themselves controlled vocabularies, referenced by
ID from the activity dataset. Each maps to a `ConceptScheme`, with one
`Concept` per entry:

- compartments and subcompartments → `FlowObject.compartment`
- classification systems and values → `Classification`
- tags → `Resource.tags`
- system models → `ModellingApproach.system_model`
- macro-economic scenarios → `Classification` of `Activity` (scheme 'macro-economic scenarios')
- languages

Activity names map to `ActivityType`.

## Schema issues

1. **`Resource.description` is not `RichText`.** ecoSpold 2 `generalComment`
   (activity), `geography/comment` (master data) and `productInformation`
   (master data) are `TTextAndImage`, with images and `{{variables}}` that
   child datasets can redefine. The schema uses `RichText` for the technology,
   time, geography, allocation and review texts, but not for the general
   description, `Location.description` or
   `FlowObject.technical_specification`. As a result, the images and variables
   of these fields are lost (gap 1; the two master-data fields are mapped
   `close`/`related`).
2. **`QuantityKind.is_defining` is on the wrong class.** ecoSpold 2
   `property/@isDefiningValue` applies to one property *value* of one exchange
   ("part of the definition of the exchange; fixed relation to the amount").
   It is not a feature of the quantity kind. It belongs on
   `PropertyValue.is_defining`. It is mapped `related` for now.
3. **`Agent.is_active` is on the wrong class.** `dataEntryBy/@isActiveAuthor`
   says that this person is the active author of *this dataset*. That makes it
   an attribution role (for example "active author") or a flag on
   `Attribution`, not a property of the agent. It is mapped `related`.
4. **`TransferCoefficient` has only `to_flow`.** The XSD says transfer
   coefficients calculate outputs from inputs, and that the coefficient "is to
   be multiplied with the amount of this referenced exchange"
   (`transferCoefficient/@exchangeId`). The referenced exchange therefore looks
   like the source (input), and the exchange carrying the coefficient like the
   destination. The schema's `to_flow` / "share of an input that ends up in an
   output" suggests the opposite. The schema needs both `from_flow` and
   `to_flow`, or a stated convention. The mapping is `related` and flags the
   direction as uncertain.
5. **An activity parameter cannot point to a shared parameter definition.**
   ecoSpold 2 activity parameters (`flowData/parameter/@parameterId`)
   instantiate a master-data parameter (`validParameters/parameter`). In the
   schema, both are `Parameter`, and nothing links an instance to its
   definition. `@parameterId` is squeezed into `Parameter.id` (`related`). A
   `Parameter.definition: Ref[Parameter]` field would fix this.
6. **The time basis of a production volume is implicit.**
   `@productionVolumeAmount` is "per year in the same unit as the exchange".
   `Flow.production_volume` is a plain `Measure`, so "per year" is lost unless
   the unit becomes a rate unit.
7. **`FlowObject.flow_type` cannot always be filled for ecoSpold 2.** The
   format description says an intermediate exchange is "a product or waste",
   but it gives no field to tell the two apart. The distinction is not in the
   input/output group codes either. The "flow types" scheme may need an
   "intermediate (product or waste)" concept, or the distinction must come from
   outside the format.
8. **LCIA results have three levels in ecoSpold 2.** An
   `impactIndicator` references a method, a category and an indicator.
   `ImpactResult` has `method` and `category`, where the schema's
   `ImpactCategory` is "one indicator with factors". ecoSpold's category level
   then fits only as `ImpactCategory.category` (a concept). That works, but the
   naming clash (ecoSpold "category" ≠ schema `ImpactCategory`) should be
   documented in the schema.
9. **Section 16 is missing vocabularies.** No schemes are listed for
   `Publication.access_level` (ecoSpold `accessRestrictedTo`),
   `Publication.publication_scope` (`dataPublishedIn`), `Source.source_type`
   or the pedigree indicators (`DQIndicator`s of an "ecoinvent pedigree
   matrix" `DQSystem`). The "flow roles" row should also say that ecoSpold 2
   elementary exchanges use code 4 in both groups.
10. **The inheritance depth also encodes the kind of child.** In the ecoinvent
    context the value of `@inheritanceDepth` names the kind of child
    (geography / temporal / macro-economic scenario). Storing it as an integer
    loses that meaning. An `Activity.child_kind: Ref[Concept]` field would keep
    it.
11. **`DatasetRecord.source_context` is too thin.** A required context has an
    ID, a name, a four-part version and a file location
    (`requiredContext/@requiredContextFileLocation`). Only the ID fits an
    `Identifier`, so the rest is mapped `related`. The same applies to the
    master-data files' own `@contextId`, `contextName` and `requiredContext`.
    See also gap 6.
12. **Versions are split in two.** ecoSpold 2 versions combine a database
    release (`majorRelease`, `minorRelease`) with a dataset revision
    (`majorRevision`, `minorRevision`). `DatasetRecord.version_parts` keeps
    the numbers but not what each position means. `Review.reviewed_version`
    is a plain string.
13. **The master-data files have no home.** Every master-data file carries its
    own version and `@originalSource`. The schema has no resource for "a
    master-data list" apart from `ConceptScheme`, which fits vocabularies but
    not lists of units, persons or sources. These attributes are mapped to
    `DatasetRecord`, but no schema field attaches a `DatasetRecord` to a list.
14. **UN region codes need region resources.**
    `validGeographies/geography/@uNRegionCode` and `@uNSubregionCode` are the
    codes of the *containing* UN M49 region. Mapping them to
    `Location.contained_in` requires `Location` resources for the M49 regions.
