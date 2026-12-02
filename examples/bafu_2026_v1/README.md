# Example dataset: BAFU 2026 v1, converted to the common schema

`cogen_heat_jakobsberg.yaml` is one dataset from the Swiss federal LCI
database, converted to the common schema. It is the worked example of the
documentation site (`docs_src/example.md`).

## Terms of use

**This directory is not under the repository's MIT licence.** The file is
*Modified Data* in the sense of the BAFU terms of use (version dated
2026-06-23, sections 1.6 and 3), and it is shared under those terms.

- Source and credit: "Life Cycle Inventory database of the Swiss Federal
  Administration, BAFU:2026" (release BAFU-2026 v1).
- This is a modified dataset, not the original. BAFU has not endorsed it
  or its use.
- The changes are listed below (terms of use, sections 3.2 and 3.3).
- The LCI reports that document the dataset are not included.

## Provenance

| | |
|---|---|
| Database | BAFU-2026 v1, ecoSpold 1 files (an openLCA export: `generator="openLCA"`) |
| Dataset | `process_a1d97f81-0932-3069-84cc-8ce236ae83f3.xml`: "Heat, at cogen 160kWe Jakobsberg, allocation exergy", ecoSpold 1 dataset number 358990 |
| Local copy | `~/Sync/Documents/LCA/BAFU/2026 v1/ecoSpold files/` on the maintainer's machine (release files dated 2026-04-29); not in this repository |
| Converted by | `scripts/build_example.py`, run 2026-12-02 |
| Checked by | `scripts/build_docs.py`, which validates every object against `ontology/common_schema.yaml` (LinkML) |

To regenerate the example:

```
uv run scripts/build_example.py "<path to>/process_a1d97f81-0932-3069-84cc-8ce236ae83f3.xml"
```

## Changes to the original dataset

No amount, unit or flow was changed, added or removed. All 16 exchanges
are present with their original mean values. The changes are about form,
plus a deliberate selection of fields.

1. **Format.** The ecoSpold 1 XML is restated in the common schema (YAML),
   following the rules in `mappings/rules/ecospold1.csv`.
2. **Identifiers.**
    - The dataset UUID, which openLCA appended to the general comment
      ("UUID: ..."), becomes the activity `id` and is removed from the
      description text.
    - ecoSpold 1 has no identifiers for flows, persons, sources, units,
      locations or categories, so IRIs are minted for them in an `ex:`
      example namespace (common schema section 2). Flow objects are
      identified by name, compartment and unit (elementary flows), or by
      name, location and unit (products).
    - Each exchange gets the IRI `<dataset UUID>#<position>`. Its ecoSpold 1
      `number` is kept in `other_ids`, like the dataset number of the
      activity.
3. **Uncertainty.** `standardDeviation95` (the square of the geometric
   standard deviation, GSD²) becomes the geometric standard deviation
   `geometric_sd` = √(standardDeviation95), rounded to 6 digits. The mean
   value is kept as the geometric mean. `uncertaintyType` 1 becomes
   `type: lca:LogNormalDistribution`.
4. **Dates.** The months of the time period (`2000-01`, `2000-12`) become
   the first and last day of those months. The dataset timestamp loses its
   milliseconds.
5. **CAS numbers.** Leading zeros are removed (`000124-38-9` →
   `124-38-9`).
6. **Text.**
    - The `includedProcesses` text is appended to the technology
      description.
    - Trailing line breaks are removed from the exchange comments.
7. **Codes become concepts.** ecoSpold 1 codes (input and output groups,
   dataset type, categories) become concepts in named schemes. The
   `infrastructureProcess` flag of the activity and of each product
   becomes a classification in the scheme "infrastructure"
   (`infrastructure` or `not infrastructure`). A category
   and its subcategory become a two-level hierarchy; the subcategory text
   is kept whole, including backslashes (`natural gas\cogeneration`).
8. **German name added.** The ecoSpold file has no German name: its
   `localName` repeats the English one, although `localLanguageCode` is
   `de`. The German name "Nutzwärme, ab BHKW 160kWel Jakobsberg,
   Allokation Exergie" is taken from the table of English and German
   dataset names in the LCI report of the release (Heck T. 2007,
   *Wärme-Kraft-Kopplung*, ecoinvent report No. 6, part XIV, p. 20) and
   added as a second, German-tagged name.
9. **Fields left out.** These are listed on the example page of the
   documentation site, under "What the conversion leaves out". Examples:
   local (German-language) names and categories, which are identical to
   the English ones in this file, the source's full citation text, and the
   anonymised contact details of the people involved.
