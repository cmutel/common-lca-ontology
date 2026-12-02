# eILCD → common schema: gaps, enumerations and schema issues

> **Status:** written during the first mapping pass. The current schema resolves most gaps and schema issues listed here, and the current rules in this directory reflect them. Items still open are in section 18 of the schema.

Companion to `mappings/rules/eilcd.csv` and the generated `mappings/eilcd_to_common.csv`.
Everything here is **schema-derived**, from the ILCD 1.1 XSDs in `software/tidas-toolkit/assets/eilcd/schemas/`
(same set as the field inventory `results/tidas_vs_eilcd/fields_*.csv`) and `software/eILCD-SDK_v2.1.1/doc/`.
Target schema: `ontology/common_schema.md`.

## Gaps (relation `unmapped`)

| # | Proposed field | eILCD paths | Why |
|---|---|---|---|
| G1 | `DatasetRecord.metadata_only: bool` (`lca:isMetadataOnly`) | processes: `processDataSet/@metaDataOnly` | Flags a process data set that deliberately has no exchanges section. Partly derivable from an empty `Activity.flows`, but "no exchanges on purpose" is not the same as "exchanges not given". |
| G2 | `DatasetRecord.data_sources: list[SourceUse]` (`dcterms:source`) | flowproperties: `flowPropertyDataSet/modellingAndValidation/dataSourcesTreatmentAndRepresentativeness/referenceToDataSource` and its whole reference subtree; lciamethods: `LCIAMethodDataSet/modellingAndValidation/dataSources/referenceToDataSource` and its subtree | The schema has data sources only in `Representativeness.data_sources`, which only `Activity` and `LifeCycleModel` carry. Flow property data sets (e.g. market price sources) and LCIA method data sets (e.g. substance property sources) cite data sources for the whole data set and have nowhere to put them. A dataset-level field on `DatasetRecord` (or `Resource`) would serve every resource type. |
| G3 | `ImpactCategory.impact_geography` / `intervention_geography: Geography` (`lca:impactGeography`, `lca:interventionGeography`) | lciamethods: `LCIAMethodDataSet/LCIAMethodInformation/geography/impactLocation/@latitudeAndLongitude`, `.../interventionLocation/@latitudeAndLongitude`, `.../interventionSubLocation/@latitudeAndLongitude` | ILCD's LCIA locations are `LocationType` (code/name plus coordinates). The schema keeps them as `list[LangString]`, so coordinates have no place. Replacing the two text fields with `Geography` would also give `interventionSubLocation` (now mapped `narrower`) and `geographicalRepresentativenessDescription` (now `narrower` → `Resource.description`) a proper home. |

## Enumerations

Every enumerated eILCD field, its allowed values (from `ILCD_Common_EnumerationValues.xsd`,
`ILCD_Common_Validation.xsd`, or the LCIA method XSD for LCIA-specific review lists), and the schema field
it maps to. Following the rule-file conventions, each code becomes a SKOS concept in a scheme. Schemes
that schema section 16 does not yet list: reference kinds, data source types, flow function types,
completeness topics, completeness values, ILCD data quality indicators and quality values, review
scopes and methods (the LCI and LCIA lists differ), recommendation levels, impact categories, areas of
protection, LCIA method principles, LCIA data set types and workflow statuses. Publication types are
the scheme 'source types', shared with ecoSpold.
Two enumerated fields map to text fields rather than concepts (see schema issues S5):
`workflowAndPublicationStatus` and `deviatingRecommendation`. `exchangeDirection` maps to the `Direction`
enum, not a concept. `uncertaintyDistributionType` selects the `Distribution` subclass.

### ComplianceValues

Values: `Fully compliant`; `Not compliant`; `Not defined`

Maps to: `ComplianceAspect.value`

Paths:

- flowproperties: `flowPropertyDataSet/modellingAndValidation/complianceDeclarations/compliance/common:approvalOfOverallCompliance`
- flows: `flowDataSet/modellingAndValidation/complianceDeclarations/compliance/common:approvalOfOverallCompliance`
- lciamethods: `LCIAMethodDataSet/modellingAndValidation/complianceDeclarations/compliance/common:approvalOfOverallCompliance`
- lciamethods: `LCIAMethodDataSet/modellingAndValidation/complianceDeclarations/compliance/common:documentationCompliance`
- lciamethods: `LCIAMethodDataSet/modellingAndValidation/complianceDeclarations/compliance/common:methodologicalCompliance`
- lciamethods: `LCIAMethodDataSet/modellingAndValidation/complianceDeclarations/compliance/common:nomenclatureCompliance`
- lciamethods: `LCIAMethodDataSet/modellingAndValidation/complianceDeclarations/compliance/common:qualityCompliance`
- lciamethods: `LCIAMethodDataSet/modellingAndValidation/complianceDeclarations/compliance/common:reviewCompliance`
- lifecyclemodels: `lifeCycleModelDataSet/modellingAndValidation/complianceDeclarations/compliance/common:approvalOfOverallCompliance`
- lifecyclemodels: `lifeCycleModelDataSet/modellingAndValidation/complianceDeclarations/compliance/common:documentationCompliance`
- lifecyclemodels: `lifeCycleModelDataSet/modellingAndValidation/complianceDeclarations/compliance/common:methodologicalCompliance`
- lifecyclemodels: `lifeCycleModelDataSet/modellingAndValidation/complianceDeclarations/compliance/common:nomenclatureCompliance`
- lifecyclemodels: `lifeCycleModelDataSet/modellingAndValidation/complianceDeclarations/compliance/common:qualityCompliance`
- lifecyclemodels: `lifeCycleModelDataSet/modellingAndValidation/complianceDeclarations/compliance/common:reviewCompliance`
- processes: `processDataSet/modellingAndValidation/complianceDeclarations/compliance/common:approvalOfOverallCompliance`
- processes: `processDataSet/modellingAndValidation/complianceDeclarations/compliance/common:documentationCompliance`
- processes: `processDataSet/modellingAndValidation/complianceDeclarations/compliance/common:methodologicalCompliance`
- processes: `processDataSet/modellingAndValidation/complianceDeclarations/compliance/common:nomenclatureCompliance`
- processes: `processDataSet/modellingAndValidation/complianceDeclarations/compliance/common:qualityCompliance`
- processes: `processDataSet/modellingAndValidation/complianceDeclarations/compliance/common:reviewCompliance`
- unitgroups: `unitGroupDataSet/modellingAndValidation/complianceDeclarations/compliance/common:approvalOfOverallCompliance`

### FlowDataDerivationTypeStatusValues

Values: `Measured`; `Calculated`; `Estimated`; `Unknown derivation`

Maps to: dropped (`observed-unused`; ILCD usage lens)

Paths:

- flows: `flowDataSet/flowProperties/flowProperty/dataDerivationTypeStatus`

### UncertaintyDistributionTypeValues

Values: `undefined`; `log-normal`; `normal`; `triangular`; `uniform`

Maps to: `Measure.uncertainty`

Paths:

- flows: `flowDataSet/flowProperties/flowProperty/uncertaintyDistributionType`
- lciamethods: `LCIAMethodDataSet/characterisationFactors/factor/uncertaintyDistributionType`
- processes: `processDataSet/LCIAResults/LCIAResult/uncertaintyDistributionType`
- processes: `processDataSet/exchanges/exchange/uncertaintyDistributionType`
- processes: `processDataSet/processInformation/mathematicalRelations/variableParameter/uncertaintyDistributionType`

### FlowTypeValues

Values: `Elementary flow`; `Product flow`; `Waste flow`; `Other flow`

Maps to: `FlowObject.flow_type`

Paths:

- flows: `flowDataSet/modellingAndValidation/LCIMethod/typeOfDataSet`

### AreaOfProtectionValues

Values: `Natural resources`; `Natural environment`; `Human health`; `Man-made environment`; `Other`

Maps to: `ImpactCategory.area_of_protection`

Paths:

- lciamethods: `LCIAMethodDataSet/LCIAMethodInformation/dataSetInformation/areaOfProtection`

### LCIAImpactCategoryValues

Values: `` (empty string); `Climate change`; `Ozone depletion`; `Terrestrial Eutrophication`; `Aquatic Eutrophication`; `Acidification`; `Photochemical ozone creation`; `Land use`; `Abiotic resource depletion`; `Biotic resource depletion`; `Ionizing radiation`; `Cancer human health effects`; `Non-cancer human health effects`; `Respiratory inorganics`; `Aquatic eco-toxicity`; `Terrestrial eco-toxicity`; `other`

Maps to: `ImpactCategory.category`

Paths:

- lciamethods: `LCIAMethodDataSet/LCIAMethodInformation/dataSetInformation/impactCategory`

### RecommendationLevelValues

Values: `Level I`; `Level II`; `Level III`; `Interim`; `Not recommended`

Maps to: `CharacterisationFactor.deviating_recommendation`, `Recommendation.level`

Paths:

- lciamethods: `LCIAMethodDataSet/administrativeInformation/dataEntryBy/recommendationBy/level`
- lciamethods: `LCIAMethodDataSet/characterisationFactors/factor/deviatingRecommendation`

### WorkflowAndPublicationStatusValues

Values: `Working draft`; `Final draft for internal review`; `Final draft for external review`; `Data set finalised; unpublished`; `Under revision`; `Withdrawn`; `Data set finalised; subsystems published`; `Data set finalised; entirely published`

Maps to: `Catalog.workflow_status` (ILCD usage lens)

Paths:

- lciamethods: `LCIAMethodDataSet/administrativeInformation/publicationAndOwnership/common:workflowAndPublicationStatus`
- processes: `processDataSet/administrativeInformation/publicationAndOwnership/common:workflowAndPublicationStatus`

### DataDerivationTypeStatusValues

Values: `Measured`; `Calculated`; `Estimated`; `Unknown derivation`; `Missing important`; `Missing unimportant`

Maps to: `CharacterisationFactor.data_derivation`, `Flow.data_derivation`

Paths:

- lciamethods: `LCIAMethodDataSet/characterisationFactors/factor/dataDerivationTypeStatus`
- processes: `processDataSet/exchanges/exchange/dataDerivationTypeStatus`

### ExchangeDirectionValues

Values: `Input`; `Output`

Maps to: `CharacterisationFactor.direction`, `Flow.direction`

Paths:

- lciamethods: `LCIAMethodDataSet/characterisationFactors/factor/exchangeDirection`
- processes: `processDataSet/exchanges/exchange/exchangeDirection`

### LCIAMethodPrincipleValues

Values: `Distance-to-target`; `Critical surface-time`; `Effective volumes`; `AoP-Damage model`; `Carrying capacity`; `Resource dissipation`; `other`

Maps to: `NormalisationWeighting.principle`

Paths:

- lciamethods: `LCIAMethodDataSet/modellingAndValidation/LCIAMethodNormalisationAndWeighting/LCIAMethodPrinciple`

### TypeOfLCIAMethodValues

Values: `Inventory indicator`; `Mid-point indicator`; `Damage indicator`; `Area of Protection damage indicator`; `Combined single-point indicator`; `LCIA methodology documentation`

Maps to: `NormalisationWeighting.kind`

Paths:

- lciamethods: `LCIAMethodDataSet/modellingAndValidation/LCIAMethodNormalisationAndWeighting/typeOfDataSet`

### TypeOfReviewValues

Values: `Dependent internal review`; `Independent internal review`; `Independent external review`; `Accredited third party review`; `Independent review panel`; `Not reviewed`

Maps to: `Review.review_type`

Paths:

- lciamethods: `LCIAMethodDataSet/modellingAndValidation/validation/review/@type`
- processes: `processDataSet/modellingAndValidation/validation/review/@type`

### ScopeOfReviewValues (LCIA)

Values: `Substance properties, physical and chemical`; `Substance properties, biological`; `Model for Transport and Fate`; `Model for Exposure`; `Model for Effect`; `Model for Damage`; `Characterisation factors`; `Application of model`; `Normalisation`; `Weighting`; `Documentation`

Maps to: `ReviewScope.scope`

Paths:

- lciamethods: `LCIAMethodDataSet/modellingAndValidation/validation/review/scope/@name`

### MethodOfReviewValues (LCIA)

Values: `Recollection / Validation of data`; `Recalculation`; `Cross-check with other source`; `Cross-check with other LCIA method(ology)`; `Expert judgement`

Maps to: `ReviewScope.methods`

Paths:

- lciamethods: `LCIAMethodDataSet/modellingAndValidation/validation/review/scope/method/@name`

### LicenseTypeValues

Values: `Free of charge for all users and uses`; `Free of charge for some user types or use types`; `Free of charge for members only`; `License fee`; `Other`

Maps to: `Publication.license_type`

Paths:

- lifecyclemodels: `lifeCycleModelDataSet/administrativeInformation/publicationAndOwnership/common:licenseType`
- processes: `processDataSet/administrativeInformation/publicationAndOwnership/common:licenseType`

### DataSourceTypeValues

Values: `Primary`; `> 90% primary`; `Mixed primary / secondary`; `Secondary`

Maps to: `Flow.data_source_type`

Paths:

- processes: `processDataSet/exchanges/exchange/dataSourceType`

### ExchangeFunctionTypeValues

Values: `General reminder flow`; `Allocation reminder flow`; `System expansion reminder flow`

Maps to: dropped (`observed-unused`; ILCD usage lens)

Paths:

- processes: `processDataSet/exchanges/exchange/functionType`

### LCIMethodApproachesValues

Values: `Allocation - market value`; `Allocation - gross calorific value`; `Allocation - net calorific value`; `Allocation - exergetic content`; `Allocation - element content`; `Allocation - mass`; `Allocation - volume`; `Allocation - ability to bear`; `Allocation - marginal causality`; `Allocation - physical causality`; `Allocation - 100% to main function`; `Allocation - other explicit assignment`; `Allocation - equal distribution`; `Substitution - BAT`; `Substitution - average, market price correction`; `Substitution - average, technical properties correction`; `Allocation - recycled content`; `Substitution - recycling potential`; `Substitution - average, no correction`; `Substitution - specific`; `Consequential effects - other`; `Not applicable`; `Other`

Maps to: `ModellingApproach.approaches`

Paths:

- processes: `processDataSet/modellingAndValidation/LCIMethodAndAllocation/LCIMethodApproaches`

### LCIMethodPrincipleValues

Values: `Attributional`; `Consequential`; `Consequential with attributional components`; `Not applicable`; `Other`

Maps to: `ModellingApproach.principle`

Paths:

- processes: `processDataSet/modellingAndValidation/LCIMethodAndAllocation/LCIMethodPrinciple`

### TypeOfProcessValues

Values: `Unit process, single operation`; `Unit process, black box`; `LCI result`; `Partly terminated system`; `Avoided product system`

Maps to: `Activity.activity_kind`

Paths:

- processes: `processDataSet/modellingAndValidation/LCIMethodAndAllocation/typeOfDataSet`

### CompletenessTypeValues

Values: `Climate change`; `Ozone depletion`; `Summer smog`; `Eutrophication`; `Acidification`; `Human toxicity`; `Freshwater ecotoxicity`; `Seawater eco-toxicity`; `Terrestric eco-toxicity`; `Radioactivity`; `Land use`; `Non-renewable material resource depletion`; `Renewable material resource consumption`; `Non-renewable primary energy depletion`; `Renewable primary energy consumption`; `Particulate matter/respiratory inorganics`; `Species depletion`; `Noise`

Maps to: `CompletenessStatement.topic`

Paths:

- processes: `processDataSet/modellingAndValidation/completeness/completenessElementaryFlows/@type`

### CompletenessValues

Values: `All relevant flows quantified`; `Relevant flows missing`; `Topic not relevant`; `No statement`

Maps to: `Completeness.product_model`, `CompletenessStatement.value`

Paths:

- processes: `processDataSet/modellingAndValidation/completeness/completenessElementaryFlows/@value`
- processes: `processDataSet/modellingAndValidation/completeness/completenessProductModel`

### DataQualityIndicatorValues

Values: `Technological representativeness`; `Time representativeness`; `Geographical representativeness`; `Completeness`; `Precision`; `Methodological appropriateness and consistency`; `Overall quality`

Maps to: `QualityScore.indicator`

Paths:

- processes: `processDataSet/modellingAndValidation/validation/review/common:dataQualityIndicators/common:dataQualityIndicator/@name`

### QualityValues

Values: `Very good`; `Good`; `Fair`; `Poor`; `Very poor`; `Not evaluated / unknown`; `Not applicable`

Maps to: `QualityScore.value`

Paths:

- processes: `processDataSet/modellingAndValidation/validation/review/common:dataQualityIndicators/common:dataQualityIndicator/@value`

### ScopeOfReviewValues (LCI)

Values: `Raw data`; `Unit process(es), single operation`; `Unit process(es), black box`; `LCI results or Partly terminated system`; `LCIA results`; `Documentation`; `Life cycle inventory methods`; `LCIA results calculation`; `Goal and scope definition`

Maps to: `ReviewScope.scope`

Paths:

- processes: `processDataSet/modellingAndValidation/validation/review/common:scope/@name`

### MethodOfReviewValues (LCI)

Values: `Validation of data sources`; `Sample tests on calculations`; `Energy balance`; `Element balance`; `Cross-check with other source`; `Cross-check with other data set`; `Expert judgement`; `Mass balance`; `Compliance with legal limits`; `Compliance with ISO 14040 to 14044`; `Documentation`; `Evidence collection by means of plant visits and/or interviews`

Maps to: `ReviewScope.methods`

Paths:

- processes: `processDataSet/modellingAndValidation/validation/review/common:scope/common:method/@name`

### TypeOfQuantitativeReferenceValues

Values: `Reference flow(s)`; `Functional unit`; `Other parameter`; `Production period`

Maps to: `QuantitativeReference.kind`

Paths:

- processes: `processDataSet/processInformation/quantitativeReference/@type`

### PublicationTypeValues

Values: `Undefined`; `Article in periodical`; `Chapter in anthology`; `Monograph`; `Direct measurement`; `Oral communication`; `Personal written communication`; `Questionnaire`; `Software or database`; `Other unpublished and grey literature`

Maps to: `Source.source_type` (scheme 'source types', shared with ecoSpold `sourceType`)

Paths:

- sources: `sourceDataSet/sourceInformation/dataSetInformation/publicationType`

## Schema issues

Places where `ontology/common_schema.md` looks wrong or incomplete for ILCD. None were changed; the
mapping works around them as noted.

- **S1. Structured names exist only on `Activity`.** ILCD flows (`name/baseName`, `treatmentStandardsRoutes`,
  `mixAndLocationTypes`, `flowProperties`) and life cycle models (the same four parts as processes) have the
  same structured name. The schema's `ActivityName` hangs only on `Activity.name_parts`, so these parts are
  mapped `narrower` → `Resource.name` and their roles are lost. Suggest a general `StructuredName` usable by
  `FlowObject` and `LifeCycleModel`, or `name_parts` on `Resource`.
- **S2. An ILCD LCIA method data set is one `ImpactCategory`, but some fields are typed `Ref[ImpactMethod]`.**
  `Completeness.supported_impact_methods` receives references to LCIA method data sets, i.e. `ImpactCategory`s
  (mapped `related`). `ImpactModel.included_methods` is correctly `Ref[ImpactCategory]`. ILCD has no
  "methodology" resource at all, only the `methodology` string and the undocumented root attribute
  `@LCIAMethodologies`. So an `ImpactMethod` would have to be synthesised from `methodology` values.
- **S3. Cardinality 0..1 where ILCD allows many:** `DatasetRecord.preceding_version`
  (`referenceToPrecedingDataSetVersion`, unbounded), `LifeCycleModel.resulting_activity`
  (`referenceToResultingProcess`, unbounded), `Recommendation.by` (`recommendationBy/referenceToEntity`,
  unbounded), `NormalisationWeighting.principle` (`LCIAMethodPrinciple`, unbounded).
- **S4. `LifeCycleModel.reference_activity` is `Ref[Activity]`, but ILCD's `referenceToReferenceProcess` points
  to a process *instance*.** The same process can occur several times in a model, so this should be
  `Ref[ActivityInstance]`.
- **S5. Enumerated ILCD fields typed as free text in the schema:** `DatasetRecord.workflow_status`
  (`list[LangString]`; ILCD `WorkflowAndPublicationStatusValues`) and
  `CharacterisationFactor.deviating_recommendation` (`list[LangString]`; ILCD `RecommendationLevelValues`, the
  same scheme as `Recommendation.level`, which *is* a concept). Both should be `Ref[Concept]`.
- **S6. Type mismatches in `ImpactCategory`:** `inventory_items_covered` is `list[LangString]`, but ILCD
  `inventoryItems` is an integer count. `impact_location` / `intervention_location` are text, but ILCD gives
  location codes plus coordinates (gap G3). There is no geography description. `time.reference_year` is an
  `int`, but LCIA `time/referenceYear` is multilingual free text (it may say "time independent"). So
  `TimeExtent.reference_year` fits processes, not LCIA methods.
- **S7. `Ref[...]` to things that are not `Resource`s.** `Flow`, `ActivityInstance`, `ActivityGroup` and
  `DQIndicator` have no IRI. Yet `QuantitativeReference.flows`, `AllocationFactor.co_product`,
  `ActivityLink.provider/consumer/provider_flow/consumer_flow`, `ActivityInstance.groups` and
  `QualityScore.indicator` reference them. ILCD identifies these by data-set-internal integers
  (`@dataSetInternalID`, `@id`, `@groupId`). Life cycle model links identify exchanges only by *flow UUID* (plus
  optional location) inside the other process, not by exchange ID. The schema needs a rule for minting IRIs of
  data-set-internal objects (e.g. activity IRI + internal ID), and a note that an ILCD link can be ambiguous
  when a process has two exchanges of the same flow.
- **S8. `ActivityLink` has no place for ILCD `@dominant`,** which says whose flow data set represents the
  link (a display hint). It is mapped `related` → `ActivityLink.flow_object`. Minor.
- **S9. Uncertainty relative to which amount.** `Flow.amount` holds ILCD `resultingAmount`
  (= `meanAmount` × variable). ILCD's `minimumAmount`, `maximumAmount` and `relativeStandardDeviation95In` belong
  to the exchange, and the XSD does not say whether they refer to the mean or the resulting amount. That matters
  for the absolute bounds, not for GSD². `Flow.mean_amount` is a bare float with no place for its own spread.
  Also, the XSD text for normal distributions says "2*SD" while the type is `Perc`, so it is unclear whether
  the value is absolute or relative. The schema's `Normal.relative_sd95_percent` assumes relative.
- **S10. `Purpose.use_approval` is `Ref[Source]`.** `referenceToDataSetUseApproval` is undocumented in the
  XSD. By ILCD convention it names who officially approved the data set (the producer or operator, as contact
  data sets). If so, it should be `Ref[Agent]`, or better an `Attribution` with role "approver". Unverified.
- **S11. `Source` has no logo field** (`Agent.logo` exists), but ILCD source data sets have `referenceToLogo`,
  e.g. for compliance systems. It is mapped `related` → `Resource.external_docs`. `Source` also has no
  "belongs to organisation" field for `referenceToContact`, which is mapped `related` → `Source.authors`.
- **S12. `ContactPoint.contact_description` duplicates `Resource.description`** for ILCD
  `contactDescriptionOrComment`, which describes the person or organisation (profile, responsibilities), not
  the contact point. Consider dropping it in favour of `Agent.description`.
- **S13. `NormalisationWeighting.included_sets` / `usable_sets`** do not separate normalisation from weighting
  data sets (ILCD has four reference fields; mapped `narrower`). They are typed `Ref[Source]`, while ILCD
  leaves the referenced data set type open. The schema has no normalisation or weighting data set class
  (`NwSet` is olca's).
- **S14. Location code lists are declared per data set in ILCD** (`@locations` on the root). The schema has
  `Location.code_scheme` per location, which is fine but lossy in the other direction. Minor.
- **S15. ILCD XSD documentation defects** that affect mapping confidence: `common:referenceToOwnershipOfDataSet`
  carries the documentation of `qualityCompliance` (a copy-paste error). `referenceToConvertedOriginalDataSetFrom`,
  `referenceToDataSetUseApproval`, `referenceToRegistrationAuthority`, `registrationNumber`, `functionType`,
  `@LCIAMethodologies` and the LCIA `@locations` have no documentation. `common:class/@level` is documented as
  "1,2,..." but typed ≥ 0.
- **S16. Data quality systems as data.** `QualityScore.indicator` needs an "ILCD data quality indicators"
  `DQSystem` (7 indicators × 7 quality values) to exist as data. The schema defines the classes but does not
  say where format-defined DQ systems live.
