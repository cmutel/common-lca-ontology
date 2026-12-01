# /// script
# requires-python = ">=3.11"
# dependencies = ["orjson>=3", "zstandard>=0.22", "datasketch>=1.6", "numpy>=1.26"]
# ///
"""Estimate how much information each ILCD documentation field carries in real data.

Usage-derived. Complements the field survey of bw_ilcd (`bw_ilcd.analysis.fields`,
"Minimum Viable ILCD"), whose per-field statistics and model-assisted value
classification are copied to results/ilcd_usage/survey/. This script asks a
narrower question: how much does a field's value tell us about *this* data set,
beyond what we already know from (a) who published it, (b) the field's own
templates, and (c) the data set's identity fields (name, location,
classification, reference year)?

Inputs
    <extracted>/extracted-processes.jsonl  output of bw_ilcd.analysis.fields.extract_directories
    <extracted>/extracted-flows.jsonl      (one JSON object per data set; not in this repo,
                                           about 1 GB, derived from the IZA-ILCD corpus)
    results/ilcd_usage/survey/fields-*.csv field types and bw_ilcd decisions
    <evidence>/<kind>/<field>.md           bw_ilcd evidence pages; their tables of
                                           classified values are the calibration labels

Outputs (results/ilcd_usage/)
    information_content.csv   one row per (kind, field): metrics and information tier
    calibration.csv           how well each per-value metric separates the labelled classes

Usage
    uv run scripts/ilcd_information_content.py --extracted DIR --evidence DIR

Metrics are described in results/ilcd_usage/README.md. Nothing in the outputs
quotes data set content.
"""

import argparse
import csv
import math
import random
import re
import zlib
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

import orjson
import zstandard as zstd
from datasketch import MinHash, MinHashLSH

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "ilcd_usage"
SURVEY = OUT / "survey"

KINDS = ["processes", "flows-product", "flows-elementary", "exchanges"]

# Fields which say what a data set *is*. Their values are the context for the
# conditional compression, and are masked to find templates.
IDENTITY = {
    "processes": [
        "processInformation.dataSetInformation.name.baseName",
        "processInformation.dataSetInformation.name.treatmentStandardsRoutes",
        "processInformation.dataSetInformation.name.mixAndLocationTypes",
        "processInformation.dataSetInformation.name.functionalUnitFlowProperties",
        "processInformation.geography.locationOfOperationSupplyOrProduction@location",
        "processInformation.dataSetInformation.classificationInformation.classification.class",
        "processInformation.time.referenceYear",
    ],
    "flows": [
        "flowInformation.dataSetInformation.name.baseName",
        "flowInformation.dataSetInformation.name.treatmentStandardsRoutes",
        "flowInformation.dataSetInformation.name.mixAndLocationTypes",
        "flowInformation.dataSetInformation.name.flowProperties",
        "flowInformation.dataSetInformation.CASNumber",
        "flowInformation.dataSetInformation.sumFormula",
        "flowInformation.dataSetInformation.classificationInformation.classification.class",
        "flowInformation.dataSetInformation.classificationInformation.elementaryFlowCategorization.category",
        "flowInformation.geography.locationOfSupply",
    ],
}
CLASS_FIELD = {
    "processes": "processInformation.dataSetInformation.classificationInformation.classification.class",
    "flows-product": "flowInformation.dataSetInformation.classificationInformation.classification.class",
    "flows-elementary": "flowInformation.dataSetInformation.classificationInformation.elementaryFlowCategorization.category",
}
FLOW_TYPE = "modellingAndValidation.LCIMethod.typeOfDataSet"

COMPRESSION_SAMPLE = 2000  # data sets per provider and field for the compression metric
MIN_PROVIDER_USES = 10  # fewer uses give no meaningful provider vocabulary
MIN_COMPRESSION_USES = 30  # with fewer, two folds can't separate boilerplate from specific content
NEAR_DUP_THRESHOLD = 0.8  # Jaccard similarity of character 5-grams
NEAR_DUP_MIN_DATASETS = 5
NEAR_DUP_MAX_DISTINCT = 30000
FREQUENT_TOKEN_SHARE = 0.2  # tokens in this share of a provider's values are its vocabulary
DICT_MAX_BYTES = 1 << 20
LEVEL = 6

# Same as bw_ilcd.analysis.fields: values without content. They are treated as
# missing here, because alternating between "None" and "-" is not information.
PLACEHOLDER = re.compile(
    r"""^[\W_]*(
        |none|null|nil|no|n[/.]?a\.?|nan|not\s+(applicable|available|relevant|known)
        |unknown|undefined|unspecified|no\s+(data|information|comment|comments)
        |tbd|todo|to\s+be\s+(defined|determined|completed)|test|xxx+|string|text
        |0+|-+
    )[\W_]*$""",
    re.IGNORECASE | re.VERBOSE,
)
TEMPLATE_LEFTOVER = re.compile(r"please\s+(write|enter|insert|specify|fill)|lorem ipsum|\[for\s+\w+", re.IGNORECASE)
WORD = re.compile(r"\w+", re.UNICODE)
NUMBER = re.compile(r"\d+([.,]\d+)*")
WHITESPACE = re.compile(r"\s+")
DETECTORS = {
    "quantity": re.compile(
        r"\d(?:[.,]?\d)*\s?(?:%|kg|mg|g|t|kt|Mt|kWh|MWh|GWh|TWh|Wh|MJ|GJ|kJ|TJ|m3|m³|m2|m²|km|mm|cm|"
        r"l|L|ml|ppm|°C|tkm|pkm|vkm|MW|kW|GW|bar|Pa|kPa|MPa|ha|yr|years?)(?![\w])"
    ),
    "year": re.compile(r"(?<!\d)(?:19[5-9]\d|20[0-4]\d)(?!\d)"),
    "url_or_doi": re.compile(r"https?://|www\.|\bdoi\b|10\.\d{4,9}/", re.IGNORECASE),
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "cas": re.compile(r"(?<![\d-])\d{2,7}-\d{2}-\d(?![\d-])"),
    "uuid": re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE),
    "synonym_label": re.compile(r"\bsynonyms?\b", re.IGNORECASE),
    "cjk_or_hangul": re.compile(r"[一-鿿가-힯]"),
}
TEXT_FIELDS: set[str] = set()  # filled from the survey's field types


def normalize(text: str) -> str:
    return WHITESPACE.sub(" ", text).strip().lower()


def entry_value(entries: list[dict], language: str = "en") -> str:
    """Same reduction as bw_ilcd.analysis.fields.entry_value"""
    preferred = [obj for obj in entries if obj.get("lang") in (language, None)]
    values = [obj["text"] or obj.get("ref") or obj.get("uri") or "" for obj in (preferred or entries)]
    return " | ".join(filter(None, values))


def is_placeholder(value: str) -> bool:
    return bool(PLACEHOLDER.match(value) or TEMPLATE_LEFTOVER.search(value))


def fold(file: str) -> int:
    return zlib.crc32(file.encode()) % 2


def entropy(counts) -> float:
    n = sum(counts)
    return -sum(c / n * math.log2(c / n) for c in counts if c) if n else 0.0


# ---------------------------------------------------------------- loading


def load(extracted: Path) -> dict[str, list[dict]]:
    """Data sets by kind. Each data set: provider, file, values {field: str}, exchanges."""
    kinds = defaultdict(list)
    for name in ["processes", "flows"]:
        with open(extracted / f"extracted-{name}.jsonl", "rb") as f:
            for line in f:
                ds = orjson.loads(line)
                if ds["error"]:
                    continue
                values = {
                    k: v
                    for k, v in ((k, entry_value(e)) for k, e in ds["fields"].items())
                    if v and not (k in TEXT_FIELDS and is_placeholder(v))
                }
                item = {"provider": ds["provider"], "file": ds["file"], "values": values}
                if name == "processes":
                    kinds["processes"].append(item)
                    exchanges = ds["summarized"].get("exchanges")
                    if exchanges:
                        kinds["exchanges"].append(
                            {"provider": ds["provider"], "file": ds["file"], "summary": exchanges}
                        )
                elif values.get(FLOW_TYPE) == "Elementary flow":
                    kinds["flows-elementary"].append(item)
                else:
                    kinds["flows-product"].append(item)
    return kinds


def survey_types() -> dict[tuple[str, str], dict]:
    result = {}
    for kind in KINDS:
        with open(SURVEY / f"fields-{kind}.csv", newline="") as f:
            for row in csv.DictReader(f):
                result[(kind, row["field"])] = row
    return result


# ---------------------------------------------------------------- labels


def load_labels(evidence: Path) -> list[dict]:
    """Classified sample values from the bw_ilcd evidence pages"""
    labels = []
    for kind in KINDS:
        for page in sorted((evidence / kind).glob("*.md")):
            field = page.stem
            in_table = False
            for line in page.read_text().splitlines():
                if line.startswith("| Id | Data provider"):
                    in_table = True
                    continue
                if not in_table or not line.startswith("| "):
                    in_table = in_table and line.startswith("|")
                    continue
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) < 8 or not cells[0].isdigit():
                    continue
                labels.append(
                    {
                        "kind": kind,
                        "field": field,
                        "provider": cells[1],
                        "weight": int(cells[2]),
                        "class": cells[3][0],
                        "value": " | ".join(cells[6:-1]),
                        "file": cells[-1],
                    }
                )
    return labels


# ---------------------------------------------------------------- per-field metrics


def near_duplicate_shares(values: Counter) -> tuple[float, float]:
    """Share of uses with a value repeated in >= N data sets, exactly and approximately"""
    total = sum(values.values())
    exact = sum(c for c in values.values() if c >= NEAR_DUP_MIN_DATASETS) / total
    distinct = [v for v in values if len(v) >= 20]
    if len(distinct) < 2:
        return exact, exact
    if len(distinct) > NEAR_DUP_MAX_DISTINCT or all(DETECTORS["uuid"].fullmatch(v) for v in distinct[:100]):
        # identifiers, not text
        return exact, float("nan")
    lsh = MinHashLSH(threshold=NEAR_DUP_THRESHOLD, num_perm=64)
    hashes = {}
    for i, v in enumerate(distinct):
        norm = NUMBER.sub("0", normalize(v))
        m = MinHash(num_perm=64, seed=1)
        m.update_batch([norm[j : j + 5].encode() for j in range(max(1, len(norm) - 4))])
        hashes[i] = m
        lsh.insert(i, m)
    parent = list(range(len(distinct)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, m in hashes.items():
        for j in lsh.query(m):
            parent[find(i)] = find(j)
    cluster = Counter()
    for i, v in enumerate(distinct):
        cluster[find(i)] += values[v]
    near = sum(values[v] for i, v in enumerate(distinct) if cluster[find(i)] >= NEAR_DUP_MIN_DATASETS)
    near += sum(c for v, c in values.items() if len(v) < 20 and c >= NEAR_DUP_MIN_DATASETS)
    return exact, near / total


def g3(rows: list[tuple], key) -> tuple[float, float]:
    """
    g3 error of the dependency key(row) -> value, and the share of rows it is
    computed on. Only groups with at least 3 rows count, otherwise a near-unique
    key would trivially "determine" everything.
    """
    groups = defaultdict(Counter)
    for row in rows:
        groups[key(row)][row[-1]] += 1
    kept = [g for g in groups.values() if sum(g.values()) >= 3]
    n = sum(sum(g.values()) for g in kept)
    if not n:
        return float("nan"), 0.0
    return 1 - sum(max(g.values()) for g in kept) / n, n / len(rows)


class Compressor:
    """Conditional compressed size, given a provider dictionary from the other fold"""

    def __init__(self, dictionary: bytes | None):
        params = dict(level=LEVEL, write_checksum=False, write_content_size=False, write_dict_id=False)
        if dictionary:
            d = zstd.ZstdCompressionDict(dictionary, dict_type=zstd.DICT_TYPE_RAWCONTENT)
            self.cctx = zstd.ZstdCompressor(dict_data=d, **params)
        else:
            self.cctx = zstd.ZstdCompressor(**params)
        self.base = len(self.cctx.compress(b""))
        self.cache = {}

    def size(self, text: str) -> int:
        if text not in self.cache:
            self.cache[text] = len(self.cctx.compress(text.encode())) - self.base
        return self.cache[text]

    def added(self, context: str, value: str) -> int:
        if not context:
            return max(0, self.size(value))
        return max(0, self.size(context + "\n" + value) - self.size(context))


PLAIN = Compressor(None)


def provider_dictionary(values: Counter) -> bytes:
    """Distinct values, most common last (closest to the data being compressed)"""
    parts, size = [], 0
    for value, _ in values.most_common():
        encoded = value.encode() + b"\n"
        if size + len(encoded) > DICT_MAX_BYTES:
            break
        parts.append(encoded)
        size += len(encoded)
    return b"".join(reversed(parts))


def dataset_metrics(kind: str, datasets: list[dict], labelled: set) -> tuple[dict, dict]:
    """Field-level metrics, and per-value metrics for the labelled data sets"""
    identity = IDENTITY["processes" if kind == "processes" else "flows"]
    class_field = CLASS_FIELD[kind]
    by_field = defaultdict(list)  # field -> [(index, provider, value)]
    for i, ds in enumerate(datasets):
        for field, value in ds["values"].items():
            by_field[field].append((i, ds["provider"], value))

    # Token sets per data set, to find tokens which are also in other fields
    def tokens(value):
        return {t for t in WORD.findall(normalize(value)) if len(t) >= 3}

    field_tokens = [{f: tokens(v) for f, v in ds["values"].items()} for ds in datasets]
    token_fields = [Counter(t for tk in ft.values() for t in tk) for ft in field_tokens]

    contexts, masks = [], []
    for ds in datasets:
        ident = [ds["values"].get(f, "") for f in identity]
        contexts.append(ident)
        masks.append(sorted({v for v in ident if len(v) > 3}, key=len, reverse=True))

    fields, per_value = {}, {}
    for field, rows in by_field.items():
        n = len(rows)
        values = Counter(v for _, _, v in rows)
        by_provider = defaultdict(list)
        for i, p, v in rows:
            by_provider[p].append((i, v))

        # 1. Entropy, and the share explained by the provider
        h = entropy(values.values())
        h_given_p = sum(len(r) / n * entropy(Counter(v for _, v in r).values()) for r in by_provider.values())
        eff = [2 ** entropy(Counter(v for _, v in r).values()) for r in by_provider.values()]

        # 2. Templates
        own = field in identity
        masked = Counter()
        for i, _, v in rows:
            m = v
            if not own:
                for s in masks[i]:
                    m = m.replace(s, "<id>")
            masked[NUMBER.sub("<n>", normalize(m))] += 1
        h_masked = entropy(masked.values())
        exact5, near5 = near_duplicate_shares(values)

        # 3. Dependencies
        g3_rows = [(datasets[i]["provider"], datasets[i]["values"].get(class_field, ""), v) for i, _, v in rows]
        g3_p, _ = g3(g3_rows, key=lambda r: r[0])
        g3_pc, g3_pc_cover = g3(g3_rows, key=lambda r: (r[0], r[1]))

        # 4. Conditional compression, per provider with >= MIN_COMPRESSION_USES uses
        novel, novel_p, ratio, provider_means = [], [], [], {}
        for p, prow in by_provider.items():
            if len(prow) < MIN_COMPRESSION_USES:
                continue
            folds = [Counter(), Counter()]
            for i, v in prow:
                folds[fold(datasets[i]["file"])][v] += 1
            comp = [Compressor(provider_dictionary(folds[1])), Compressor(provider_dictionary(folds[0]))]
            rng = random.Random(f"{kind}-{field}-{p}")
            sample = [r for r in prow if (field, datasets[r[0]]["file"]) in labelled]
            rest = [r for r in prow if (field, datasets[r[0]]["file"]) not in labelled]
            sample += rng.sample(rest, min(len(rest), COMPRESSION_SAMPLE))
            p_novel = []
            for i, v in sample:
                c = comp[fold(datasets[i]["file"])]
                ctx = "\n".join(x for f, x in zip(identity, contexts[i]) if f != field and x)
                a = c.added(ctx, v)
                b = c.added("", v)
                raw = max(1, PLAIN.size(v))
                novel.append(a)
                novel_p.append(b)
                ratio.append(a / raw)
                p_novel.append(a)
                if (field, datasets[i]["file"]) in labelled:
                    per_value[(field, datasets[i]["file"])] = {
                        "novel_bytes": a,
                        "novel_bytes_provider_only": b,
                        "novel_ratio": a / raw,
                        "provider_frequency": Counter(x for _, x in prow)[v] / len(prow),
                    }
            provider_means[p] = mean(p_novel)

        # 5. Tokens not in other fields, nor in the provider's frequent vocabulary
        token_shares = []
        vocab = {}
        for p, prow in by_provider.items():
            df = Counter(t for i, _ in prow for t in field_tokens[i][field])
            vocab[p] = (
                {t for t, c in df.items() if c >= FREQUENT_TOKEN_SHARE * len(prow)}
                if len(prow) >= MIN_PROVIDER_USES
                else set()
            )
        for i, p, v in rows:
            tk = field_tokens[i][field]
            if not tk:
                continue
            # tokens which at least one other field of the data set also has
            others = {t for t in tk if token_fields[i][t] > 1}
            share = len(tk - others - vocab[p]) / len(tk)
            token_shares.append(share)
            if (field, datasets[i]["file"]) in per_value:
                per_value[(field, datasets[i]["file"])]["novel_token_share"] = share
                per_value[(field, datasets[i]["file"])]["other_field_token_share"] = len(tk & others) / len(tk)

        # 6. Structured content inside the value
        detected = {name: sum(1 for _, _, v in rows if rx.search(v)) / n for name, rx in DETECTORS.items()}

        usable = [m for p, m in provider_means.items()]
        fields[field] = {
            "used": n,
            "share_used": n / len(datasets),
            "median_length": median(len(v) for _, _, v in rows),
            "providers": len(by_provider),
            "entropy_bits": h,
            "entropy_given_provider_bits": h_given_p,
            "provider_explained_share": (1 - h_given_p / h) if h > 0 else float("nan"),
            "effective_values_per_provider_median": median(eff),
            "masked_entropy_bits": h_masked,
            "template_explained_share": (1 - h_masked / h) if h > 0 else float("nan"),
            "share_exact_repeat5": exact5,
            "share_near_duplicate5": near5,
            "g3_provider": g3_p,
            "g3_provider_class": g3_pc,
            "g3_provider_class_coverage": g3_pc_cover,
            "compression_providers": len(usable),
            "novel_bytes_median": median(novel) if novel else float("nan"),
            "novel_bytes_mean": mean(novel) if novel else float("nan"),
            "novel_bytes_provider_median": median(usable) if usable else float("nan"),
            "novel_bytes_provider_only_mean": mean(novel_p) if novel_p else float("nan"),
            "novel_ratio_mean": mean(ratio) if ratio else float("nan"),
            "novel_token_share_mean": mean(token_shares) if token_shares else float("nan"),
            **{f"has_{k}": v for k, v in detected.items()},
        }
    return fields, per_value


def exchange_metrics(datasets: list[dict], labelled: set) -> tuple[dict, dict]:
    """
    Exchanges are summarized in the extraction: per data set, the 50 most common
    values of a few fields, with counts. Entropy and compression use these counts,
    there is no identity context.
    """
    by_field = defaultdict(lambda: defaultdict(Counter))  # field -> provider -> value -> count
    per_dataset = defaultdict(dict)
    total = sum(ds["summary"]["count"] for ds in datasets)
    for ds in datasets:
        for field, data in ds["summary"]["fields"].items():
            for value, count in data["values"]:
                if value:
                    by_field[field][ds["provider"]][value] += count
                    per_dataset[(field, ds["file"])][value] = count
    fields, per_value = {}, {}
    for field, providers in by_field.items():
        values = Counter()
        for c in providers.values():
            values.update(c)
        n = sum(values.values())
        h = entropy(values.values())
        h_given_p = sum(sum(c.values()) / n * entropy(c.values()) for c in providers.values())
        exact5, near5 = near_duplicate_shares(values)
        novel, provider_means = [], {}
        for p, counts in providers.items():
            files = [ds["file"] for ds in datasets if ds["provider"] == p and (field, ds["file"]) in per_dataset]
            if len(files) < MIN_COMPRESSION_USES:
                continue
            folds = [Counter(), Counter()]
            for file in files:
                folds[fold(file)].update(per_dataset[(field, file)])
            comp = [Compressor(provider_dictionary(folds[1])), Compressor(provider_dictionary(folds[0]))]
            weighted = []
            for file in files:
                c = comp[fold(file)]
                for value, count in per_dataset[(field, file)].items():
                    a = c.added("", value)
                    weighted.append((a, count))
                    if (field, file) in labelled:
                        per_value[(field, file, value)] = {
                            "novel_bytes": a,
                            "novel_bytes_provider_only": a,
                            "novel_ratio": a / max(1, PLAIN.size(value)),
                            "provider_frequency": counts[value] / sum(counts.values()),
                        }
            w = sum(c for _, c in weighted)
            provider_means[p] = sum(a * c for a, c in weighted) / w
            novel.extend(weighted)
        w = sum(c for _, c in novel)
        fields[field] = {
            "used": n,
            "share_used": n / total,
            "median_length": median(len(v) for v, c in values.items() for _ in range(min(c, 1000))),
            "providers": len(providers),
            "entropy_bits": h,
            "entropy_given_provider_bits": h_given_p,
            "provider_explained_share": (1 - h_given_p / h) if h > 0 else float("nan"),
            "effective_values_per_provider_median": median(2 ** entropy(c.values()) for c in providers.values()),
            "share_exact_repeat5": exact5,
            "share_near_duplicate5": near5,
            "compression_providers": len(provider_means),
            "novel_bytes_mean": sum(a * c for a, c in novel) / w if w else float("nan"),
            "novel_bytes_provider_median": median(provider_means.values()) if provider_means else float("nan"),
            **{f"has_{k}": sum(c for v, c in values.items() if rx.search(v)) / n for k, rx in DETECTORS.items()},
        }
    return fields, per_value


# ---------------------------------------------------------------- tiers


PROSE_TYPES = {"Multilingual string", "String", "Not in schema"}
PROSE_MIN_LENGTH = 30  # median characters
CONSTANT_G3 = 0.1
SPECIFIC_TOKENS = 0.25
TEMPLATED_TOKENS = 0.05


def is_prose(field: str, m: dict, survey: dict) -> bool:
    """
    Text fields whose values (without placeholders) are mostly longer than a
    label. Classifications are categorical even when the joined path is long,
    and so are fields whose values are mostly UUIDs.
    """
    return (
        survey.get("type") in PROSE_TYPES
        and m.get("median_length", 0) >= PROSE_MIN_LENGTH
        and "classificationInformation" not in field
        and m.get("has_uuid", 0) < 0.5
    )


def tier(kind: str, field: str, m: dict, survey: dict) -> str:
    """
    Information tier of a field. The metrics and thresholds were chosen because
    they agree with the survey's classified values at field level (see
    calibration_fields.csv and results/ilcd_usage/README.md). The compression
    metrics agree less well and are not used here.
    """
    g3p = m.get("g3_provider", float("nan"))
    if kind == "exchanges":
        if m["effective_values_per_provider_median"] <= 1.1:
            return "constant per provider"
        return "not assessed" if is_prose(field, m, survey) else "varies within provider"
    if math.isnan(g3p):
        return "too few uses"
    if g3p < CONSTANT_G3:
        return "constant per provider"
    if not is_prose(field, m, survey):
        return "varies within provider"
    tokens = m.get("novel_token_share_mean", float("nan"))
    if math.isnan(tokens):
        return "not assessed"
    if tokens >= SPECIFIC_TOKENS:
        return "specific text"
    if tokens >= TEMPLATED_TOKENS:
        return "mixed text"
    return "templated text"


# ---------------------------------------------------------------- calibration


def auc(positive: list[float], negative: list[float]) -> float:
    """Probability that a random positive scores higher than a random negative"""
    if not positive or not negative:
        return float("nan")
    ranked = sorted([(x, 1) for x in positive] + [(x, 0) for x in negative])
    rank_sum, i = 0.0, 0
    while i < len(ranked):
        j = i
        while j < len(ranked) and ranked[j][0] == ranked[i][0]:
            j += 1
        r = (i + j + 1) / 2
        rank_sum += r * sum(1 for k in range(i, j) if ranked[k][1])
        i = j
    n1, n0 = len(positive), len(negative)
    return (rank_sum - n1 * (n1 + 1) / 2) / (n1 * n0)


COMPARISONS = {
    "specific (A) vs. boilerplate, generic, placeholder (D, E, F)": ("A", "DEF"),
    "specific (A) vs. all other classes": ("A", "BCDEF"),
    "specific or misplaced (A, B) vs. redundant (C)": ("AB", "C"),
    "redundant (C) vs. specific or misplaced (A, B)": ("C", "AB"),
}
VALUE_METRICS = [
    "novel_bytes",
    "novel_bytes_provider_only",
    "novel_ratio",
    "novel_token_share",
    "other_field_token_share",
    "provider_frequency",
]


def calibrate(labels: list[dict], per_value: dict) -> tuple[list[dict], int]:
    rows = []
    for label in labels:
        key = (label["kind"], label["field"], label["file"])
        if label["kind"] == "exchanges":
            # match the value within the example data set, the page may abbreviate it
            candidates = [k for k in per_value if k[:3] == key]
            prefix = label["value"].rstrip(".").removesuffix("..")[:60]
            match = [k for k in candidates if k[3].startswith(prefix)]
            metrics = per_value.get(match[0]) if match else None
        else:
            metrics = per_value.get(key)
        if metrics:
            rows.append({"class": label["class"], "stratum": key[:2], **metrics})
    result = []
    for name, (pos, neg) in COMPARISONS.items():
        for metric in VALUE_METRICS:
            p = [r[metric] for r in rows if r["class"] in pos and metric in r]
            n = [r[metric] for r in rows if r["class"] in neg and metric in r]
            # Within-field AUC: only compare values of the same field, so that the
            # mix of fields (short numbers vs. long prose) doesn't decide the result
            weighted, pairs = 0.0, 0
            for stratum in {r["stratum"] for r in rows}:
                sp = [r[metric] for r in rows if r["stratum"] == stratum and r["class"] in pos and metric in r]
                sn = [r[metric] for r in rows if r["stratum"] == stratum and r["class"] in neg and metric in r]
                if sp and sn:
                    weighted += auc(sp, sn) * len(sp) * len(sn)
                    pairs += len(sp) * len(sn)
            result.append(
                {
                    "comparison": name,
                    "metric": metric,
                    "n_positive": len(p),
                    "n_negative": len(n),
                    "auc_pooled": auc(p, n),
                    "auc_within_field": weighted / pairs if pairs else float("nan"),
                    "within_field_pairs": pairs,
                }
            )
    return result, len(rows)


FIELD_METRICS = [
    "novel_bytes_provider_median",
    "novel_ratio_mean",
    "novel_token_share_mean",
    "provider_explained_share",
    "template_explained_share",
    "share_exact_repeat5",
    "share_near_duplicate5",
    "g3_provider",
    "effective_values_per_provider_median",
]
# Shares are renormalized to the values which are not placeholders (class F),
# because placeholders are removed before the metrics are calculated
FIELD_TARGETS = {
    "specific (A)": ["class_specific"],
    "specific or misplaced (A, B)": ["class_specific", "class_misplaced"],
    "boilerplate or generic (D, E)": ["class_provider_boilerplate", "class_generic"],
}


def target_share(survey: dict, columns: list[str]) -> float | None:
    """Share of the classes in `columns` among values which are not placeholders"""
    rest = 1 - float(survey.get("class_placeholder") or 0)
    if rest < 0.01:
        return None
    return sum(float(survey[c] or 0) for c in columns) / rest


def ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    result = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        for k in range(i, j):
            result[order[k]] = (i + j - 1) / 2
        i = j
    return result


def spearman(x: list[float], y: list[float]) -> float:
    rx, ry = ranks(x), ranks(y)
    mx, my = mean(rx), mean(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    return sxy / math.sqrt(sxx * syy) if sxx and syy else float("nan")


def field_calibration(out_rows: list[dict], types: dict) -> list[dict]:
    """Rank correlation of field-level metrics with the survey's class shares"""
    result = []
    for target, columns in FIELD_TARGETS.items():
        for metric in FIELD_METRICS:
            pairs = []
            for row in out_rows:
                survey = types.get((row["kind"], row["field"]), {})
                if not survey.get("classified_values") or row.get(metric) is None:
                    continue
                x, y = row[metric], target_share(survey, columns)
                if (isinstance(x, float) and math.isnan(x)) or y is None:
                    continue
                pairs.append((x, y))
            result.append(
                {
                    "target": target,
                    "metric": metric,
                    "fields": len(pairs),
                    "spearman": spearman(*map(list, zip(*pairs))) if len(pairs) > 2 else float("nan"),
                }
            )
    return result


# ---------------------------------------------------------------- main


def fmt(x):
    if isinstance(x, float):
        return "" if math.isnan(x) else f"{x:.4g}"
    return x


def main():
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--extracted", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()

    types = survey_types()
    # Placeholders are only removed from text fields; "0" is a valid number
    TEXT_FIELDS.update(field for (_, field), row in types.items() if row["type"] in PROSE_TYPES)
    labels = load_labels(args.evidence)
    print(f"{len(labels)} labelled values")
    data = load(args.extracted)
    for kind in KINDS:
        print(kind, len(data[kind]), "data sets")

    out_rows, per_value_all = [], {}
    for kind in KINDS:
        labelled = {(l["field"], l["file"]) for l in labels if l["kind"] == kind}
        if kind == "exchanges":
            fields, per_value = exchange_metrics(data[kind], labelled)
        else:
            fields, per_value = dataset_metrics(kind, data[kind], labelled)
        for key, metrics in per_value.items():
            per_value_all[(kind, *key)] = metrics
        for field, metrics in sorted(fields.items()):
            survey = types.get((kind, field), {})
            out_rows.append(
                {
                    "kind": kind,
                    "field": field,
                    "type": survey.get("type", ""),
                    "bw_ilcd_decision": survey.get("decision", ""),
                    **metrics,
                    "rare": metrics["share_used"] < 0.05 or metrics["providers"] <= 2,
                    "tier": tier(kind, field, metrics, survey),
                }
            )
        print(kind, "done")

    columns = []
    for row in out_rows:
        columns += [c for c in row if c not in columns]
    for name in ["rare", "tier"]:
        columns.remove(name)
        columns.insert(4, name)
    with open(OUT / "information_content.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for row in out_rows:
            writer.writerow({k: fmt(row.get(k, "")) for k in columns})

    result, matched = calibrate(labels, per_value_all)
    print(f"calibration: {matched} of {len(labels)} labelled values matched")
    with open(OUT / "calibration.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(result[0]), lineterminator="\n")
        writer.writeheader()
        for row in result:
            writer.writerow({k: fmt(v) for k, v in row.items()})

    result = field_calibration(out_rows, types)
    # How the tiers line up with the classified values of the survey
    by_tier = defaultdict(list)
    for row in out_rows:
        survey = types.get((row["kind"], row["field"]), {})
        if survey.get("classified_values"):
            by_tier[row["tier"]].append(survey)
    for name, surveys in sorted(by_tier.items()):
        for target, columns_ in FIELD_TARGETS.items():
            result.append(
                {
                    "target": target,
                    "metric": f"mean share in tier '{name}'",
                    "fields": len(surveys),
                    "spearman": mean(y for y in (target_share(s, columns_) for s in surveys) if y is not None) if any(target_share(s, columns_) is not None for s in surveys) else float("nan"),
                }
            )
    with open(OUT / "calibration_fields.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["target", "metric", "fields", "value"], lineterminator="\n")
        writer.writeheader()
        for row in result:
            row["value"] = row.pop("spearman")
            writer.writerow({k: fmt(v) for k, v in row.items()})


if __name__ == "__main__":
    main()
