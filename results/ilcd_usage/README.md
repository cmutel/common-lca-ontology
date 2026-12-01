# ILCD usage lens: how process and flow documentation fields are used

**Usage-derived.** Everything in this directory describes how published ILCD
data sets are actually filled in, not what the schema allows. It covers process
data sets (including their exchanges) and flow data sets only. Contacts,
sources, flow properties, unit groups, LCIA methods and life cycle models were
not surveyed.

## Provenance

**Corpus.** 10,259 process data sets and 134,700 flow data sets (126,397
elementary, 8,303 product, waste or other flows) from 12 ILCD data packages
published by 10 providers, retrieved in May 2025:

| Package | Source | Retrieved |
|---|---|---|
| Blonk EF 3.1 AGROFOOD, FEED, RENEWABLES | https://lcdn.blonkconsultants.nl/ | 2025-05-28 |
| Cobalt Institute | https://lca-data.cobaltinstitute.org/ | 2025-05-28 |
| ecosystem WEEE | https://weee-lci.ecosystem.eco/ | 2025-05-28 |
| ESIG | https://data.esig.org | 2025-05-02 |
| Hydrogen (EF-SDP) | https://eplca.jrc.ec.europa.eu/EF-SDP/ | 2025-05-02 |
| Hyguide | https://fc-hyguide.eu/lca-data-sets.html | 2025-05-12 |
| JRC EF 3.1 representative products | https://eplca.jrc.ec.europa.eu/EF-node/ | 2025-05-28 |
| KEITI | http://133.186.241.65/ | 2025-05-28 |
| KRICT | https://lcdn-krictlci.com/ | 2025-05-28 |
| TianGong | https://github.com/linancn/TianGong-LCA-Data (last commit 2025-04-05) | 2025-05-02 |

Only files directly inside each package's `processes` and `flows` directories
are counted. The corpus is kept locally (`~/Sync/Projects/IZA-ILCD/ilcd-data/`),
not in this repository. **Bias:** TianGong and the three Blonk packages hold 87%
of the process data sets, and most packages follow Environmental Footprint (EF)
conventions. No EPD (eILCD extension) data is included. Provider-averaged
figures are therefore given alongside pooled ones.

**Field survey** (`survey/`). These files are copied unchanged from
[bw_ilcd](https://github.com/cauldron/bw_ilcd) `dev/field-analysis/`, branch
`mv-ilcd-field-survey`, commit `b01d8dde1e06d9e1a67d00aff87314e2915f65c9`.
Their column definitions and methods are in that directory's `README.md`, and
their interpretation is in `docs-src/mv-ilcd.md` ("Minimum Viable ILCD"). They
include up to five most common values per field, which are verbatim excerpts of
public data sets with email addresses masked. The `class_*` columns come from
1,581 sampled values that were classified with the help of a language model.
This is the same survey as the one reported in the Vellum readme.

**Extracted values.** `bw_ilcd.analysis.fields.extract_directories` at the
commit above, run on 2026-12-01. The output (`extracted-processes.jsonl`,
`extracted-flows.jsonl`, about 580 MB) is kept outside the repository in
`~/Sync/Projects/IZA-ILCD/extracted/`.

## Files

| File | Content | Produced by |
|---|---|---|
| `survey/fields-*.csv` | bw_ilcd field survey: usage, common values, decisions, value classes | copied, see above |
| `information_content.csv` | One row per (kind, field): information metrics and tier | `scripts/ilcd_information_content.py` |
| `calibration.csv` | Per-value metrics vs. the 1,581 classified values (AUC) | same |
| `calibration_fields.csv` | Field-level metrics vs. the survey's class shares (Spearman), and the mean class shares per tier | same |
| `eilcd_fields.csv` | Every eILCD process/flow path of `mappings/eilcd_to_common.csv`, with survey usage and tier | `scripts/ilcd_usage_join.py` |
| `common_targets.csv` | Every common schema target reached from an eILCD process/flow path, with a usage verdict | same |
| `conclusions.md` | Hand-written findings | |

`kind` is `processes`, `exchanges`, `flows-product` or `flows-elementary`
(split on `modellingAndValidation/LCIMethod/typeOfDataSet`). Field names are
the dotted XML paths of the bw_ilcd survey, relative to the data set root,
without namespace prefixes; attributes are `element@attribute`.

To reproduce:

```
# 1. extract values (bw_ilcd environment, plus xmlschema, which bw_ilcd.analysis imports)
python -c "from pathlib import Path; from bw_ilcd.analysis.fields import extract_directories as x; \
  [x(Path('ilcd-data'), Path(f'extracted/extracted-{k}.jsonl'), kind=k, workers=8) for k in ('processes', 'flows')]"
# 2. metrics and calibration (about 2.5 minutes)
uv run scripts/ilcd_information_content.py --extracted extracted --evidence <bw_ilcd>/dev/field-analysis/evidence
# 3. join with the mapping
python scripts/ilcd_usage_join.py
```

## Method: information metrics

The question: how much does a field's value tell us about *this* data set,
beyond what we already know from who published it, the field's own templates,
and the data set's identity fields? Identity fields are the name parts,
location, classification and reference year of a process; the name parts, CAS
number, formula, classification or category and location of a flow.

Before anything is computed, placeholder values (`None`, `-`, `n/a`, `0` in
text fields, unreplaced template instructions; bw_ilcd's own pattern) are
treated as missing. `share_used` in `information_content.csv` is therefore the
share of data sets with an *informative* value; the survey's `share_used`
includes placeholders. Exchanges are only available as per-data-set summaries
(the 50 most common values of a few fields), so they get fewer metrics.

| Column | Metric | Reads as |
|---|---|---|
| `entropy_bits`, `entropy_given_provider_bits` | Shannon entropy of the values, overall and within providers | |
| `provider_explained_share` | 1 − H(V \| provider) / H(V) | share of the variation that only says who published the data set |
| `effective_values_per_provider_median` | 2^H within each provider, median over providers | "this field takes about N values per database" |
| `masked_entropy_bits`, `template_explained_share` | Entropy after masking numbers and identity-field values | variation that is substitution into a template |
| `share_exact_repeat5`, `share_near_duplicate5` | Share of uses whose value is repeated in ≥ 5 data sets, exactly or as a near-duplicate (MinHash, Jaccard ≥ 0.8 on character 5-grams, numbers masked) | |
| `g3_provider`, `g3_provider_class` | g3 error of the dependency provider → value (and provider + classification → value), over groups of ≥ 3 data sets: the share of data sets that would have to be removed for the value to be fully determined | 0 = one value per provider |
| `novel_bytes_*`, `novel_ratio_mean` | Conditional compression. Each provider's data sets are split in two folds by file name; a zstd raw-content dictionary of one fold's values scores the other fold. `novel_bytes` = compressed size of (identity fields + value) minus that of (identity fields); `_provider_only` without identity fields; `novel_ratio` = novel bytes / compressed size of the value alone. Only providers with ≥ 30 uses. | bytes not predictable from the provider's other data sets |
| `novel_token_share_mean` | Share of a value's word types (≥ 3 characters) that occur neither in another field of the same data set nor in ≥ 20 % of the provider's values of this field | |
| `has_*` | Share of values containing a quantity with a unit, a year, a URL/DOI, an email, a CAS number, a UUID, the word "synonym", or CJK/Hangul script | structured data inside prose |
| `rare` | Informative values in < 5 % of data sets, or ≤ 2 providers | |

**Tiers** (`tier`), in this order:

1. `too few uses`: no provider has three or more data sets with a value.
2. `constant per provider`: `g3_provider` < 0.1, i.e. at least 90 % of data sets have their provider's usual value.
3. `varies within provider`: anything else that is not prose: identifiers, codes, dates, numbers, enumerations, references, classifications, and text fields whose median informative value is shorter than 30 characters.
4. For prose: `specific text` (`novel_token_share_mean` ≥ 0.25), `mixed text` (≥ 0.05), `templated text` (< 0.05).

Exchanges get only `constant per provider` / `varies within provider`, or `not assessed` for prose. "Varies" is not the same as "carries information about the product": UUIDs, version numbers and time stamps vary by construction. Use the survey's `decision` (`auto` = can be generated) alongside.

## Calibration against the classified values

The survey classified 1,581 sampled values with model assistance (specific,
misplaced, redundant, provider boilerplate, generic, placeholder). 1,154
of them belong to providers large enough for the per-value metrics.

**Field level** (`calibration_fields.csv`, 35–37 classified fields; shares
renormalized to non-placeholder values). Spearman correlation with the share of
specific or misplaced content:

| Metric | ρ |
|---|---|
| `novel_ratio_mean` | 0.87 |
| `g3_provider` | 0.80 |
| `novel_token_share_mean` | 0.80 |
| `share_near_duplicate5` | −0.79 |
| `share_exact_repeat5` | −0.74 |
| `provider_explained_share` | −0.62 |
| `novel_bytes_provider_median` | 0.43 |

Mean share of specific or misplaced content in the classified fields of each
tier: `specific text` 80 % (8 fields), `varies within provider` 57 % (6),
`mixed text` 40 % (10), `templated text` 6 % (2), `constant per provider` 2 % (11).

**Value level** (`calibration.csv`). AUC for specific (A) against boilerplate,
generic or placeholder (D–F), pooled / within the same field:
`novel_token_share` 0.70 / 0.75, `novel_bytes` 0.56 / 0.64, `novel_ratio`
0.68 / 0.49. Redundant (C) against specific or misplaced (A, B):
`other_field_token_share` 0.74 / 0.72.

**Reading.** The scripted metrics rank *fields* about as the manual
classification does, and can replace it for triage. They classify *individual
values* only moderately (token metrics) or not at all (compression within a
field). Absolute novel bytes is confounded with length: specific values are
often short (years, volumes, periods; median 74 characters in the sample),
boilerplate is long (median 722) but compresses well, and both end up at about
5 novel bytes. Compression also counts a product-specific value shared by a
batch of a provider's data sets as predictable, which a human reader does not.
Judgements on individual values still need the manual check. The calibration
labels are themselves model-assisted and not yet spot-checked in full.

## Not done

- Contacts, sources, flow properties, unit groups, LCIA methods, life cycle
  models, and LCIA results.
- Embedding-based "on-topic" scores (does a value fit its own field's
  definition better than another field's?), which would make "misplaced"
  scriptable.
- Corpus breadth: no EPD/ÖKOBAUDAT, ProBas, ELCD or Sphera data.
