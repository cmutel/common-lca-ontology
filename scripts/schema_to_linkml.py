# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Convert the common schema's Python dataclasses to a LinkML schema.

The schema is the Python code inside ontology/common_schema.md (loaded with
apply_mappings.load_schema). Every dataclass becomes a LinkML class with its
fields as class-local attributes, so that two classes can use the same field
name with different meanings.

    dataclass            -> class (class_uri from @term, is_a from the Python base)
    @term sub_class_of   -> annotation rdfs_subClassOf (RDF superclasses outside the schema)
    attr(rdf=..., doc=)  -> attribute (slot_uri, description)
    X | None, list[X]    -> single-valued, multivalued
    Ref[X]               -> range X, inlined: false;  Ref[A | B] -> any_of
    X (a dataclass)      -> range X, inlined: true
    Enum                 -> enum, permissible values with meaning
    section of the .md   -> annotation section ("7. Flow objects: what flows")

Output: build/linkml/common_schema.yaml (or the path given as argument).
"""

import dataclasses
import enum
import re
import sys
import types
import typing
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apply_mappings as am  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "linkml" / "common_schema.yaml"

PREFIXES = {
    "lca": "https://w3id.org/lca-common#",
    "linkml": "https://w3id.org/linkml/",
    "bont": "http://ontology.bonsai.uno/core#",
    "prov": "http://www.w3.org/ns/prov#",
    "dcterms": "http://purl.org/dc/terms/",
    "dcat": "http://www.w3.org/ns/dcat#",
    "schema": "https://schema.org/",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "om": "http://www.ontology-of-units-of-measure.org/resource/om-2/",
    "qudt": "http://qudt.org/schema/qudt/",
    "time": "http://www.w3.org/2006/time#",
    "geo": "http://www.opengis.net/ont/geosparql#",
    "vcard": "http://www.w3.org/2006/vcard/ns#",
    "bibo": "http://purl.org/ontology/bibo/",
    "dqv": "http://www.w3.org/ns/dqv#",
    "un": "http://www.uncertml.org/",
    "odrl": "http://www.w3.org/ns/odrl/2/",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
}
SCALARS = {str: "string", float: "float", int: "integer", bool: "boolean", object: "Any"}
SCALARS_BY_NAME = {"date": "date", "datetime": "datetime"}


def sections(text):
    """{class name: section heading} from the position of each 'class X' in the markdown."""
    out, current = {}, None
    for line in text.splitlines():
        if m := re.match(r"## (\d+\..*)", line):
            current = m.group(1).strip()
        elif m := re.match(r"class (\w+)\b", line):
            out[m.group(1)] = current
    return out


def unwrap_optional(tp):
    if isinstance(tp, types.UnionType) or typing.get_origin(tp) is typing.Union:
        args = [a for a in typing.get_args(tp) if a is not type(None)]
        if len(args) == 1:
            return args[0]
    return tp


def range_of(tp):
    """Return (slot dict) for a Python type: range/any_of, multivalued, inlined."""
    slot = {}
    tp = unwrap_optional(tp)
    origin = typing.get_origin(tp)
    if origin is list:
        slot["multivalued"] = True
        tp = typing.get_args(tp)[0]
        origin = typing.get_origin(tp)
    if origin is dict:
        slot["range"] = "Any"
        slot["annotations"] = {"python_type": str(tp)}
        return slot
    if origin is not None and getattr(origin, "__name__", "") == "Ref":
        target = typing.get_args(tp)[0]
        names = [a.__name__ for a in typing.get_args(target)] if isinstance(target, types.UnionType) else [target.__name__]
        if len(names) == 1:
            slot["range"] = names[0]
        else:
            slot["any_of"] = [{"range": n} for n in names]
        slot["inlined"] = False
        return slot
    if tp in SCALARS:
        slot["range"] = SCALARS[tp]
    elif getattr(tp, "__name__", None) in SCALARS_BY_NAME:
        slot["range"] = SCALARS_BY_NAME[tp.__name__]
    elif isinstance(tp, type) and issubclass(tp, enum.Enum):
        slot["range"] = tp.__name__
    elif isinstance(tp, type) and dataclasses.is_dataclass(tp):
        slot["range"] = tp.__name__
        slot["inlined"] = True
        if slot.get("multivalued"):
            slot["inlined_as_list"] = True
    else:
        raise ValueError(f"unhandled type {tp!r}")
    return slot


def convert():
    text = am.SCHEMA_MD.read_text()
    _, ns = am.load_schema()
    section_of = sections(text)
    terms = ns["CLASS_TERMS"]
    title = re.search(r"^# (.+)$", text, flags=re.M).group(1)

    classes, enums = {}, {}
    for name, obj in ns.items():
        if not isinstance(obj, type) or getattr(obj, "__module__", "") != "common_schema":
            continue
        if issubclass(obj, enum.Enum):
            enums[name] = {
                "permissible_values": {m: {"meaning": v.value} for m, v in obj.__members__.items()},
                "annotations": {"section": section_of.get(name, "")},
            }
            continue
        if not dataclasses.is_dataclass(obj):
            continue
        t = terms.get(name, {})
        cls = {}
        doc = t.get("doc") or (obj.__doc__ or "").strip()
        if doc and not doc.startswith(f"{name}("):  # skip dataclass auto-docstrings
            cls["description"] = doc
        if t.get("rdf"):
            cls["class_uri"] = t["rdf"]
        bases = [b.__name__ for b in obj.__bases__ if dataclasses.is_dataclass(b)]
        if bases:
            cls["is_a"] = bases[0]
            if len(bases) > 1:
                cls["mixins"] = bases[1:]
        ann = {"section": section_of.get(name, "")}
        if t.get("sub_class_of"):
            ann["rdfs_subClassOf"] = ", ".join(t["sub_class_of"])
        cls["annotations"] = ann
        own = obj.__dict__.get("__annotations__", {})
        hints = typing.get_type_hints(obj, globalns=ns)
        attrs = {}
        for f in dataclasses.fields(obj):
            if f.name not in own:
                continue  # inherited: declared on the base class
            slot = {}
            if f.metadata.get("doc"):
                slot["description"] = f.metadata["doc"]
            if f.metadata.get("rdf"):
                slot["slot_uri"] = f.metadata["rdf"]
            slot.update(range_of(hints[f.name]))
            attrs[f.name] = slot
        if attrs:
            cls["attributes"] = attrs
        classes[name] = cls

    # Range of dict-typed fields (Resource.extensions...): anything goes.
    classes["Any"] = {"class_uri": "linkml:Any", "description": "Any value (format extension content)."}
    return {
        "id": "https://w3id.org/lca-common",
        "name": "lca_common",
        "title": title,
        "description": "Generated from the Python dataclasses in ontology/common_schema.md by scripts/schema_to_linkml.py. Do not edit by hand.",
        "license": "MIT",
        "prefixes": PREFIXES,
        "default_prefix": "lca",
        "default_range": "string",
        "imports": ["linkml:types"],
        "classes": classes,
        "enums": enums,
    }


def main(argv):
    out = Path(argv[0]) if argv else OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    schema = convert()
    with open(out, "w") as fh:
        yaml.safe_dump(schema, fh, sort_keys=False, allow_unicode=True, width=100)
    n_attr = sum(len(c.get("attributes", {})) for c in schema["classes"].values())
    print(f"{out.relative_to(ROOT)}: {len(schema['classes'])} classes, {n_attr} attributes, {len(schema['enums'])} enums")


if __name__ == "__main__":
    main(sys.argv[1:])
