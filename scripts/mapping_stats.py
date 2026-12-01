"""Print the summary tables of ontology/common_schema.md section 17 as Markdown.

Reads the outputs of scripts/apply_mappings.py (run that first):

    mappings/<format>_to_common.csv   per-field mappings
    results/schema_usage.csv          which formats map to each schema class and field

All counts are schema-derived: they describe the formats' schemas and the
mapping rules, not how the formats are used in published data.

Definitions
    Fields          every inventory path; the ecoSpold 2 child dataset is mapped by
                    analogy to the activity dataset and not counted
    Content fields  Fields minus containers and plumbing (relation structural),
                    denormalised labels (label), extension points (target
                    Resource.extensions), language tags (target LangString.lang) and
                    reference plumbing (paths ending in @type, @uri or
                    common:subReference, and @version mapped related)
    Lineages        I = ILCD (eilcd, tidas), E = ecoSpold (ecospold1, ecospold2),
                    O = olca-schema; BONSAI is a reference ontology and not counted
    Class lineage   union of the lineages that map to the class itself or to any field
                    the class declares

Usage: python scripts/mapping_stats.py
"""

import csv
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORMATS = {
    "eilcd": "eILCD (ILCD 1.1)",
    "tidas": "TIDAS 0.2.3",
    "ecospold1": "ecoSpold 1",
    "ecospold2": "ecoSpold 2 v1.0.13 (activity + master data)",
    "olca": "olca-schema",
}
LINEAGES = {"I": ("eilcd", "tidas"), "E": ("ecospold1", "ecospold2"), "O": ("olca",)}
LINEAGE_ROWS = [
    ("IEO", "all three lineages"),
    ("IO", "ILCD + olca"),
    ("IE", "ILCD + ecoSpold"),
    ("EO", "ecoSpold + olca"),
    ("I", "ILCD only"),
    ("E", "ecoSpold only"),
    ("O", "olca only"),
    ("", "none (BONSAI concepts, helper fields, implied values)"),
]


def read(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def is_content(r):
    if r["relation"] in ("structural", "label"):
        return False
    if r["target"] in ("Resource.extensions", "LangString.lang"):
        return False
    path = r["path"]
    if path.endswith(("/@type", "/@uri")) or "common:subReference" in path:
        return False
    return not (path.endswith("/@version") and r["relation"] == "related")


def format_table():
    print("| Format | Fields | Content fields | exact | close | related / narrower / broader | unmapped | dropped | Extension points |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fmt, label in FORMATS.items():
        rows = [r for r in read(ROOT / "mappings" / f"{fmt}_to_common.csv") if r["dataset"] != "childactivity"]
        content = [r for r in rows if is_content(r)]
        c = Counter(r["relation"] for r in content)
        ext = sum(r["target"] == "Resource.extensions" for r in rows)
        loose = c["related"] + c["narrower"] + c["broader"]
        print(f"| {label} | {len(rows)} | {len(content)} | {c['exact']} | {c['close']} | {loose} | {c['unmapped']} | {c['dropped']} | {ext} |")


def lineage(row):
    return "".join(k for k, fmts in LINEAGES.items() if any(row[f] for f in fmts))


def usage_tables():
    rows = read(ROOT / "results" / "schema_usage.csv")
    fields = [r for r in rows if "." in r["target"]]
    counts = Counter(lineage(r) for r in fields)
    print(f"\nDeclared fields: {len(fields)}\n")
    print("| Used by | Fields |")
    print("|---|---:|")
    for key, label in LINEAGE_ROWS:
        print(f"| {label} | {counts[key]} |")

    by_class = defaultdict(set)
    for r in rows:
        by_class[r["target"].partition(".")[0]].update(lineage(r))
    groups = defaultdict(list)
    for cls, lin in by_class.items():
        groups["".join(k for k in "IEO" if k in lin)].append(cls)
    print("\nClasses by lineage:\n")
    for key, label in LINEAGE_ROWS:
        if groups[key]:
            print(f"- {label}: " + ", ".join(f"`{c}`" for c in sorted(groups[key])))

    print("\nFields used by all three lineages:\n")
    print(", ".join(f"`{r['target']}`" for r in fields if lineage(r) == "IEO"))


if __name__ == "__main__":
    format_table()
    usage_tables()
