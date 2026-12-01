"""Map every schema field of every format to the common schema, and check the result.

The common schema is the Python code inside ontology/common_schema.md; it is
extracted and executed so that mapping targets can be validated against it.

Inputs
    ontology/common_schema.md          the schema (```python blocks)
    mappings/rules/<format>.csv        ordered mapping rules, one file per format
    inventories/*.csv                  ecoSpold 1, ecoSpold 2, olca-schema, BONSAI fields
    results/tidas_vs_eilcd/fields_*.csv  eILCD and TIDAS fields

Rule files have the columns

    dataset   regex matched against the inventory's dataset name ("" = any)
    pattern   regex that must match the *whole* field path
    target    "Class.field", "Class", or several separated by ";" ("" for structural)
    relation  exact | close | narrower | broader | related | label | structural | unmapped | dropped
              (tidas.csv only: alias — target is a re.sub replacement giving the eILCD path)
    reason    why a field is dropped (required for dropped, empty otherwise); one of REASONS
    note      transformation or explanation (required for close, related, unmapped, dropped
              and alias; an unmapped note starts with "GAP:")

The first matching rule wins. Two formats are mapped by derivation instead of
their own complete rule set:

    tidas              rules/tidas.csv aliases renamed paths to their eILCD path; every
                       path then takes the eILCD mapping of that path
    ecospold2 child    the activityDataset mapping of the same path

Outputs
    mappings/<format>_to_common.csv    one row per inventory field
    results/mapping_coverage.csv       per format/dataset counts by relation
    results/schema_usage.csv           per schema class and declared field: which formats map to it

BONSAI (bonsai) is a reference ontology, not an exchange format: it is mapped
like a format and has its own column in schema_usage.csv, but n_formats
counts only the five exchange formats.

Usage: python scripts/apply_mappings.py [format ...]   (exit 1 on any problem)
"""

import csv
import dataclasses
import re
import sys
import types
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_MD = ROOT / "ontology" / "common_schema.md"
RULES = ROOT / "mappings" / "rules"
OUT = ROOT / "mappings"
RESULTS = ROOT / "results"
INV = ROOT / "inventories"
EILCD = ROOT / "results" / "tidas_vs_eilcd"

RELATIONS = {"exact", "close", "narrower", "broader", "related", "label", "structural", "unmapped", "dropped"}
NEEDS_NOTE = {"close", "related", "unmapped", "dropped", "alias"}
NO_TARGET = {"structural", "unmapped", "dropped"}  # relations that carry no content into the schema
# Why a field with content is deliberately left out of the schema (relation "dropped").
REASONS = {
    "authoring": "a mechanism of the source format's editing tools, not content (e.g. ecoSpold 2 text variable names)",
    "undocumented": "the format does not define what the field means",
    "declared-unused": "the format's own documentation says the field is not used",
    "observed-unused": "published data never fills the field with content (usage-derived; the note cites the survey)",
    "out-of-scope": "content the common schema deliberately does not cover",
}
FORMATS = ["eilcd", "tidas", "ecospold1", "ecospold2", "olca"]
REFERENCE = ["bonsai"]


# ------------------------------------------------------------------ schema


def load_schema():
    """Execute the schema's python blocks; return {class name: set(field names)}."""
    text = SCHEMA_MD.read_text()
    code = "\n\n".join(re.findall(r"```python\n(.*?)```", text, flags=re.S))
    module = types.ModuleType("common_schema")
    sys.modules["common_schema"] = module  # dataclasses resolve annotations through it
    ns = module.__dict__
    exec(compile(code, str(SCHEMA_MD), "exec"), ns)
    classes = {}
    for name, obj in ns.items():
        if isinstance(obj, type) and dataclasses.is_dataclass(obj):
            classes[name] = {f.name for f in dataclasses.fields(obj)}
    classes["Direction"] = set()
    return classes, ns


def declaring_class(target, ns):
    """'Activity.id' -> 'Resource.id': the class that declares the field."""
    cls, _, fld = target.partition(".")
    if not fld or cls not in ns:
        return target
    for base in ns[cls].__mro__:
        if fld in base.__dict__.get("__annotations__", {}):
            return f"{base.__name__}.{fld}"
    return target


def valid_target(target, classes):
    cls, _, fld = target.partition(".")
    if cls not in classes:
        return False
    return not fld or fld in classes[cls]


# ------------------------------------------------------------- inventories


def read_csv(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def inventory(fmt):
    """Yield (dataset, path, doc) for one format."""
    if fmt in ("eilcd", "tidas"):
        col = "in_eilcd" if fmt == "eilcd" else "in_tidas"
        for f in sorted(EILCD.glob("fields_*.csv")):
            ds = f.stem.removeprefix("fields_")
            for r in read_csv(f):
                if r[col] == "True":
                    yield ds, r["path"], r.get("eilcd_note", "")
        return
    prefix = {"ecospold1": "ecospold1_", "ecospold2": "ecospold2_", "olca": "olca_schema", "bonsai": "bonsai_"}[fmt]
    for f in sorted(INV.glob(f"{prefix}*.csv")):
        ds = f.stem.removeprefix(prefix) or "all"
        for r in read_csv(f):
            yield ds, r["path"], r.get("doc", "")


# ------------------------------------------------------------------- rules


class RuleSet:
    def __init__(self, fmt):
        self.fmt = fmt
        self.rules = []
        self.problems = []
        path = RULES / f"{fmt}.csv"
        if not path.exists():
            return
        for i, r in enumerate(read_csv(path), start=2):
            try:
                rule = {
                    "line": i,
                    "dataset": re.compile(r["dataset"] or ".*"),
                    "pattern": re.compile(r["pattern"]),
                    "target": (r["target"] or "").strip(),
                    "relation": (r["relation"] or "").strip(),
                    "reason": (r.get("reason") or "").strip(),
                    "note": (r["note"] or "").strip(),
                    "hits": 0,
                }
            except re.error as e:
                self.problems.append(f"{fmt}.csv:{i}: bad regex: {e}")
                continue
            self.rules.append(rule)

    def match(self, dataset, path):
        for rule in self.rules:
            if rule["dataset"].fullmatch(dataset) and rule["pattern"].fullmatch(path):
                rule["hits"] += 1
                return rule
        return None


def check_rule(rule, fmt, classes):
    where = f"{fmt}.csv:{rule['line']}"
    out = []
    if rule["relation"] == "alias":
        if fmt != "tidas" or not rule["note"]:
            out.append(f"{where}: alias is only allowed in tidas.csv and needs a note")
        return out
    if rule["relation"] not in RELATIONS:
        out.append(f"{where}: unknown relation '{rule['relation']}'")
    if rule["relation"] in NEEDS_NOTE and not rule["note"]:
        out.append(f"{where}: relation '{rule['relation']}' needs a note")
    if rule["relation"] not in NO_TARGET and not rule["target"]:
        out.append(f"{where}: relation '{rule['relation']}' needs a target")
    if rule["relation"] in NO_TARGET and rule["target"]:
        out.append(f"{where}: relation '{rule['relation']}' takes no target")
    if rule["relation"] == "dropped" and rule["reason"] not in REASONS:
        out.append(f"{where}: dropped needs a reason, one of {', '.join(sorted(REASONS))}")
    if rule["relation"] != "dropped" and rule["reason"]:
        out.append(f"{where}: reason is only for dropped fields")
    if rule["relation"] == "unmapped" and not rule["note"].startswith("GAP:"):
        out.append(f"{where}: an unmapped note starts with 'GAP:' (use dropped for deliberate omissions)")
    for t in filter(None, (x.strip() for x in rule["target"].split(";"))):
        if not valid_target(t, classes):  # noqa: SIM102
            out.append(f"{where}: target '{t}' is not in the schema")
    return out


# ----------------------------------------------------------------- mapping


def map_format(fmt, classes, derived):
    rules = RuleSet(fmt)
    problems = list(rules.problems)
    for rule in rules.rules:
        problems += check_rule(rule, fmt, classes)
    rows = []
    for ds, path, _ in inventory(fmt):
        rule = rules.match(ds, path)
        via = ""
        if fmt == "tidas":
            eilcd_path = path
            if rule is not None and rule["relation"] == "alias":
                eilcd_path = rule["pattern"].sub(rule["target"], path)
                via = f"eilcd {eilcd_path} (tidas.csv:{rule['line']}: {rule['note']})"
            elif rule is None:
                via = "eilcd"
            if via:
                rule = derived.get(("eilcd", ds, eilcd_path))
        if rule is None and fmt == "ecospold2" and ds == "childactivity":
            parent_path = path.replace("ecoSpold/childActivityDataset", "ecoSpold/activityDataset", 1)
            rule = derived.get(("ecospold2", "activity", parent_path))
            via = "activityDataset"
        if rule is None:
            rows.append({"dataset": ds, "path": path, "target": "", "relation": "", "reason": "", "note": "NO RULE", "rule": ""})
            problems.append(f"{fmt}/{ds}: no rule for {path}")
            continue
        derived[(fmt, ds, path)] = rule
        rows.append(
            {
                "dataset": ds,
                "path": path,
                "target": rule["target"],
                "relation": rule["relation"],
                "reason": rule.get("reason", ""),
                "note": rule["note"],
                "rule": f"via {via}" if via else f"{fmt}.csv:{rule['line']}",
            }
        )
    for rule in rules.rules:
        if rule["hits"] == 0:
            problems.append(f"{fmt}.csv:{rule['line']}: rule never matches ({rule['pattern'].pattern})")
    return rows, problems


def main(selected):
    classes, ns = load_schema()
    derived = {}
    all_rows = {}
    problems = []
    for fmt in FORMATS + REFERENCE:
        # tidas and ecospold2 children derive from rows mapped earlier, so always
        # map the formats they depend on even when not selected
        if selected and fmt not in selected and not (fmt == "eilcd" and "tidas" in selected):
            continue
        if not (RULES / f"{fmt}.csv").exists() and fmt != "tidas":
            print(f"{fmt}: no rule file yet, skipped")
            continue
        rows, probs = map_format(fmt, classes, derived)
        all_rows[fmt] = rows
        problems += probs
        with open(OUT / f"{fmt}_to_common.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, ["dataset", "path", "target", "relation", "reason", "note", "rule"])
            w.writeheader()
            w.writerows(rows)

    # coverage summary
    RESULTS.mkdir(exist_ok=True)
    cov = Counter()
    for fmt, rows in all_rows.items():
        for r in rows:
            cov[(fmt, r["dataset"], r["relation"] or "NO RULE")] += 1
    with open(RESULTS / "mapping_coverage.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["format", "dataset", "relation", "fields"])
        for (fmt, ds, rel), n in sorted(cov.items()):
            w.writerow([fmt, ds, rel, n])

    # which formats use each schema field (content-bearing relations only)
    usage = defaultdict(set)
    for fmt, rows in all_rows.items():
        for r in rows:
            if r["relation"] in NO_TARGET or not r["relation"]:
                continue
            for t in filter(None, (x.strip() for x in r["target"].split(";"))):
                usage[declaring_class(t, ns)].add(fmt)
    with open(RESULTS / "schema_usage.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["target", *FORMATS, *REFERENCE, "n_formats"])
        declared = {declaring_class(f"{c}.{f}", ns) for c, fs in classes.items() for f in fs}
        targets = sorted(declared | set(classes) | set(usage))
        for t in targets:
            fmts = usage.get(t, set())
            marks = ["x" if f in fmts else "" for f in FORMATS + REFERENCE]
            w.writerow([t, *marks, len(fmts - set(REFERENCE))])

    for fmt, rows in all_rows.items():
        c = Counter(r["relation"] or "NO RULE" for r in rows)
        print(f"{fmt}: {len(rows)} fields  " + "  ".join(f"{k}={v}" for k, v in sorted(c.items())))
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems[:200]:
            print("  " + p)
        if len(problems) > 200:
            print(f"  ... and {len(problems) - 200} more")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
