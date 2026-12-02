# Example: heat from a cogeneration unit

This page shows one real dataset in the common schema: **"Heat, at cogen
160kWe Jakobsberg, allocation exergy"** from the Swiss federal LCI database
BAFU-2026 v1. It was converted from ecoSpold 1 by
`scripts/build_example.py`, and every build of this site validates it
against the LinkML schema.

!!! note "Source and terms of use"

    Life Cycle Inventory database of the Swiss Federal Administration,
    BAFU:2026. This is **modified data**: the dataset was converted to
    another format, and some fields were left out. It is not the original
    dataset, and BAFU has not endorsed it. It is shared under BAFU's terms
    of use, not under this repository's MIT licence. The changes are
    listed in `examples/bafu_2026_v1/README.md`.

## What the dataset describes

1 MJ of heat from a 160 kWe natural-gas cogeneration unit at Jakobsberg,
Switzerland, in 2000. The unit makes heat and electricity together. The
dataset is the heat share, with the burdens split between the two
products by exergy. That split was made before publication: the
multi-output process it comes from is not in the file, and the
description names it only in prose.

The dataset has 16 flows. Five come from other activities (natural gas,
lubricating oil, two shares of the cogeneration unit itself, and the
disposal of used oil). Ten are emissions to air. One is the reference
product, the heat. Every amount except the reference has a lognormal
uncertainty.

## How the file is organised

The activity holds its flows. Everything else is a separate resource with
its own IRI, and the activity and its flows point to them.

```mermaid
flowchart LR
  A["Activity<br/>(the cogeneration heat dataset)"] -->|flows| F["Flow × 16<br/>direction, amount, role"]
  F -->|flow_object| O["FlowObject × 16<br/>name, type, compartment, unit"]
  F -->|amount.unit| U[Unit]
  O -->|reference_unit| U
  O -->|location| L[Location]
  A -->|geography.location| L
  A -->|record| R["DatasetRecord<br/>version, people, review"]
  R -->|attributions| P[Agent]
  R -->|published_in| S[Source]
  R -->|catalog| C["Catalog<br/>BAFU-2026 v1"]
  A & F & O -.->|kind, role, category| K[Concept]
```

Texts are in English unless they say otherwise: the record's
`default_language` is `en`, so only the German name of the activity
carries a `lang` tag (section 2, **Languages**). The German name is not
in the ecoSpold file; it comes from the release's LCI report (see the
list of changes).

The activity, without its flows:

<!-- example:activity -->

Two of its flows: the largest product input, and the largest emission by
mass. Amounts are per 1 MJ of heat.

<!-- example:flow -->

The flow objects they point to. A product is identified by name,
location and unit; an elementary flow by name, compartment and unit
(ecoSpold 1 has no flow identifiers, see open question 1 in section 18).

<!-- example:flow_object -->

All 16 flows (GSD: geometric standard deviation of the lognormal
distribution; 1.0 means no spread):

<!-- example:flows -->

<!-- example:yaml -->

## How much of the schema it uses

<!-- example:fields -->

One dataset is not a usage survey, so these counts are not evidence of
what is used across a database. They do give a floor. A complete,
calculable unit process with its provenance, from one of the simplest
formats, needs about 80 fields. Most of the schema's other classes are
untouched here: impact assessment, product system models, parameters,
allocation factors, data quality systems, compliance declarations,
costs and social data. Some of these are needed by other formats
and databases. Others may be candidates for removal, and the usage lens
(section 17) is the way to decide which.

## What the conversion leaves out

The example fills only the fields it needs to show the core. These are
the parts of the source that the conversion does not carry over:

- **Duplicated local text.** `localName`, `localCategory` and
  `localSubCategory` are identical to the English values in this file,
  although `localLanguageCode` says German. The activity's German name
  is taken from the LCI report instead.
- **Flags with their default value**: `energyValues="0"`,
  `impactAssessmentResult="false"`, `datasetRelatesToProduct="true"`,
  `internalVersion="0.0"`.
- **`dataValidForEntirePeriod="true"`.** The schema has no field for it:
  data are assumed valid for their whole time period (section 17,
  dropped fields).
- **Empty or placeholder text**: the time period text `undefined`, and
  representativeness `extrapolations="none"`, `productionVolume="na"`,
  `uncertaintyAdjustments="none"`.
- **Publication codes**: `copyright`, `accessRestrictedTo`,
  `dataPublishedIn`. In the common schema these belong to the catalog
  (`Catalog.publication`), not to one dataset. `dataPublishedIn="0"`
  means "not published", although the dataset names a published source.
- **The source's full citation text**, its `sourceType` code, and the
  `additionalAuthors` attribute, which is empty in this file.
- **Contact details** of the people involved: the address, e-mail and
  telephone fields are `anonymised` in the release. Only names are kept.
- **Categories of product flows.** The products' ecoSpold 1 categories
  (for example `natural gas\cogeneration\power unit\infrastructure`) are
  dropped. The categories of elementary flows are kept, as compartments.
- **The export header**: `generator`, `number` and `timestamp` on the
  `dataset` element.

## What the example found in the schema

Writing the example turned up problems that the field-by-field mappings
had not:

1. **References could not be validated.** LinkML treats a field with
   `inlined: false` as a reference only if the target class has an `id`
   marked `identifier: true`. No class had one, and four referenced
   classes (`Flow`, `DatasetRecord`, `ActivityInstance`, `DQIndicator`)
   had no `id` at all. This is fixed: the `id`s are identifiers, the four
   classes have minted `id`s, and section 2 describes how they are
   minted. Identifiers are one of the two kinds of required field; the
   other is `Distribution.type` (item 3).
2. **Concept IRIs are not defined.** Section 16 names the concept schemes
   ("flow roles", "flow types", ...) but no IRIs for their concepts. The
   example mints its own (`ex:flow-roles/to-environment`). A published
   vocabulary is needed before two converters can agree on them.
3. **A distribution did not say which kind it is.** The uncertainty of
   each flow is a `LogNormal`, but in the data it was only recognisable by
   its field names (`geometric_mean`, `geometric_sd`). This is fixed:
   `Distribution` is abstract and has a required type designator, so each
   distribution now says `type: lca:LogNormalDistribution` and is
   validated against that class only (section 6).
4. **The providers of the inputs are not named.** "Natural gas, low
   pressure, at consumer" (CH) can be linked to the activity that supplies
   it only by name, location and unit (section 18, question 14).
5. **The allocation is invisible.** The dataset is already allocated. The
   common schema could describe the multi-output process with
   `Flow.is_functional` and `AllocationFactor`, but ecoSpold 1 publishes
   only the result, so the example can say that allocation happened only
   in the description text.
