# olca-schema → common schema: gaps, enumerations, schema issues

> **Status:** written against schema draft 0.1. Draft 0.2 resolves most gaps and schema issues listed here; `ontology/common_schema.md` section 19 lists the changes, and the current rules in this directory reflect them. Items still open are in section 18 of the schema.

Schema-derived only. Source: `software/olca-schema/yaml/*.yaml` (olca-schema
as checked out in `software/olca-schema/`), inventory
`inventories/olca_schema.csv` (339 rows). Rules: `mappings/rules/olca.csv`.

## Gaps

No olca-schema field is fully `unmapped`: every field has a reasonable
target. The following fields are mapped `related` because part of their
content has no place in the schema. Proposed additions:

| olca path(s) | What is lost | Proposed field |
|---|---|---|
| `FlowMapRef.provider` (under `FlowMapEntry.from`) | Provider of the *source* flow of a mapping; only the target side has a field | `FlowMappingEntry.source_provider: Ref[Activity]`, `lca:fromProvider` |
| `Process.dqSystem`, `Process.exchangeDqSystem`, `Process.socialDqSystem` | Which DQ system applies to the activity, to its flows, and to its social aspects; `Activity.dq_systems` is one untyped list | `Activity.dq_system`, `Activity.flow_dq_system`, `Activity.social_dq_system` (`lca:activityDQSystem`, `lca:flowDQSystem`, `lca:socialDQSystem`), or a `dqv:inDimension`-style scope on the Ref |
| `ProductSystem.processes`, `ProcessLink.provider`, `AnalysisGroup.processes` | These Refs may point to a product system (sub-system) or a result, not only a process; the targets are `Ref[Activity]` / `Ref[ActivityInstance]` | Widen `ActivityInstance.activity` to `Ref[Activity \| LifeCycleModel \| CalculationResult]` (`lca:instanceOf` with a union range) |
| `ImpactCategory.code` | Mapped to `Resource.other_ids`; the schema has `ImpactMethod.code` but no `ImpactCategory.code` | `ImpactCategory.code: str`, `skos:notation` (same as `ImpactMethod.code`) |
| `ImpactCategory.source` | Mapped to `ImpactModel.sources`; olca's source is a general source of the category, not necessarily of an impact model | `ImpactCategory.source: Ref[Source]`, `dcterms:source` (same as `ImpactMethod.source`) |
| `Exchange.baseUncertainty` | Undocumented in olca-schema; mapped `related` to `LogNormal.variance`. Its exact meaning (variance of ln vs. GSD, and how it combines with `dqEntry`) is an open question | Resolve against openLCA source before adding e.g. `Measure.base_uncertainty` (`lca:baseUncertainty`) |

## Enumerations

All olca enums become SKOS concepts in the scheme named below (relation
`close`, "enum → concept"), except `Direction` (maps to the schema's
`Direction` enum), `UncertaintyType` (selects the `Distribution` subclass)
and `ModelType` (structural).

| olca enum | Values | Schema field / concept scheme |
|---|---|---|
| `AllocationType` | PHYSICAL_ALLOCATION, ECONOMIC_ALLOCATION, CAUSAL_ALLOCATION, USE_DEFAULT_ALLOCATION, NO_ALLOCATION | `Allocation.default_method`, `AllocationFactor.method`, `ProjectVariant.allocation_method` / 'allocation methods' |
| `Direction` | INPUT, OUTPUT | `Direction` via `ImpactCategory.direction` |
| `EpdType` | GENERIC_DATASET, REPRESENTATIVE_DATASET, AVERAGE_DATASET, SPECIFIC_DATASET, TEMPLATE_DATASET | `EPD.epd_type` / 'EPD types' (scheme not yet listed in schema section 16) |
| `FlowPropertyType` | ECONOMIC_QUANTITY, PHYSICAL_QUANTITY | `QuantityKind.kind` / 'flow property types' (not in section 16) |
| `FlowType` | ELEMENTARY_FLOW, PRODUCT_FLOW, WASTE_FLOW | `FlowObject.flow_type` / 'flow types' |
| `ModelType` | ACTOR, CATEGORY, CURRENCY, DQ_SYSTEM, EPD, FLOW, FLOW_PROPERTY, IMPACT_CATEGORY, IMPACT_METHOD, LOCATION, PARAMETER, PROCESS, PRODUCT_SYSTEM, PROJECT, RESULT, SOCIAL_INDICATOR, SOURCE, UNIT_GROUP | structural: names the root entity types (= schema classes); no property uses it |
| `ParameterScope` | PROCESS_SCOPE, IMPACT_SCOPE, GLOBAL_SCOPE | `Parameter.scope` / 'parameter scopes' |
| `ProcessType` | LCI_RESULT, UNIT_PROCESS | `Activity.activity_kind` / 'activity kinds' |
| `ProviderLinking` | IGNORE_DEFAULTS, PREFER_DEFAULTS, ONLY_DEFAULTS | `LinkingConfig.provider_linking` / 'provider linking' (not in section 16) |
| `RiskLevel` | NO_OPPORTUNITY, HIGH_OPPORTUNITY, MEDIUM_OPPORTUNITY, LOW_OPPORTUNITY, NO_RISK, VERY_LOW_RISK, LOW_RISK, MEDIUM_RISK, HIGH_RISK, VERY_HIGH_RISK, NO_DATA, NOT_APPLICABLE | `SocialAspect.risk_level` / 'risk levels' (not in section 16) |
| `UncertaintyType` | LOG_NORMAL_DISTRIBUTION, NORMAL_DISTRIBUTION, TRIANGLE_DISTRIBUTION, UNIFORM_DISTRIBUTION | class of `Measure.uncertainty`: `LogNormal`, `Normal`, `Triangular`, `Uniform` / 'uncertainty types' |

Free-text olca fields that the schema treats as concepts (no olca enum):
`Review.reviewType` → `Review.review_type`, `ReviewScope.name` →
`ReviewScope.scope`, `ReviewScope.methods` → `ReviewScope.methods`,
`AspectValue.aspect`/`.value` → `CompletenessStatement.topic`/`.value` and
`ComplianceAspect.aspect`/`.value`. Values have to be matched to concepts
by label.

## Schema issues

1. **Section 16 is missing olca schemes**: 'EPD types', 'flow property
   types', 'provider linking', 'risk levels' are used by schema fields
   (`EPD.epd_type`, `QuantityKind.kind`, `LinkingConfig.provider_linking`,
   `SocialAspect.risk_level`) but not listed.
2. **`AllocationFactor.co_product` is `Ref[Flow]` (an exchange)**, while olca
   `AllocationFactor.product` references the flow object (`Ref[Flow]` in
   olca = `FlowObject`). The mapping must resolve the exchange inside the
   process; ambiguous if the process has two outputs of the same flow.
3. **Two group classes**: `LifeCycleModel.groups: list[ActivityGroup]`
   (membership on `ActivityInstance.groups`) and a separate `AnalysisGroup`
   (members listed on the group) that nothing references. olca has only
   `AnalysisGroup`, owned by `ProductSystem.analysisGroups`. One class
   should suffice.
4. **`Location.geometry` uses `geo:asWKT`** but its doc says "GeoJSON in
   olca"; either convert, or use `geo:asGeoJSON` (GeoSPARQL 1.1).
5. **`ImpactCategory` lacks `code` and `source`** that `ImpactMethod` has
   (see Gaps).
6. **`Activity.dq_systems` is an unqualified list**; olca distinguishes
   three DQ systems by role, and `dqEntry` vectors can only be decoded with
   the right one (see Gaps).
7. **`Project.nw_set` is `Ref[NwSet]`**, but olca `NwSet` is a `RefEntity`
   embedded in its `ImpactMethod`, not a stand-alone root entity; a Ref needs
   a resolvable IRI for it.
8. **DQ entry vectors** (`Process.dqEntry`, `Exchange.dqEntry`,
   `SocialAspect.quality`) map to `QualityScore.value` per position; the
   schema has no field for the position → indicator link other than
   `QualityScore.indicator`, which must be filled from the DQ system. This
   works but only if issue 6 is fixed.
9. **`Resource.name` is `list[LangString]`**, but for `Parameter` the olca
   name is a formula identifier; `Measure.variable_name` exists but
   `Parameter` has its own `name` via `Resource`. It should be stated which
   one holds the formula identifier.
10. **`ProcessDocumentation.validFrom` / `validUntil`** are undocumented in
    olca-schema; mapped to `TimeExtent.start` / `end` (period of the data),
    not `TimeExtent.valid_until`. Similarly `dataCollectionDescription`,
    `restrictionsDescription` and `completenessDescription` have no
    olca-schema definition; their mappings are interpretations of the names.
