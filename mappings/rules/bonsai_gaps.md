# BONSAI core ontology → common schema: gaps and schema issues

Schema-derived only. BONSAI is a **reference ontology**, not an exchange
format, and no one publishes LCA data in it, so it has no usage lens.

- Source: `software/bonsai-ontology/core/ontology_v0.2.ttl` (BONSAI core
  v0.2, `owl:versionInfo` "Version 0.2 - 2022-03-15"), from
  https://github.com/BONSAMURAIS/ontology at commit
  `482fe241f74548a5e26faea3f44f186975fc04b9` (2022-04-12), retrieved
  2026-10-20. This is the version Ghose et al. (2021) cite.
- Inventory: `inventories/bonsai_core.csv` (21 rows: 8 classes, 13
  domain/property pairs from 12 properties; `hasLocation` has a union
  domain and is listed for both `Activity` and `Agent`).
- Rules: `mappings/rules/bonsai.csv`. Result:
  `mappings/bonsai_to_common.csv`.

## Result

Every BONSAI term maps: 8 `exact`, 10 `close`, 1 `narrower`, 2 `related`,
0 `unmapped`. This is expected, since the common schema was built on the
BONSAI core (schema section 1). The `close` relations are mostly
structural: the schema puts a BONSAI link one step further away, for
example the determining flow inside `QuantitativeReference` or the location
inside `Geography`. Some invert a BONSAI link: `performs` becomes
`Activity.performed_by`, and `isInputOf` / `isOutputOf` become
`Activity.flows` plus `Flow.direction`.

How BONSAI relates to the formats (from `results/schema_usage.csv`):

- BONSAI maps to 15 schema fields. 8 of them are in the 57-field core
  shared by all three format lineages: `Activity.geography`,
  `Activity.time`, `Geography.location`, `Flow.flow_object`,
  `Flow.direction`, `PropertyValue.quantity`, `PropertyValue.amount` and
  `QuantitativeReference.flows`.
- Two schema fields are filled only by BONSAI: `Activity.performed_by`
  and `QuantityKind.is_balanceable`. No exchange format records who
  performs an activity or whether a quantity is conserved.
- The other 49 core fields have no BONSAI counterpart: identity, name,
  description and classification of resources; units; uncertainty; CAS
  number and formula; parameters and allocation; sources, review,
  versions and copyright. BONSAI leaves these to other vocabularies (IRIs,
  `rdfs:label`, OM 2) or leaves them out on purpose.

## Gaps (BONSAI concepts the schema holds only indirectly)

| BONSAI | What is lost | Proposal |
|---|---|---|
| `BalanceableProperty.isProportionalTo` → `ReferenceUnit` | BONSAI names the reference of a property amount explicitly. In the schema, a `PropertyValue` amount is always per reference unit of the flow object or flow that owns it, so a property relative to some other reference cannot be stated. | None for now. No format needs it. |
| `ReferenceUnit.hasReferenceFlowObject` | BONSAI's reference unit points to a flow object. The schema points to the determining *flow*, whose `flow_object` is that flow object. A reference unit that is not tied to a flow of the activity, such as "per year", is only text (`QuantitativeReference.functional_unit`). | None. ILCD's "production period" and "other parameter" reference kinds have the same problem. |
| `Agent` | BONSAI's agent is by definition the one who performs an activity; the schema's `Agent` is any `prov:Agent`. | None. The performer role is kept by `Activity.performed_by`. |

## Issues in BONSAI v0.2 (as published)

1. **All eight classes are `rdfs:subClassOf skos:ConceptScheme`.** Taken
   literally, every activity, flow and agent is a concept scheme. The
   comments on `ActivityType`, `FlowObject` and `BalanceablePropertyType`
   ("contains the labels of ...") suggest the instances are meant to be
   `skos:Concept`s in a scheme. The common schema follows the comments, so
   `ActivityType` is a subclass of `skos:Concept`, and it ignores the
   axiom for `Activity`, `Flow` and `Agent`.
2. **`hasLocation` has range `schema:location`**, which is a schema.org
   *property*, not a class. `schema:Place` was presumably meant; the common
   schema uses `schema:Place` for `Location`. The union domain is also
   written with `rdfs:type owl:Class` where `rdf:type` is meant (line 183),
   so the blank node is not typed as a class. The `schema:` prefix is
   `http://schema.org/`, while schema.org's canonical IRIs now use https.
3. **Functional properties that restrict LCA content:**
   - `hasBalanceableProperty` is functional, so a flow can have at most one
     balanceable property. It cannot have, for example, dry mass and carbon
     content at the same time, although the ecoSpold 2 schema allows several
     properties per exchange. The schema allows a list.
   - `hasDeterminingFlow` is functional, so an activity has one determining
     flow. This rules out multi-output activities with several determining
     flows. TIDAS has the same restriction on `referenceToReferenceFlow`
     (`results/tidas_vs_eilcd/conclusions.md` §3c). The schema allows
     several.
   - `isInputOf` and `isOutputOf` are functional, so a flow has at most one
     source activity and one target activity. This matches BONSAI's
     definition of a flow as an exchange between two activities, and it fits
     every format, where an exchange belongs to one dataset.
4. **The flow amount has no reference.** In v0.1 `proportionalTo` had
   domain `Flow`; v0.2 moved it to `BalanceableProperty`. In v0.2 only
   balanceable properties are proportional to a `ReferenceUnit`, and the
   numeric value of a `Flow` itself (an `om2:Measure`) is not linked to
   any reference. Every format states its exchange amounts per quantitative
   reference; the schema says so in the doc of `Flow.amount`.
5. **Licence mismatch.** The repository is BSD 3-Clause; the Turtle header
   declares CC BY 3.0 (`cc:license`).

## Issue in the common schema found while mapping

- `PropertyValue` is declared `sub_class_of bont:BalanceableProperty`, but
  it also carries non-conserved quantities such as density, which ILCD,
  ecoSpold 2 and olca store as flow properties. Only a `PropertyValue`
  whose `quantity` has `is_balanceable = true` is a
  `bont:BalanceableProperty`. Proposal: drop the `sub_class_of`, and state
  the condition in the class doc (or as a SHACL rule when the schema is
  serialised). Not changed here; see schema section 18, question 11.
