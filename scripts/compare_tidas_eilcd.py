"""Compare the TIDAS JSON Schemas with the eILCD (ILCD 1.1) XSDs, field by field.

Both schema sets are taken from the tidas-toolkit bundle, which pins matching
versions of each:

    software/tidas-toolkit/assets/eilcd/schemas/*.xsd
    software/tidas-toolkit/assets/tidas/schemas/*.json

TIDAS JSON mirrors the XML element tree (``common:`` prefixes for elements in
the ILCD Common namespace, ``@name`` for attributes, ``#text`` for simple
content), so both schemas are flattened to the same path notation, e.g.
``processDataSet/processInformation/dataSetInformation/common:UUID``.

Writes to results/tidas_vs_eilcd/:
    fields_<dataset>.csv   one row per path in either schema
    summary.json           counts and difference lists per dataset

conclusions.md in the same directory is written by hand and is not regenerated.

Usage: python scripts/compare_tidas_eilcd.py
"""

import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "software" / "tidas-toolkit" / "assets"
XSD_DIR = ASSETS / "eilcd" / "schemas"
JSON_DIR = ASSETS / "tidas" / "schemas"
OUT = ROOT / "results" / "tidas_vs_eilcd"

XS = "{http://www.w3.org/2001/XMLSchema}"
COMMON_NS = "http://lca.jrc.it/ILCD/Common"
XML_NS = "http://www.w3.org/XML/1998/namespace"
ILCD_REQ = "{http://lca.jrc.it/ILCD}field-requirement"
UNBOUNDED = "n"

# TIDAS schema file -> eILCD XSD file
DATASETS = {
    "processes": "ILCD_ProcessDataSet.xsd",
    "flows": "ILCD_FlowDataSet.xsd",
    "flowproperties": "ILCD_FlowPropertyDataSet.xsd",
    "unitgroups": "ILCD_UnitGroupDataSet.xsd",
    "contacts": "ILCD_ContactDataSet.xsd",
    "sources": "ILCD_SourceDataSet.xsd",
    "lciamethods": "ILCD_LCIAMethodDataSet.xsd",
    "lifecyclemodels": "ILCD_LifeCycleModelDataSet.xsd",
}

# Serialization plumbing rather than content; excluded from the comparison.
IGNORED_KEYS = ("@xmlns", "@xsi:")


def ignored(path):
    last = path.rsplit("/", 1)[-1]
    return last.startswith(IGNORED_KEYS)


def field(**kw):
    base = {"min": 0, "max": 1, "type": "", "enum": None, "note": "", "req": ""}
    base.update(kw)
    return base


# --------------------------------------------------------------------------- XSD


class XsdFile:
    def __init__(self, path):
        self.path = path
        self.prefixes = {"xml": XML_NS}  # implicit, never declared
        for _event, (prefix, uri) in ET.iterparse(path, events=["start-ns"]):
            self.prefixes.setdefault(prefix, uri)
        self.root = ET.parse(path).getroot()
        self.tns = self.root.get("targetNamespace")
        self.qualified = self.root.get("elementFormDefault") == "qualified"

    def qname(self, value):
        prefix, _, local = value.rpartition(":")
        return self.prefixes.get(prefix), local


class XsdRegistry:
    def __init__(self, directory):
        self.defs = {}
        for path in sorted(directory.glob("*.xsd")):
            f = XsdFile(path)
            for node in f.root:
                name = node.get("name")
                if name:
                    kind = node.tag.replace(XS, "")
                    self.defs.setdefault((kind, f.tns, name), (node, f))

    def get(self, kind, f, qname):
        ns, local = f.qname(qname)
        if ns == "http://www.w3.org/2001/XMLSchema":
            return None
        found = self.defs.get((kind, ns, local))
        if found is None and kind == "attribute" and ns == XML_NS:
            return None
        return found


def prefixed(ns, local, dataset_ns):
    if ns == COMMON_NS:
        return f"common:{local}"
    if ns == XML_NS:
        return f"xml:{local}"
    return local


def field_requirement(node):
    """ILCD documentation level: m(andatory), r(ecommended), o(ptional)."""
    req = node.find(f"{XS}annotation/{XS}appinfo/{ILCD_REQ}")
    return (req.text or "").strip() if req is not None else ""


def occurs(node):
    lo = int(node.get("minOccurs", "1"))
    hi = node.get("maxOccurs", "1")
    return lo, UNBOUNDED if hi == "unbounded" else int(hi)


class XsdFlattener:
    def __init__(self, registry):
        self.reg = registry
        self.fields = {}

    def simple_facets(self, node, f, depth=0):
        """Return (enum values, base type name) for a simpleType node."""
        enums, base = None, ""
        for r in node.iter(XS + "restriction"):
            vals = [e.get("value") for e in r.findall(XS + "enumeration")]
            if vals:
                enums = vals
            b = r.get("base")
            if b and not base:
                base = b.split(":")[-1]
                found = self.reg.get("simpleType", f, b)
                if found and depth < 10:
                    sub_enums, _ = self.simple_facets(*found, depth + 1)
                    enums = enums or sub_enums
            break
        return enums, base

    def type_info(self, type_qname, f):
        """Resolve a named type: returns (kind, node, file, name)."""
        name = type_qname.split(":")[-1]
        for kind in ("complexType", "simpleType"):
            found = self.reg.get(kind, f, type_qname)
            if found:
                return kind, found[0], found[1], name
        return "builtin", None, f, name

    def element(self, node, f, parent, dataset_ns, in_choice, seen):
        lo, hi = occurs(node)
        if in_choice:
            lo = 0
        ref = node.get("ref")
        if ref:
            target = self.reg.get("element", f, ref)
            ns, local = f.qname(ref)
            if target is None:
                path = f"{parent}/{prefixed(ns, local, dataset_ns)}"
                self.fields[path] = field(min=lo, max=hi, note="unresolved ref")
                return
            node, f = target
        name = node.get("name")
        ns = f.tns if (f.qualified or node in list(f.root)) else None
        path = f"{parent}/{prefixed(ns, name, dataset_ns)}" if parent else name
        rec = field(min=lo, max=hi, req=field_requirement(node))
        self.fields[path] = rec
        self.content(node, f, path, rec, dataset_ns, seen)

    def content(self, node, f, path, rec, dataset_ns, seen):
        type_attr = node.get("type")
        if type_attr:
            kind, tnode, tf, tname = self.type_info(type_attr, f)
            rec["type"] = tname
            if kind == "complexType":
                if tname in seen:
                    rec["note"] = "recursive"
                    return
                self.complex(tnode, tf, path, rec, dataset_ns, seen | {tname})
            elif kind == "simpleType":
                rec["enum"], _ = self.simple_facets(tnode, tf)
            return
        inline = node.find(XS + "complexType")
        if inline is not None:
            self.complex(inline, f, path, rec, dataset_ns, seen)
            return
        inline = node.find(XS + "simpleType")
        if inline is not None:
            rec["enum"], rec["type"] = self.simple_facets(inline, f)

    def complex(self, ct, f, path, rec, dataset_ns, seen):
        for child in ct:
            tag = child.tag.replace(XS, "")
            if tag in ("simpleContent", "complexContent"):
                for der in child:
                    dtag = der.tag.replace(XS, "")
                    if dtag not in ("extension", "restriction"):
                        continue
                    base = der.get("base")
                    kind, bnode, bf, bname = self.type_info(base, f)
                    if tag == "simpleContent":
                        text = field(min=1, type=bname)
                        if kind == "simpleType":
                            text["enum"], _ = self.simple_facets(bnode, bf)
                        elif kind == "complexType":
                            self.complex(bnode, bf, path, rec, dataset_ns, seen)
                        self.fields.setdefault(f"{path}/#text", text)
                    elif kind == "complexType" and dtag == "extension":
                        self.complex(bnode, bf, path, rec, dataset_ns, seen)
                    self.complex(der, f, path, rec, dataset_ns, seen)
            else:
                self.particle(child, f, path, dataset_ns, False, seen)

    def particle(self, node, f, path, dataset_ns, in_choice, seen):
        tag = node.tag.replace(XS, "")
        if tag == "element":
            self.element(node, f, path, dataset_ns, in_choice, seen)
        elif tag in ("sequence", "all", "choice"):
            for child in node:
                self.particle(child, f, path, dataset_ns, in_choice or tag == "choice", seen)
        elif tag == "group":
            target = self.reg.get("group", f, node.get("ref"))
            if target:
                gnode, gf = target
                for child in gnode:
                    self.particle(child, gf, path, dataset_ns, in_choice, seen)
        elif tag == "attributeGroup":
            target = self.reg.get("attributeGroup", f, node.get("ref"))
            if target:
                gnode, gf = target
                for child in gnode:
                    self.particle(child, gf, path, dataset_ns, in_choice, seen)
        elif tag == "attribute":
            self.attribute(node, f, path)
        elif tag == "any":
            lo, hi = occurs(node)
            self.fields[f"{path}/<any>"] = field(min=lo, max=hi, type="any")

    def attribute(self, node, f, path):
        ref = node.get("ref")
        if ref:
            ns, local = f.qname(ref)
            name = prefixed(ns, local, None)
            target = self.reg.get("attribute", f, ref)
            if target:
                node, f = target
        else:
            name = node.get("name")
        rec = field(
            min=1 if node.get("use") == "required" else 0, req=field_requirement(node)
        )
        type_attr = node.get("type")
        if type_attr:
            kind, tnode, tf, tname = self.type_info(type_attr, f)
            rec["type"] = tname
            if kind == "simpleType":
                rec["enum"], _ = self.simple_facets(tnode, tf)
        else:
            inline = node.find(XS + "simpleType")
            if inline is not None:
                rec["enum"], rec["type"] = self.simple_facets(inline, f)
        self.fields[f"{path}/@{name}"] = rec


def flatten_xsd(registry, xsd_name, root_name):
    f = XsdFile(XSD_DIR / xsd_name)
    node, nf = registry.defs[("element", f.tns, root_name)]
    fl = XsdFlattener(registry)
    rec = field(min=1)
    fl.fields[root_name] = rec
    fl.content(node, nf, root_name, rec, f.tns, frozenset())
    return fl.fields


# -------------------------------------------------------------------------- JSON


class JsonFlattener:
    def __init__(self, directory):
        self.dir = directory
        self.docs = {}
        self.fields = {}

    def doc(self, name):
        if name not in self.docs:
            self.docs[name] = json.loads((self.dir / name).read_text())
        return self.docs[name]

    def resolve(self, ref, current):
        file_part, _, pointer = ref.partition("#")
        file_name = file_part.removeprefix("./") or current
        if file_name.endswith("_category.json"):
            return None, file_name, file_name.removesuffix(".json")
        node = self.doc(file_name)
        for part in pointer.strip("/").split("/"):
            if part:
                node = node[part]
        return node, file_name, pointer.rsplit("/", 1)[-1]

    def collect(self, schema, current, acc, depth=0):
        """Merge a schema and its $ref/anyOf/allOf into one shape description."""
        if not isinstance(schema, dict) or depth > 20:
            return
        if "$ref" in schema:
            target, tfile, tname = self.resolve(schema["$ref"], current)
            if not acc["type"]:
                acc["type"] = tname
            if target is None:
                acc["category"] = tname
            elif tname in ("CommonOther", "AnyXmlElement"):
                acc["wildcard"] = True
            else:
                self.collect(target, tfile, acc, depth + 1)
        if "enum" in schema:
            acc["enum"] = [str(v) for v in schema["enum"]]
        if "const" in schema and not acc.get("enum"):
            acc["const"] = str(schema["const"])
        if "dependencies" in schema:
            for dep in schema["dependencies"].values():
                if isinstance(dep, dict) and "$ref" in dep:
                    acc["category"] = self.resolve(dep["$ref"], current)[2]
        for key in ("anyOf", "oneOf", "allOf"):
            for sub in schema.get(key, []):
                self.collect(sub, current, acc, depth + 1)
        if schema.get("type") == "array" or "items" in schema:
            acc["array"] = True
            items = schema.get("items", {})
            for item in items if isinstance(items, list) else [items]:
                self.collect(item, current, acc, depth + 1)
        for name, sub in schema.get("properties", {}).items():
            acc["props"].setdefault(name, []).append((sub, current))
        for name in schema.get("required", []):
            acc["required"].add(name)

    def walk(self, schema, current, path, lo):
        acc = {"type": "", "props": {}, "required": set(), "array": False}
        self.collect(schema, current, acc)
        note = []
        if acc.get("category"):
            note.append(f"values constrained by {acc['category']}")
        if acc.get("const") is not None:
            note.append(f"const={acc['const']}")
        rec = field(
            min=lo,
            max=UNBOUNDED if acc["array"] else 1,
            type=acc["type"],
            enum=acc.get("enum"),
            note="; ".join(note),
        )
        self.fields[path] = rec
        if acc.get("wildcard"):
            self.fields[f"{path}/<any>"] = field(type="any")
        for name, subs in acc["props"].items():
            child = f"{path}/{name}"
            child_lo = 1 if name in acc["required"] else 0
            if child in self.fields:
                continue
            merged = {"anyOf": [s for s, _ in subs]} if len(subs) > 1 else subs[0][0]
            self.walk(merged, subs[0][1], child, child_lo)


def flatten_json(dataset):
    name = f"tidas_{dataset}.json"
    fl = JsonFlattener(JSON_DIR)
    schema = fl.doc(name)
    root_name = next(iter(schema["properties"]))
    fl.walk(schema["properties"][root_name], name, root_name, 1)
    return root_name, fl.fields


# ------------------------------------------------------------------- comparison


def fmt_max(v):
    return "unbounded" if v == UNBOUNDED else str(v)


REFERENCE_PARTS = ("@refObjectId", "@type", "@uri", "@version", "common:shortDescription")


def systemic_kind(path, ilcd_rec):
    """Differences that follow from one TIDAS-wide rule; counted, not listed."""
    last = path.rsplit("/", 1)[-1]
    if last == "@xml:lang":
        return "language attribute restricted to ISO 639-1 list"
    if "common:other" in path.split("/"):
        return "inside common:other extension point"
    if ilcd_rec["type"] == "GlobalReferenceType":
        return "reference element accepts single-or-array"
    parent = path.rsplit("/", 2)
    if last in REFERENCE_PARTS or (len(parent) > 2 and parent[-2] == "common:shortDescription"):
        return "reference parts required (type, id, version, uri, shortDescription)"
    return None


def compare(dataset, registry):
    root_name, tidas = flatten_json(dataset)
    ilcd = flatten_xsd(registry, DATASETS[dataset], root_name)
    tidas = {p: r for p, r in tidas.items() if not ignored(p)}
    ilcd = {p: r for p, r in ilcd.items() if not ignored(p)}

    rows, diffs = [], {
        "systemic": {},
        "tidas_only": [],
        "eilcd_only": [],
        "made_required": [],
        "made_optional": [],
        "max_changed": [],
        "type_changed": [],
        "enum_changed": [],
        "category_constrained": [],
    }
    for path in sorted(set(tidas) | set(ilcd)):
        t, i = tidas.get(path), ilcd.get(path)
        row = {"path": path, "in_eilcd": bool(i), "in_tidas": bool(t)}
        for label, rec in (("eilcd", i), ("tidas", t)):
            rec = rec or {}
            row[f"{label}_min"] = rec.get("min", "")
            row[f"{label}_max"] = fmt_max(rec["max"]) if rec else ""
            row[f"{label}_type"] = rec.get("type", "")
            row[f"{label}_enum"] = "|".join(rec["enum"]) if rec.get("enum") else ""
            row[f"{label}_note"] = rec.get("note", "")
        row["ilcd_field_requirement"] = (i or {}).get("req", "")
        rows.append(row)

        if t and not i:
            diffs["tidas_only"].append(path)
            continue
        if i and not t:
            diffs["eilcd_only"].append(path)
            continue
        kind = systemic_kind(path, i)
        if kind:
            diffs["systemic"][kind] = diffs["systemic"].get(kind, 0) + 1
            continue
        if "constrained by" in t["note"]:
            diffs["category_constrained"].append(f"{path}: {t['note']}")
        if t["min"] > i["min"]:
            diffs["made_required"].append(f"{path} [ILCD: {i['req'] or '-'}]")
        elif t["min"] < i["min"]:
            diffs["made_optional"].append(path)
        # A JSON single-or-array anyOf can't express "max 3"; compare only 1 vs many.
        if (t["max"] == 1) != (i["max"] == 1):
            diffs["max_changed"].append(
                f"{path}: eILCD {fmt_max(i['max'])} -> TIDAS {fmt_max(t['max'])}"
            )
        if t["type"] and i["type"] and t["type"] != i["type"] and not path.endswith("#text"):
            diffs["type_changed"].append(f"{path}: {i['type']} -> {t['type']}")
        te, ie = set(t["enum"] or []), set(i["enum"] or [])
        if te != ie and (te or ie):
            added, removed = sorted(te - ie), sorted(ie - te)
            diffs["enum_changed"].append(
                {"path": path, "added_in_tidas": added, "missing_in_tidas": removed}
            )

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"fields_{dataset}.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    counts = {
        "eilcd_paths": len(ilcd),
        "tidas_paths": len(tidas),
        "shared_paths": len(set(ilcd) & set(tidas)),
    } | {k: len(v) for k, v in diffs.items() if k != "systemic"}
    return {"counts": counts, **diffs}


def main():
    registry = XsdRegistry(XSD_DIR)
    summary = {ds: compare(ds, registry) for ds in DATASETS}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"{'dataset':16} {'eILCD':>6} {'TIDAS':>6} {'shared':>6} {'T-only':>6} "
          f"{'E-only':>6} {'req+':>5} {'req-':>5} {'max':>4} {'type':>4} {'enum':>4}")
    for ds, s in summary.items():
        c = s["counts"]
        print(f"{ds:16} {c['eilcd_paths']:6} {c['tidas_paths']:6} {c['shared_paths']:6} "
              f"{c['tidas_only']:6} {c['eilcd_only']:6} {c['made_required']:5} "
              f"{c['made_optional']:5} {c['max_changed']:4} {c['type_changed']:4} "
              f"{c['enum_changed']:4}")


if __name__ == "__main__":
    main()
