# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Convert one ecoSpold 1 process dataset to the common schema, for the docs example.

    uv run scripts/build_example.py <ecoSpold 1 XML file>

Writes examples/bafu_2026_v1/cogen_heat_jakobsberg.yaml. The source file is
not in this repository: it is BAFU 2026 v1 (ecoSpold 1 export), dataset
a1d97f81-0932-3069-84cc-8ce236ae83f3; see examples/bafu_2026_v1/README.md
for provenance, terms of use and the list of changes.

The conversion follows mappings/rules/ecospold1.csv, but fills only a small
set of fields on purpose: the example shows the core, not every field. What
it leaves out is listed in docs_src/example.md. scripts/build_docs.py
validates the output against the LinkML schema.
"""

import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "examples" / "bafu_2026_v1" / "cogen_heat_jakobsberg.yaml"
EX = "ex:"  # example namespace for minted identifiers (ecoSpold 1 has no UUIDs for flows, agents, sources)

# Concept schemes: the first five are named in common_schema.md section 16; the
# ecoSpold 1 category list is a format-defined scheme (EcoInventCategories.xsd).
SCHEMES = {
    "flow-types": "flow types",
    "flow-roles": "flow roles",
    "activity-kinds": "activity kinds",
    "attribution-roles": "attribution roles",
    "infrastructure": "infrastructure",
    "ecospold1-categories": "ecoSpold 1 categories",
}
# ecoSpold 1 codes -> concepts (mappings/rules/ecospold1.csv)
INPUT_ROLES = {"5": ("flow-roles", "from technosphere"), "4": ("flow-roles", "from environment")}
OUTPUT_ROLES = {"0": ("flow-roles", "reference product"), "2": ("flow-roles", "by-product"), "4": ("flow-roles", "to environment")}
ACTIVITY_KINDS = {"1": ("activity-kinds", "unit process")}
UNIT_NAMES = {"MJ": "megajoule", "kg": "kilogram", "p": "piece (item)", "m3": "cubic metre"}
LOCATION_NAMES = {"CH": "Switzerland", "RER": "Europe"}
# The ecoSpold files have no German name (localName repeats the English one). This one is
# from the table of English and German dataset names in the LCI report that ships with the
# release: Heck T. (2007) Waerme-Kraft-Kopplung, ecoinvent report No. 6, part XIV, p. 20.
GERMAN_NAME = "Nutzwärme, ab BHKW 160kWel Jakobsberg, Allokation Exergie"


def slug(*parts):
    clean_parts = [re.sub(r"[^a-z0-9/]+", "-", p.lower().replace("\\", "/")).strip("-") for p in parts if p]
    return "--".join(clean_parts)


class Concepts:
    """Concepts the dataset uses, collected while converting."""

    def __init__(self):
        self.items = {}

    def ref(self, scheme, label, broader=None):
        cid = f"{EX}{scheme}/{slug(label)}" if not broader else f"{broader}/{slug(label)}"
        if cid not in self.items:
            c = {"id": cid, "label": text(label), "scheme": f"{EX}scheme/{scheme}"}
            if broader:
                c["broader"] = broader
            self.items[cid] = c
        return cid

    def category(self, category, sub):
        top = self.ref("ecospold1-categories", category)
        return [top, self.ref("ecospold1-categories", sub, broader=top)]

    def infrastructure(self, flag):
        """ecoSpold 1 infrastructureProcess as a classification (scheme 'infrastructure', section 16)."""
        label = "infrastructure" if flag == "true" else "not infrastructure"
        return {"scheme": f"{EX}scheme/infrastructure", "path": [self.ref("infrastructure", label)]}


def text(value):
    """A single-language text; the language is the record's default_language."""
    value = (value or "").strip()
    return [{"text": value}] if value else None


def clean(obj):
    """Drop empty values, so the YAML shows only what the dataset fills."""
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items() if v not in (None, "", [], {})}
    if isinstance(obj, list):
        return [clean(v) for v in obj]
    return obj


def month_start(ym):
    return f"{ym}-01"


def month_end(ym):
    y, m = map(int, ym.split("-"))
    last = [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
    return f"{ym}-{last:02d}"


def convert(path):
    ds = ET.parse(path).getroot().find("dataset")
    pi = ds.find("metaInformation/processInformation")
    mv = ds.find("metaInformation/modellingAndValidation")
    ai = ds.find("metaInformation/administrativeInformation")
    concepts = Concepts()
    ref = pi.find("referenceFunction")
    info = pi.find("dataSetInformation")

    comment = ref.get("generalComment", "")
    m = re.search(r"UUID:\s*([0-9a-f-]{36})", comment)
    uuid = m.group(1)  # openLCA appends the dataset UUID to the general comment
    comment = re.sub(r";?\s*UUID:\s*[0-9a-f-]{36}\s*$", "", comment)

    persons = {p.get("number"): p.get("name") for p in ai.findall("person")}
    agents = {n: {"id": f"{EX}agent/{slug(name)}", "name": text(name)} for n, name in persons.items()}

    src = mv.find("source")
    source = {
        "id": f"{EX}source/{src.get('number')}",
        "other_ids": [{"value": src.get("number"), "scheme": "ecoSpold 1 source number"}],
        "title": text(src.get("title")),
        "first_author": src.get("firstAuthor"),
        "additional_authors": src.get("additionalAuthors"),
        "editors": src.get("nameOfEditors"),
        "year": int(src.get("year")),
        "container_title": src.get("titleOfAnthology"),
        "volume": src.get("volumeNo"),
        "publisher": src.get("publisher"),
        "place_of_publication": src.get("placeOfPublications"),
    }

    flow_objects, units, locations, flows = {}, set(), {pi.find("geography").get("location")}, []
    reference_flow = None
    for i, ex in enumerate(ds.findall("flowData/exchange"), start=1):
        unit = ex.get("unit")
        units.add(unit)
        out, inp = ex.find("outputGroup"), ex.find("inputGroup")
        is_elementary = (out is not None and out.text == "4") or (inp is not None and inp.text == "4")
        if is_elementary:  # identified by name + unit + category + subCategory (open question 1)
            fo_id = f"{EX}flow/{slug(ex.get('name'), ex.get('category'), ex.get('subCategory'), unit)}"
            fo = {
                "id": fo_id,
                "name": text(ex.get("name")),
                "flow_type": concepts.ref("flow-types", "elementary"),
                "compartment": concepts.category(ex.get("category"), ex.get("subCategory")),
                "cas_number": re.sub(r"^0+", "", ex.get("CASNumber") or "") or None,
                "reference_unit": f"{EX}unit/{unit}",
            }
        else:  # identified by name + unit + location + infrastructureProcess
            loc = ex.get("location")
            locations.add(loc)
            fo_id = f"{EX}flow/{slug(ex.get('name'), loc, unit)}"
            fo = {
                "id": fo_id,
                "name": text(ex.get("name")),
                "flow_type": concepts.ref("flow-types", "product"),
                "location": f"{EX}location/{loc}",
                "reference_unit": f"{EX}unit/{unit}",
                "classifications": [concepts.infrastructure(ex.get("infrastructureProcess"))],
            }
        flow_objects[fo_id] = fo

        mean = float(ex.get("meanValue"))
        amount = {"value": mean, "unit": f"{EX}unit/{unit}"}
        if ex.get("uncertaintyType") == "1":  # lognormal; standardDeviation95 = GSD^2
            amount["uncertainty"] = {"type": "lca:LogNormalDistribution", "geometric_mean": mean, "geometric_sd": round(math.sqrt(float(ex.get("standardDeviation95"))), 6)}
        flow = {
            "id": f"{uuid}#{i}",
            "other_ids": [{"value": ex.get("number"), "scheme": "ecoSpold 1 exchange number"}],
            "flow_object": fo_id,
            "direction": "OUTPUT" if out is not None else "INPUT",
            "role": concepts.ref(*(OUTPUT_ROLES if out is not None else INPUT_ROLES)[(out if out is not None else inp).text]),
            "amount": amount,
            "comment": text(ex.get("generalComment")),
        }
        if out is not None and out.text == "0":
            flow["is_reference"] = True
            flow["is_functional"] = True
            reference_flow = flow["id"]
        flows.append(flow)

    tp = pi.find("timePeriod")
    activity = {
        "id": uuid,
        "other_ids": [{"value": ds.get("number"), "scheme": "ecoSpold 1 dataset number"}],
        "name": text(ref.get("name")) + [{"text": GERMAN_NAME, "lang": "de"}],
        "description": text(comment),
        "classifications": [
            {"scheme": f"{EX}scheme/ecospold1-categories", "path": concepts.category(ref.get("category"), ref.get("subCategory"))},
            concepts.infrastructure(ref.get("infrastructureProcess")),
        ],
        "activity_kind": concepts.ref(*ACTIVITY_KINDS[info.get("type")]),
        "geography": {"location": f"{EX}location/{pi.find('geography').get('location')}", "description": text(pi.find("geography").get("text"))},
        "time": {
            "start": month_start(tp.findtext("startDate")),
            "end": month_end(tp.findtext("endDate")),
        },
        "technology": {"description": text(f"{pi.find('technology').get('text')} {ref.get('includedProcesses')}")},
        "representativeness": {"sampling": text(mv.find("representativeness").get("samplingProcedure"))},
        "quantitative_reference": {"flows": [reference_flow], "amount": {"value": float(ref.get("amount")), "unit": f"{EX}unit/{ref.get('unit')}"}},
        "flows": flows,
        "record": {
            "id": f"{uuid}#record",
            "version": info.get("version"),
            "modified": re.sub(r"\.\d+", "", info.get("timestamp")),  # drop milliseconds, keep the offset
            "default_language": info.get("languageCode"),
            "languages": [info.get("languageCode"), "de"],
            "catalog": f"{EX}catalog/bafu-2026-v1",
            "attributions": [
                {"agent": agents[ai.find("dataGeneratorAndPublication").get("person")]["id"], "role": concepts.ref("attribution-roles", "data generator")},
                {"agent": agents[ai.find("dataEntryBy").get("person")]["id"], "role": concepts.ref("attribution-roles", "data entry")},
            ],
            "published_in": [{"source": source["id"]}],  # dataGeneratorAndPublication/@referenceToPublishedSource
            "reviews": [{"reviewers": [agents[mv.find("validation").get("proofReadingValidator")]["id"]], "details": text(mv.find("validation").get("proofReadingDetails"))}],
        },
    }

    doc = {
        "activity": activity,
        "flow_objects": sorted(flow_objects.values(), key=lambda f: (not f["flow_type"].endswith("/product"), f["id"])),
        "units": [{"id": f"{EX}unit/{u}", "symbol": u, "name": text(UNIT_NAMES[u])} for u in sorted(units)],
        "locations": [{"id": f"{EX}location/{c}", "code": c, "name": text(LOCATION_NAMES[c])} for c in sorted(locations)],
        "agents": [{"id": f"{EX}agent/bafu", "name": text("Federal Office for the Environment (FOEN / BAFU)")}]
        + [agents[n] for n in sorted(agents)],
        "sources": [source],
        "catalogs": [{"id": f"{EX}catalog/bafu-2026-v1", "name": text("Life Cycle Inventory database of the Swiss Federal Administration, BAFU-2026 v1"), "publisher": f"{EX}agent/bafu"}],
        "concept_schemes": [{"id": f"{EX}scheme/{k}", "label": text(v)} for k, v in SCHEMES.items()],
        "concepts": list(concepts.items.values()),
    }
    return clean(doc)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    doc = convert(sys.argv[1])
    header = (
        "# Example: one BAFU 2026 v1 dataset in the common schema (generated by scripts/build_example.py).\n"
        "# Modified Data from the Life Cycle Inventory database of the Swiss Federal Administration, BAFU:2026.\n"
        "# Not endorsed by BAFU. BAFU's terms of use apply, not this repository's MIT licence;\n"
        "# the changes are listed in examples/bafu_2026_v1/README.md.\n"
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(header + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100))
    print(f"{OUT.relative_to(ROOT)}: {len(doc['activity']['flows'])} flows, {len(doc['flow_objects'])} flow objects")


if __name__ == "__main__":
    main()
