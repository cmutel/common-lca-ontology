# TIDAS vs. eILCD: schema comparison

**Question:** Is TIDAS simply a different serialization of ILCD with some added fields?

**Short answer:** It is a different serialization of ILCD, but it adds essentially no fields. What TIDAS changes is the *constraints*:

- Many fields that ILCD makes optional or only "recommended" are required.
- Several repeatable fields are limited to a single value.
- Classifications and locations must come from fixed TianGong code lists.
- References must be complete.

A small number of element names differ from ILCD, and these look like bugs rather than design decisions. In terms of the concepts it can express, TIDAS is ILCD 1.1 (a subset). As a validation profile, it is much stricter.

All statements here are **schema-derived**. Nothing has been checked against actual TIDAS data yet.

## Sources and method

- eILCD: `software/tidas-toolkit/assets/eilcd/schemas/*.xsd` (ILCD format 1.1, as bundled by the toolkit; the process XSD is "Build 983").
- TIDAS: `software/tidas-toolkit/assets/tidas/schemas/tidas_*.json` (JSON Schema draft-07, tidas-spec 0.2.3, pinned in `assets/spec/spec-pin.json`).
- Script: `scripts/compare_tidas_eilcd.py`. It flattens both schemas to the same path notation and compares:
  - which paths exist in each schema;
  - `minOccurs`/`required`;
  - single vs. repeatable;
  - named data types;
  - enumerations.

  It also records ILCD's own documentation level for each field (`<ilcd:field-requirement>`: **m**andatory / **r**ecommended / **o**ptional), which is a separate thing from XSD `minOccurs`.
- Output: `results/tidas_vs_eilcd/fields_<dataset>.csv` (one row per path) and `summary.json`.

Note that the eILCD SDK in `software/eILCD-SDK_v2.1.1/` ships only the life cycle model XSD and the common XSDs. The full set of dataset XSDs comes from the toolkit bundle. Its copies of the common XSDs and the life cycle model XSD are *not* byte-identical to the SDK's; that remains to be checked.

## 1. Serialization: JSON that follows the XML element for element

TIDAS JSON follows the ILCD XML tree exactly, using the usual XML-to-JSON conventions:

| XML | TIDAS JSON |
|---|---|
| `<common:UUID>` (Common namespace) | key `"common:UUID"` |
| `<baseName>` (dataset namespace) | key `"baseName"` |
| attribute `xml:lang="en"` | key `"@xml:lang"` |
| element text content | key `"#text"` |
| repeated element | array; a single occurrence may also be a bare object (`anyOf: [object, array]`) |
| namespace declarations | `"@xmlns"`, `"@xmlns:common"` (fixed constants) |

`tidas-toolkit` converts between the two losslessly (`crates/tidas-conversion`). This mirroring has consequences for ontology work. TIDAS inherits ILCD's document-centric nesting (`processDataSet/processInformation/dataSetInformation/...`) rather than an object model like olca-schema's. It also keeps the XML oddities:
- the `@`/`#text` keys;
- the `common:` prefixes;
- the rule that "one item or a list" is decided per instance.

## 2. Structural coverage

| Dataset | eILCD paths | TIDAS paths | Shared | TIDAS-only | eILCD-only |
|---|---:|---:|---:|---:|---:|
| processes | 569 | 516 | 516 | 0 | 53 |
| flows | 189 | 171 | 171 | 0 | 18 |
| flowproperties | 122 | 108 | 108 | 0 | 14 |
| unitgroups | 109 | 99 | 99 | 0 | 10 |
| contacts | 107 | 95 | 93 | 2 | 14 |
| sources | 98 | 86 | 86 | 0 | 12 |
| lciamethods | 448 | 402 | 377 | 25 | 71 |
| lifecyclemodels | 289 | 261 | 259 | 2 | 30 |

(`@xmlns*` and `@xsi:*` are excluded. `<any>` counts the `common:other` wildcard.)

**TIDAS adds no new fields to its published schemas.** The 29 "TIDAS-only" paths are all ILCD fields under a different name or in a different position (§5).

**What TIDAS drops.** Most of the eILCD-only paths are one systematic removal: the `common:other` extension point inside every reference (`GlobalReferenceType`). The rest are:

- the `@name` and `@classes` attributes on `common:classification`, and `@name`/`@categories` on `common:elementaryFlowCategorization`. These are the pointers to *which* classification system is used; TIDAS fixes the classification system instead (§4);
- `processDataSet/@metaDataOnly`;
- `LCIAMethodDataSet/@LCIAMethodologies` and `@locations`.

## 3. Constraint changes: where TIDAS really differs

### 3a. Systematic (one rule, applied everywhere)

| Rule | Paths affected (all datasets) |
|---|---:|
| References must carry `@type`, `@refObjectId`, `@version`, `@uri` *and* `common:shortDescription`. ILCD requires only `@type` and `@refObjectId`. | ~555 paths |
| `@xml:lang` restricted to an ISO 639-1 code list. `zh` text must contain CJK characters, and `en` text must not. | ~178 |
| Every reference element may be a single object or an array, even where ILCD allows at most one | ~90 |
| `common:other` wildcards narrowed (must contain at least one non-`common:` element) | ~250 |

### 3b. Optional in ILCD, required in TIDAS

This is the largest substantive difference: **167 fields** are optional in the ILCD XSD but required in TIDAS. Of these, 139 are ILCD "**r**ecommended" fields, 9 are "**o**ptional", 2 are "**m**andatory", and 17 have no annotation. TIDAS has effectively turned ILCD's recommendations into hard requirements. Notable examples for processes:

- **Administrative block:** `administrativeInformation`, `commissionerAndGoal/intendedApplications`, `dataEntryBy/timeStamp`, `publicationAndOwnership/copyright`, `licenseType`, `permanentDataSetURI`
- **Modelling and validation:** `LCIMethodAndAllocation`, `dataCutOffAndCompletenessPrinciples`, `validation/review` with `scope/method`, and a full `complianceDeclarations/compliance` block with all six compliance aspects
- **Description:** `classificationInformation`, `name/treatmentStandardsRoutes`, `name/mixAndLocationTypes`, `geography/locationOfOperationSupplyOrProduction/@location`, `time/referenceYear`, `technologyDescriptionAndIncludedProcesses`, `common:generalComment`
- **Exchanges:** `exchangeDirection`, `resultingAmount`, and `dataDerivationTypeStatus` (which ILCD marks only **o**ptional)
- **Optional in ILCD, required in TIDAS:** `annualSupplyOrProductionVolume`, `approvalOfOverallCompliance`

The same pattern holds in the other dataset types. Every dataset type requires administrative information, a data entry timestamp and a classification. Flows, LCIA methods and life cycle models additionally require compliance declarations. Many of these fields are exactly the documentation fields that are rarely filled in published ILCD data, so for our "schema vs. usage" question TIDAS is an interesting case: **a publisher that made ILCD's documentation mandatory.**

A handful go the other way (required in ILCD, optional in TIDAS):
- unit groups: `units/unit`, `unit/name`, `unit/meanValue`
- processes: `allocations/allocation`, `variableParameter/@name`
- life cycle models: `group/@id`, `memberOf/@groupId`, `parameter/@name`
- LCIA methods: `impactLocation` and `interventionLocation` text

These look like oversights more than design decisions.

### 3c. Repeatable in ILCD, single in TIDAS

- processes:
  - `quantitativeReference/referenceToReferenceFlow`: only **one reference flow**, so no multi-output processes declared this way
  - `mathematicalRelations/variableParameter`: **only one parameter per process**
  - `LCIMethodApproaches`
  - `completenessElementaryFlows`
  - `subLocationOfOperationSupplyOrProduction`
- all dataset types: `common:classification` (only one classification scheme), and for flow properties, unit groups and sources also only one `common:class` level entry
- flows: `elementaryFlowCategorization`; `locationOfSupply` (ILCD allows up to 100 multilingual entries, TIDAS allows one location code)
- LCIA methods: `impactCategory`, `areaOfProtection`, `methodology`, `LCIAMethodPrinciple`, `validation/review`

The single `variableParameter` and single `referenceToReferenceFlow` are the most consequential. They look like simplifications that may not have been intended, and should be confirmed against real TIDAS data.

### 3d. Controlled vocabularies

TIDAS turns several of ILCD's open strings into closed code lists, which it publishes as `tidas_*_category.json`:

| Field | ILCD | TIDAS |
|---|---|---|
| `common:classification/common:class` | free text, plus a pointer to a classification file | fixed per-dataset tree (process tree is based on ISIC; the product-flow tree is 1.2 MB) |
| `elementaryFlowCategorization/common:category` | free text, plus a pointer to a categories file | `tidas_flows_elementary_category.json` |
| `@location`, `@subLocation`, exchange `location`, flow `locationOfSupply` | string | `tidas_locations_category.json` codes |

Other vocabulary changes:
- Process `review` gets its own enumerated `common:scope/@name` (9 values) and `common:method/@name` (12 values).
- `annualSupplyOrProductionVolume` gets a dedicated text type.
- LCIA `time/duration` and `referenceYear` are shortened to `STMultiLang`.

## 4. Classification: the one real semantic change

ILCD says: "this dataset is classified as X *in classification system S*" (`common:classification/@name`, `@classes` pointing to a file). TIDAS removes S and requires a class from a single built-in tree per dataset type. For a common ontology, this means TIDAS classifications are only interpretable against TianGong's category files, and one dataset cannot carry multiple classification systems (e.g. ILCD plus CPC).

## 5. Mismatches (probably bugs in TIDAS)

| Dataset | ILCD | TIDAS |
|---|---|---|
| lciamethods | `geography/interventionSubLocation` | `geography/intervensionSubLocation` (misspelled) |
| lciamethods | `factor/referencesToDataSource/referenceToDataSource` | `factor/referenceToDataSource/referenceToDataSource` |
| lciamethods | `validation/review/scope`, `.../scope/method` (LCIA namespace) | `common:scope`, `common:method` (Common namespace) |
| lifecyclemodels | `processInstance/scalingFactor` | `processInstance/scalingFactors` |
| lifecyclemodels | `parameters/parameter` (text + `@name`) | `parameters/parameter/parameter` |
| contacts | `classificationInformation/common:classification/common:other` | `classificationInformation/common:other` |

The toolkit's TIDAS→eILCD converter (`crates/tidas-conversion/src/projection.rs`) handles the LCIA `common:scope` case by dropping the field. It does not appear to rename the other five, so datasets that use these fields may fail eILCD validation after conversion. Not tested.

## 6. Beyond the published schemas

- **Fields TianGong data may carry.** The converter's projection code removes, with a recovery sidecar, several keys that appear in *neither* schema:
  - processes: `LCIAResult`, `generatedFromLifecycleModel`, `flowProperties`, `reviewDetails`, and `quantitativeReference` on exchanges
  - flows: `validation`, `copyright`, `licenseType`, `shortName`, compliance fields
  - sources and LCIA methods: `dateOfLastRevision`
  - life cycle models: `workflowAndPublicationStatus`
  - also `tidasimport:*` and `unmatched:*` keys

  These are presumably extensions used on the TianGong platform. They are the actual "additional fields" of TIDAS in practice, but they are not part of the specification. Their meaning can only be established from real data.
- **Content rules.** `assets/tidas/methodologies/tidas_processes.yaml` and `tidas_flows.yaml` add guidance that goes beyond structure, for example "English is mandatory for all multilingual fields" and EF-derived modelling rules drawn from the EF Data Guide 2.0, the EF 3.1 addendum and the eILCD modelling requirements 2.1. This is a TIDAS counterpart to the EF compliance rules, and deserves a separate comparison.
- The ILCD XSD also uses `<ilcd:field-requirement>` values of **m**, which aren't always enforced by `minOccurs`. For example, LCIA `factor/deviatingRecommendation` is **m** in ILCD, optional in the XSD, and required in TIDAS.

## Conclusions for the ontology project

1. **Treat TIDAS as ILCD.** Conceptually it maps 1:1 onto ILCD 1.1 with no new entities or properties in the published schema. In the ontology crosswalk, TIDAS needs no separate mapping beyond the handful of renamed elements in §5.
2. **TIDAS is not independent evidence.** That TIDAS and ILCD share a concept tells us nothing about cross-format consensus.
3. **The interesting difference is normative.** TIDAS is a *profile*: it decides which ILCD documentation is mandatory and fixes classification and location vocabularies. This belongs with other ILCD profiles (EF compliance, ILCD entry level, ILCD+EPD) rather than with the formats.
4. **Open questions for the usage analysis:**
   - Do real TIDAS datasets actually fill the ~170 extra fields they are required to fill, or do they fill them with placeholder text?
   - Do the platform-only fields in §6 appear in practice?
   - Does the single-reference-flow / single-parameter restriction hold in real data?
