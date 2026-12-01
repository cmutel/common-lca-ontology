"""Attach ILCD usage evidence to the eILCD -> common schema mapping.

Usage-derived evidence joined to schema-derived mappings. Only process and flow
data sets were surveyed (bw_ilcd field survey, IZA-ILCD corpus, May 2025); the
other eILCD data set types get "not surveyed".

Inputs
    mappings/eilcd_to_common.csv               schema-derived mapping, one row per eILCD path
    results/ilcd_usage/survey/fields-*.csv     bw_ilcd survey statistics and decisions
    results/ilcd_usage/information_content.csv scripts/ilcd_information_content.py

Outputs (results/ilcd_usage/)
    eilcd_fields.csv     one row per surveyed eILCD path and survey kind (flows are
                         split into product and elementary flows)
    common_targets.csv   one row per common schema target that an eILCD process or
                         flow path maps to, with the strongest usage evidence

Usage: python scripts/ilcd_usage_join.py
"""

import csv
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "ilcd_usage"

KINDS = {
    "processes": ["processes", "exchanges"],
    "flows": ["flows-product", "flows-elementary"],
}
REFERENCE_PART = re.compile(r"(/@(refObjectId|uri|version|type)|/common:shortDescription(/#text|/@xml:lang)?)$")
# Ordered from most to least information, see results/ilcd_usage/README.md
VERDICTS = {
    "specific text": "used, specific content",
    "varies within provider": "used, varies by data set",
    "mixed text": "used, partly specific",
    "not assessed": "used, not assessed",
    "templated text": "used, templated or boilerplate",
    "constant per provider": "used, constant per provider",
    "too few uses": "used, too few uses to assess",
    "placeholders only": "used, placeholders only",
}
TIERS = list(VERDICTS)


def number(text: str, cast=float):
    try:
        return cast(text)
    except (TypeError, ValueError):
        return None


def read(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def survey_path(path: str) -> str:
    """eILCD mapping path -> dotted path of the bw_ilcd survey"""
    path = re.sub(r"^(processDataSet|flowDataSet)/?", "", path)
    path = re.sub(r"/#text$", "", path)
    path = re.sub(r"\b\w+:(?=\w)", "", path)  # namespace prefixes
    path = path.replace("/@", "@").replace("/", ".")
    return path


def kind_of(dataset: str, path: str) -> list[str]:
    if dataset == "processes":
        return ["exchanges"] if "/exchanges/" in path else ["processes"]
    return KINDS.get(dataset, [])


def main():
    mapping = [r for r in read(ROOT / "mappings" / "eilcd_to_common.csv")]
    survey = {}
    for kind in ["processes", "exchanges", "flows-product", "flows-elementary"]:
        for row in read(OUT / "survey" / f"fields-{kind}.csv"):
            survey[(kind, row["field"])] = row
    info = {(r["kind"], r["field"]): r for r in read(OUT / "information_content.csv")}

    all_paths = defaultdict(set)
    for r in mapping:
        all_paths[r["dataset"]].add(r["path"])

    rows = []
    for r in mapping:
        path = r["path"]
        if r["dataset"] not in KINDS:
            continue
        for kind in kind_of(r["dataset"], path):
            status, field = None, survey_path(path)
            if "LCIAResults" in path:
                status = "not surveyed (LCIA results)"
            elif path.endswith("/@xml:lang"):
                status = "structural (language tag)"
            elif (kind, field) not in survey:
                reference = REFERENCE_PART.search(path)
                parent = survey_path(path[: reference.start()]) if reference else None
                if parent and (kind, parent) in survey:
                    field = parent
                elif any(p.startswith(path + "/") for p in all_paths[r["dataset"]]):
                    status = "container"
                else:
                    status = "never used"
            s = survey.get((kind, field), {}) if status is None else {}
            m = info.get((kind, field), {}) if status is None else {}
            if status is None and not m and kind != "exchanges":
                # every value is a placeholder such as "None" or "-"
                m = {"tier": "placeholders only", "share_used": "0", "rare": "True"}
            rows.append(
                {
                    "kind": kind,
                    "path": path,
                    "survey_field": field if status is None else "",
                    "target": r["target"],
                    "relation": r["relation"],
                    "status": status or "used",
                    "share_used": s.get("share_used", ""),
                    "share_informative": m.get("share_used", ""),
                    "providers": s.get("providers", ""),
                    "bw_ilcd_decision": s.get("decision", ""),
                    "class_specific": s.get("class_specific", ""),
                    "tier": m.get("tier", ""),
                    "rare": m.get("rare", ""),
                    "novel_token_share_mean": m.get("novel_token_share_mean", ""),
                    "g3_provider": m.get("g3_provider", ""),
                }
            )

    with open(OUT / "eilcd_fields.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    # Per common schema target: the best evidence over all eILCD paths mapped to it
    targets = defaultdict(list)
    for row in rows:
        if row["relation"] in ("structural", "unmapped") or not row["target"]:
            continue
        for target in row["target"].split(";"):
            targets[target.strip()].append(row)

    def rank(row):
        """Widely used before rare, then by tier"""
        if row["status"] != "used":
            return (2, len(TIERS) + 1)
        tier = TIERS.index(row["tier"]) if row["tier"] in TIERS else len(TIERS)
        return (1 if row["rare"] == "True" else 0, tier)

    out = []
    for target, trows in sorted(targets.items()):
        used = [r for r in trows if r["status"] == "used"]
        best = min(trows, key=rank)
        shares = [x for x in (number(r["share_used"]) for r in used) if x is not None]
        providers = [x for x in (number(r["providers"], int) for r in used) if x is not None]
        if used and best["tier"]:
            verdict = VERDICTS[best["tier"]]
            if best["rare"] == "True" and best["tier"] != "placeholders only":
                verdict += " (rare)"
        elif used and best["bw_ilcd_decision"] == "data":
            verdict = "used, quantitative data (not assessed)"
        elif used:
            verdict = "used, not assessed"
        elif any(r["status"] == "never used" for r in trows):
            verdict = "never used"
        elif all(r["status"] in ("container", "structural (language tag)") for r in trows):
            verdict = "structure only (see its fields)"
        else:
            verdict = "not surveyed"
        by_kind = sorted({f"{r['kind']}: {r['tier'] or r['bw_ilcd_decision']}" for r in used})
        out.append(
            {
                "target": target,
                "verdict": verdict,
                "eilcd_paths": len({r["path"] for r in trows}),
                "eilcd_paths_used": len({r["path"] for r in used}),
                "max_share_used": max(shares, default=""),
                "best_share_informative": best["share_informative"] if used else "",
                "max_providers": max(providers, default=""),
                "best_tier": best["tier"] if used else "",
                "best_path": best["path"] if used else "",
                "best_kind": best["kind"] if used else "",
                "best_relation": best["relation"] if used else "",
                "best_bw_ilcd_decision": best["bw_ilcd_decision"] if used else "",
                "best_rare": best["rare"] if used else "",
                "tiers_by_kind": "; ".join(by_kind),
            }
        )
    with open(OUT / "common_targets.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(out)

    unmatched = sorted({k for k in survey} - {(r["kind"], r["survey_field"]) for r in rows if r["survey_field"]})
    print(f"{len(rows)} path rows, {len(out)} targets")
    print(f"{len(unmatched)} surveyed fields with no mapping path:")
    for kind, field in unmatched:
        print(f"  {kind}: {field} ({survey[(kind, field)]['decision']})")


if __name__ == "__main__":
    main()
