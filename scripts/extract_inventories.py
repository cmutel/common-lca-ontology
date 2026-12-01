# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6", "rdflib>=7"]
# ///
"""Extract schema-derived field inventories for ecoSpold 1, ecoSpold 2, olca-schema and BONSAI.

eILCD and TIDAS inventories already exist in results/tidas_vs_eilcd/ (produced
by compare_tidas_eilcd.py); this script covers the other three formats using
the same flattening code and the same path notation.

Sources (all schema-derived, nothing here says anything about usage):

    ecoSpold 1   inventories/_vendor/ecospold1_xsd/  (see PROVENANCE.md there)
    ecoSpold 2   software/documentation_on_ecospold2_format.v1.0.13/Schemas/
                 datasets/ (activity datasets) and MasterData/
    olca-schema  software/olca-schema/yaml/*.yaml
    BONSAI       software/bonsai-ontology/core/ontology_v0.2.ttl (reference
                 ontology, not an exchange format)

Writes to inventories/:
    ecospold1_<dataset>.csv, ecospold2_<dataset>.csv, olca_schema.csv,
    bonsai_core.csv

Usage: uv run scripts/extract_inventories.py
"""

import csv
import sys
from pathlib import Path

import yaml
from rdflib import OWL, RDF, RDFS, Graph, URIRef
from rdflib.collection import Collection

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compare_tidas_eilcd import XS, XsdFile, XsdFlattener, field  # noqa: E402

OUT = ROOT / "inventories"
ES1_DIR = OUT / "_vendor" / "ecospold1_xsd"
ES2_DIR = ROOT / "software" / "documentation_on_ecospold2_format.v1.0.13" / "Schemas"
OLCA_DIR = ROOT / "software" / "olca-schema" / "yaml"
BONSAI_TTL = ROOT / "software" / "bonsai-ontology" / "core" / "ontology_v0.2.ttl"

COLUMNS = ["path", "min", "max", "type", "enum", "note", "doc"]


class ChameleonRegistry:
    """XSD definitions reachable from one root file, following include/import.

    ecoSpold 1 uses chameleon includes (included files have no
    targetNamespace and take the includer's), and its three dataset
    variants define the same type names in different namespaces, so one
    registry is built per root file instead of per directory.
    """

    def __init__(self, root_path):
        self.defs = {}
        self.prohibited = set()  # (complexType name, attribute name) removed by xsd:redefine
        self._load(Path(root_path), None, set())

    def _load(self, path, inherited_tns, seen):
        key = (path, inherited_tns)
        if key in seen or not path.exists():
            return
        seen.add(key)
        f = XsdFile(path)
        if f.tns is None and inherited_tns is not None:
            f.tns = inherited_tns
            f.prefixes.setdefault("", inherited_tns)
            # unprefixed type references in a chameleon file point to the includer's namespace
            for prefix, uri in list(f.prefixes.items()):
                if uri is None:
                    f.prefixes[prefix] = inherited_tns
        for node in f.root:
            tag = node.tag.replace(XS, "")
            if tag in ("include", "redefine"):
                # redefine: keep the original definitions and record what the
                # redefinition prohibits (the only use in ecoSpold is a restriction)
                self._load(path.parent / node.get("schemaLocation"), f.tns, seen)
                for ct in node.iter(XS + "complexType"):
                    for attr in ct.iter(XS + "attribute"):
                        if attr.get("use") == "prohibited":
                            self.prohibited.add((ct.get("name"), attr.get("name")))
            elif tag == "import":
                self._load(path.parent / node.get("schemaLocation"), None, seen)
            name = node.get("name")
            if name:
                self.defs.setdefault((tag, f.tns, name), (node, f))

    def get(self, kind, f, qname):
        ns, local = f.qname(qname)
        if ns == "http://www.w3.org/2001/XMLSchema":
            return None
        found = self.defs.get((kind, ns, local))
        if found is None and ":" not in qname:
            found = self.defs.get((kind, f.tns, local))
        return found


def documentation(node):
    if node is None:
        return ""
    doc = node.find(f"{XS}annotation/{XS}documentation")
    return " ".join((doc.text or "").split()) if doc is not None else ""


class DocFlattener(XsdFlattener):
    """XsdFlattener that also keeps each element's xsd:documentation text."""

    def element(self, node, f, parent, dataset_ns, in_choice, seen):
        before = set(self.fields)
        super().element(node, f, parent, dataset_ns, in_choice, seen)
        target = node
        if node.get("ref"):
            found = self.reg.get("element", f, node.get("ref"))
            target = found[0] if found else node
        for path in set(self.fields) - before:
            if path.count("/") == (parent.count("/") + 1 if parent else 0):
                self.fields[path]["doc"] = documentation(target)

    def attribute(self, node, f, path):
        before = set(self.fields)
        super().attribute(node, f, path)
        for p in set(self.fields) - before:
            self.fields[p]["doc"] = documentation(node)


def flatten_root(xsd_path, root_name):
    reg = ChameleonRegistry(xsd_path)
    f = XsdFile(xsd_path)
    node, nf = reg.defs[("element", f.tns, root_name)]
    fl = DocFlattener(reg)
    fl.fields[root_name] = field(min=1, doc=documentation(node))
    fl.content(node, nf, root_name, fl.fields[root_name], f.tns, frozenset())
    return prune(fl.fields, reg.prohibited)


def prune(fields, prohibited):
    """Drop elements with maxOccurs=0 (and their subtrees) and prohibited attributes."""
    dead = [p for p, r in fields.items() if r.get("max") == 0]
    for p, r in fields.items():
        for type_name, attr in prohibited:
            if r.get("type") == type_name and f"{p}/@{attr}" in fields:
                dead.append(f"{p}/@{attr}")
    return {
        p: r
        for p, r in fields.items()
        if not any(p == d or p.startswith(d + "/") for d in dead)
    }


def write(name, fields):
    rows = []
    for path, rec in sorted(fields.items()):
        if path.rsplit("/", 1)[-1].startswith(("@xmlns", "@xsi:")):
            continue
        rows.append(
            {
                "path": path,
                "min": rec.get("min", ""),
                "max": rec.get("max", ""),
                "type": rec.get("type", ""),
                "enum": "|".join(rec["enum"]) if rec.get("enum") else "",
                "note": rec.get("note", ""),
                "doc": rec.get("doc", ""),
            }
        )
    with open(OUT / f"{name}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"{name}: {len(rows)} paths")
    return rows


def ecospold1():
    for variant, xsd in [
        ("dataset", "EcoSpold01Dataset.xsd"),
        ("elementary", "EcoSpold01ElementaryDataset.xsd"),
        ("impact", "EcoSpold01ImpactDataset.xsd"),
    ]:
        write(f"ecospold1_{variant}", flatten_root(ES1_DIR / xsd, "ecoSpold"))


def ecospold2():
    fields = flatten_root(ES2_DIR / "datasets" / "EcoSpold02.xsd", "ecoSpold")
    # childActivityDataset (parent/child inheritance) is the same tree in another
    # namespace with relaxed cardinalities; it is listed separately and mapped by
    # analogy to activityDataset.
    child = {p: r for p, r in fields.items() if p.startswith("ecoSpold/childActivityDataset")}
    parent = {p: r for p, r in fields.items() if not p.startswith("ecoSpold/childActivityDataset")}
    write("ecospold2_activity", parent)
    write("ecospold2_childactivity", child)
    for xsd in sorted((ES2_DIR / "MasterData").glob("*.xsd")):
        f = XsdFile(xsd)
        roots = [n.get("name") for n in f.root if n.tag == XS + "element"]
        for root_name in roots:
            name = xsd.stem.removeprefix("EcoSpold02").lower()
            write(f"ecospold2_masterdata_{name}", flatten_root(xsd, root_name))


def olca_schema():
    rows = []
    for path in sorted(OLCA_DIR.glob("*.yaml")):
        spec = yaml.safe_load(path.read_text())
        if "class" in spec:
            c = spec["class"]
            rows.append(
                {
                    "path": c["name"],
                    "min": "",
                    "max": "",
                    "type": "class" + (f" < {c['superClass']}" if c.get("superClass") else ""),
                    "enum": "",
                    "note": "",
                    "doc": " ".join((c.get("doc") or "").split()),
                }
            )
            for p in c.get("properties", []):
                t = str(p.get("type", ""))
                rows.append(
                    {
                        "path": f"{c['name']}.{p['name']}",
                        "min": 0 if p.get("optional") else "",
                        "max": "n" if t.startswith("List[") else 1,
                        "type": t,
                        "enum": "",
                        "note": "optional" if p.get("optional") else "",
                        "doc": " ".join((p.get("doc") or "").split()),
                    }
                )
        elif "enum" in spec:
            e = spec["enum"]
            rows.append(
                {
                    "path": e["name"],
                    "min": "",
                    "max": "",
                    "type": "enum",
                    "enum": "|".join(i["name"] for i in e.get("items", [])),
                    "note": "",
                    "doc": " ".join((e.get("doc") or "").split()),
                }
            )
    with open(OUT / "olca_schema.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"olca_schema: {len(rows)} rows")


def bonsai():
    """One row per bont: class and one per (domain class, property).

    Paths follow olca_schema.csv: `Class` and `Class.property`, with local
    names. A property whose domain is a union (hasLocation) gets one row per
    member class. The owl:Ontology header and the xsd datatype declarations
    are not listed.
    """
    g = Graph().parse(BONSAI_TTL)
    g.namespace_manager.bind("bont", "http://ontology.bonsai.uno/core#", replace=True)
    for prefix, ns in [
        ("om2", "http://www.ontology-of-units-of-measure.org/resource/om-2/"),
        ("dcterms", "http://purl.org/dc/terms/"),
        ("schema", "http://schema.org/"),  # http, as in the Turtle (rdflib's default is https)
    ]:
        g.namespace_manager.bind(prefix, ns, override=True, replace=True)
    bont = "http://ontology.bonsai.uno/core#"

    def name(node):
        return node.removeprefix(bont) if str(node).startswith(bont) else node.n3(g.namespace_manager)

    def text(s, p):
        return " ".join(str(g.value(s, p) or "").split())

    rows = []
    for c in sorted(g.subjects(RDF.type, OWL.Class)):
        if not isinstance(c, URIRef):
            continue
        supers = ", ".join(sorted(name(o) for o in g.objects(c, RDFS.subClassOf)))
        rows.append(
            {"path": name(c), "min": "", "max": "", "type": "class" + (f" < {supers}" if supers else ""),
             "enum": "", "note": "", "doc": text(c, RDFS.comment)}
        )
    for p in sorted(g.subjects(RDF.type, OWL.ObjectProperty)):
        functional = (p, RDF.type, OWL.FunctionalProperty) in g
        domain = g.value(p, RDFS.domain)
        union = g.value(domain, OWL.unionOf) if domain is not None else None
        domains = list(Collection(g, union)) if union is not None else [domain]
        notes = ["functional"] if functional else []
        if union is not None:
            notes.append("domain is a union: " + " | ".join(name(d) for d in domains))
        supers = [name(o) for o in g.objects(p, RDFS.subPropertyOf)]
        if supers:
            notes.append("subPropertyOf " + ", ".join(sorted(supers)))
        for d in domains:
            rows.append(
                {"path": f"{name(d)}.{name(p)}", "min": "", "max": 1 if functional else "n",
                 "type": name(g.value(p, RDFS.range)), "enum": "", "note": "; ".join(notes),
                 "doc": text(p, RDFS.comment)}
            )
    rows.sort(key=lambda r: r["path"])
    with open(OUT / "bonsai_core.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"bonsai_core: {len(rows)} rows")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    ecospold1()
    ecospold2()
    olca_schema()
    bonsai()
