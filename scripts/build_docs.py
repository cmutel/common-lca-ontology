# /// script
# requires-python = ">=3.11"
# dependencies = ["linkml"]
# ///
"""Generate the Markdown sources of the documentation site, and the OWL.

Inputs
    ontology/common_schema.yaml           the schema (LinkML)
    ontology/common_schema.md             its rationale: intro and numbered sections; each
                                          ```classes block lists the classes a section defines
    mappings/<format>_to_common.csv       crosswalks (schema-derived)
    results/schema_usage.csv              which formats map to each class and field
    results/ilcd_usage/common_targets.csv ILCD usage verdict per target (usage-derived)
    examples/bafu_2026_v1/*.yaml          the worked example (scripts/build_example.py), validated here
    docs_src/example.md                   its prose; <!-- example:... --> markers are filled in

Output
    build/linkml/common_schema.owl.ttl    OWL serialisation (LinkML gen-owl)
    build/docs/
    index.md                  intro of common_schema.md
    example.md                one dataset in the common schema
    schema.md                 the whole schema on one page: hierarchy, a diagram
                              per section, every class with its fields
    sections/<nn>.md          one page per section; class definitions become tables
    classes/<Class>.md        one page per class: fields, crosswalk, ILCD usage
    classes/index.md          all classes
    downloads/                LinkML YAML, OWL Turtle

    build/mkdocs.yml          site config: docs_src/mkdocs.yml plus the navigation

Then build the site with Zensical (or MkDocs Material, which reads the same config):

    uvx zensical build -f build/mkdocs.yml      # -> build/site/
"""

import csv
import re
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

import yaml
from linkml.generators.owlgen import OwlSchemaGenerator
from linkml.validator import validate
from linkml_runtime.utils.schemaview import SchemaView

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_MD = ROOT / "ontology" / "common_schema.md"
LINKML = ROOT / "ontology" / "common_schema.yaml"
OWL = ROOT / "build" / "linkml" / "common_schema.owl.ttl"
DOCS = ROOT / "build" / "docs"
REPO_URL = "https://github.com/cmutel/common-lca-ontology/blob/main/"
EXAMPLE = ROOT / "examples" / "bafu_2026_v1" / "cogen_heat_jakobsberg.yaml"
EXAMPLE_MD = ROOT / "docs_src" / "example.md"
EXAMPLE_ROOTS = {  # top-level key of the example file -> class of its objects
    "activity": "Activity",
    "flow_objects": "FlowObject",
    "units": "Unit",
    "locations": "Location",
    "agents": "Agent",
    "sources": "Source",
    "catalogs": "Catalog",
    "concept_schemes": "ConceptScheme",
    "concepts": "Concept",
}

FORMATS = {  # file stem -> label; bonsai is a reference ontology, not a format
    "eilcd": "eILCD",
    "tidas": "TIDAS",
    "ecospold1": "ecoSpold 1",
    "ecospold2": "ecoSpold 2",
    "olca": "olca-schema",
    "bonsai": "BONSAI",
}
EXCHANGE = ["eilcd", "tidas", "ecospold1", "ecospold2", "olca"]
NO_TARGET = {"structural", "unmapped", "dropped", ""}
USAGE_PROVENANCE = (
    "ILCD process and flow data sets only: 10,259 processes and 134,700 flows from 10 providers, "
    "retrieved May 2025 ([provenance]({repo}results/ilcd_usage/README.md))."
)


# ------------------------------------------------------------------ inputs


def read_csv(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def tracked_files():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    files = set(out.split())
    dirs = {str(Path(f).parents[i]) + "/" for f in files for i in range(len(Path(f).parents) - 1)}
    return files | dirs


class Model:
    """The LinkML schema plus lookups the pages need."""

    def __init__(self, section_of):
        self.sv = SchemaView(str(LINKML))
        self.classes = {n: c for n, c in self.sv.all_classes().items() if c.class_uri != "linkml:Any"}
        self.enums = dict(self.sv.all_enums())
        self.section = section_of
        self.children = defaultdict(list)
        self.referenced_by = defaultdict(list)
        for name, cls in self.classes.items():
            if cls.is_a:
                self.children[cls.is_a].append(name)
            for fname, slot in cls.attributes.items():
                for r in self.ranges(slot):
                    self.referenced_by[r].append((name, fname))

    def ranges(self, slot):
        if slot.any_of:
            return [a.range for a in slot.any_of]
        return [slot.range] if slot.range else []

    def ancestors(self, name):
        out, c = [], self.classes[name].is_a
        while c:
            out.append(c)
            c = self.classes[c].is_a
        return out

    def declaring(self, cls, field):
        """Activity.id -> Resource: the class that declares the field (or None)."""
        for c in [cls, *self.ancestors(cls)] if cls in self.classes else []:
            if field in self.classes[c].attributes:
                return c
        return None

    def expand(self, curie):
        try:
            return self.sv.expand_curie(curie)
        except Exception:
            return curie


def load_crosswalk(model):
    """{(class, field or ''): {format: [rows]}} for content-bearing mapping rows."""
    xwalk = defaultdict(lambda: defaultdict(list))
    for fmt in FORMATS:
        for row in read_csv(ROOT / "mappings" / f"{fmt}_to_common.csv"):
            if row["relation"] in NO_TARGET:
                continue
            for t in filter(None, (x.strip() for x in row["target"].split(";"))):
                cls, _, fld = t.partition(".")
                if fld:
                    cls = model.declaring(cls, fld) or cls
                xwalk[(cls, fld)][fmt].append(row)
    return xwalk


def load_formats():
    """{target: [formats]} from results/schema_usage.csv."""
    out = {}
    for row in read_csv(ROOT / "results" / "schema_usage.csv"):
        out[row["target"]] = [f for f in FORMATS if row.get(f) == "x"]
    return out


def load_usage():
    return {r["target"]: r for r in read_csv(ROOT / "results" / "ilcd_usage" / "common_targets.csv")}


# ------------------------------------------------------------------ markdown helpers


def esc(text):
    return (text or "").replace("|", "\\|").replace("\n", " ")


def class_link(name, prefix="../classes/"):
    return f"[`{name}`]({prefix}{name}.md)"


def autolink(text, model, files, prefix):
    """Link `Class`, `Class.field` and repository paths in backticks (not inside code blocks)."""

    def repl(m):
        token = m.group(1)
        cls, _, fld = token.partition(".")
        if cls in model.classes and (not fld or model.declaring(cls, fld)):
            anchor = f"#{fld}" if fld else ""
            target = model.declaring(cls, fld) if fld else cls
            return f"[`{token}`]({prefix}{target}.md{anchor})"
        path = token.split(" ")[0].rstrip(",")
        if path in files and not path.startswith(("software/", "literature/")):
            return f"[`{token}`]({REPO_URL}{path})"
        return m.group(0)

    parts = re.split(r"(```.*?```)", text, flags=re.S)
    return "".join(p if p.startswith("```") else re.sub(r"(?<!\[)`([^`\n]+)`", repl, p) for p in parts)


def slug(heading):
    num = heading.split(".")[0]
    return f"{int(num):02d}"


def split_sections(text):
    """Return (intro, [(heading, body)]) for the '## N.' sections."""
    chunks = re.split(r"^## (?=\d+\.)", text, flags=re.M)
    intro = chunks[0]
    out = []
    for c in chunks[1:]:
        heading, _, body = c.partition("\n")
        out.append((heading.strip(), body))
    return intro, out


# ------------------------------------------------------------------ pages


def cardinality(slot):
    return ("1" if slot.required else "0") + (("..n" if slot.multivalued else "..1"))


def type_cell(model, slot, prefix="", suffix=".md"):
    rs = model.ranges(slot)
    links = " \\| ".join(f"[{r}]({prefix}{r}{suffix})" if r in model.classes else r for r in rs)
    if slot.inlined is False:
        return f"Ref[{links}]"
    return links


def formats_cell(fmts):
    shown = [FORMATS[f] for f in fmts if f in EXCHANGE]
    extra = " + BONSAI" if "bonsai" in fmts else ""
    return (f"{len(shown)}/5: " + ", ".join(shown) if shown else "–") + extra


def class_table(names, model, prefix):
    lines = ["| Class | RDF class | Definition |", "|---|---|---|"]
    for n in names:
        if n in model.enums:
            e = model.enums[n]
            values = ", ".join(f"`{k}` (`{v.meaning}`)" for k, v in e.permissible_values.items())
            lines.append(f"| `{n}` (enumeration) | | {esc(e.description)} Values: {values} |")
            continue
        c = model.classes[n]
        lines.append(f"| {class_link(n, prefix)} | `{c.class_uri}` | {esc(c.description)} |")
    return "\n".join(lines)


CLASSES_BLOCK = re.compile(r"^```classes\n(.*?)^```", flags=re.S | re.M)


def sections_of_classes(text, model_names):
    """{class or enum: section heading} from the ```classes blocks; exits on inconsistencies."""
    section_of, problems, current = {}, [], None
    for m in re.finditer(r"^## (\d+\.[^\n]*)$|" + CLASSES_BLOCK.pattern, text, flags=re.S | re.M):
        if m.group(1):
            current = m.group(1).strip()
            continue
        for name in m.group(2).split():
            if name not in model_names:
                problems.append(f"{name}: listed in section {current!r} but not in {LINKML.name}")
            elif name in section_of:
                problems.append(f"{name}: listed in two sections")
            section_of[name] = current
    problems += [f"{n}: in {LINKML.name} but in no ```classes block" for n in model_names if n not in section_of]
    if problems:
        raise SystemExit("\n".join(problems))
    return section_of


def section_page(heading, body, model, files):
    body = CLASSES_BLOCK.sub(lambda m: class_table(m.group(1).split(), model, "../classes/"), body)
    body = autolink(body, model, files, "../classes/")
    return f"# {heading}\n{body}"


def mermaid(name, model):
    cls = model.classes[name]
    lines = ["```mermaid", "---", "config:", "  class:", "    hideEmptyMembersBox: true", "---", "classDiagram", "  direction LR", f"  class {name}"]
    if cls.is_a:
        lines.append(f"  {cls.is_a} <|-- {name}")
    for ch in sorted(model.children[name]):
        lines.append(f"  {name} <|-- {ch}")
    for fname, slot in cls.attributes.items():
        for r in model.ranges(slot):
            if r not in model.classes or r == "Any":
                continue
            arrow = "-->" if slot.inlined is False else "*--"
            lines.append(f'  {name} {arrow} "{cardinality(slot)}" {r} : {fname}')
    lines.append("```")
    return "\n".join(lines) if len(lines) > 10 else ""


def crosswalk_block(rows_by_fmt, indent=""):
    """Collapsible admonition per format, listing the source paths."""
    if not rows_by_fmt:
        return f"{indent}*No format maps to this.*\n"
    out = []
    for fmt in FORMATS:
        rows = rows_by_fmt.get(fmt, [])
        if not rows:
            continue
        rels = defaultdict(int)
        for r in rows:
            rels[r["relation"]] += 1
        summary = ", ".join(f"{k} {v}" for k, v in sorted(rels.items()))
        kind = "??? quote" if fmt == "bonsai" else ("???+ abstract" if len(rows) <= 3 else "??? abstract")
        out.append(f'{indent}{kind} "{FORMATS[fmt]}: {len(rows)} path{"s" if len(rows) > 1 else ""} ({summary})"')
        out.append("")
        out.append(f"{indent}    | Dataset | Path | Relation | Note |")
        out.append(f"{indent}    |---|---|---|---|")
        for r in rows:
            out.append(f"{indent}    | {esc(r['dataset'])} | `{esc(r['path'])}` | {r['relation']} | {esc(r['note'])} |")
        out.append("")
    return "\n".join(out) + "\n"


def usage_block(u):
    if not u:
        return '!!! note "ILCD usage (usage-derived)"\n\n    No eILCD process or flow field maps here, so the survey says nothing about it.\n'
    lines = [f'!!! info "ILCD usage (usage-derived): {u["verdict"]}"', ""]
    rows = []
    if u.get("max_share_used"):
        rows.append(("Share of data sets that fill it (best path)", f"{float(u['max_share_used']):.1%}"))
    if u.get("best_share_informative"):
        rows.append(("Share with informative content", f"{float(u['best_share_informative']):.1%}"))
    if u.get("max_providers"):
        rows.append(("Packages that use it", u["max_providers"]))
    if u.get("best_path"):
        rows.append(("Best eILCD path", f"`{u['best_path']}`"))
    rows.append(("eILCD paths mapped / used", f"{u['eilcd_paths']} / {u['eilcd_paths_used']}"))
    if u.get("tiers_by_kind"):
        rows.append(("Tier by data set kind", esc(u["tiers_by_kind"])))
    lines += ["    | | |", "    |---|---|"] + [f"    | {k} | {v} |" for k, v in rows]
    lines += ["", "    " + USAGE_PROVENANCE.format(repo=REPO_URL), ""]
    return "\n".join(lines)


def class_page(name, model, xwalk, fmts, usage, files, line_of):
    cls = model.classes[name]
    section = model.section[name]
    p = []
    p.append(f"# {name}\n")
    if cls.description:
        p.append(autolink(cls.description, model, files, "") + "\n")
    facts = [
        ("RDF class", f"[`{cls.class_uri}`]({model.expand(cls.class_uri)})"),
        ("Section", f"[{section}](../sections/{slug(section)}.md)"),
    ]
    if cls.is_a:
        facts.append(("Subclass of", " → ".join(class_link(a, "") for a in model.ancestors(name))))
    for label, terms in (("Equivalent to (exact match)", cls.exact_mappings), ("Close match", cls.close_mappings)):
        if terms:
            facts.append((label, ", ".join(f"[`{t}`]({model.expand(t)})" for t in terms)))
    if cls.abstract:
        facts.append(("Abstract", "yes: every instance is one of the subclasses"))
    if "rdfs_subClassOf" in cls.annotations:
        facts.append(("Also subclass of (RDF)", ", ".join(f"`{x.strip()}`" for x in cls.annotations["rdfs_subClassOf"].value.split(","))))
    if model.children[name]:
        facts.append(("Subclasses", ", ".join(class_link(c, "") for c in sorted(model.children[name]))))
    refs = sorted(set(model.referenced_by[name]))
    if refs:
        facts.append(("Used by", ", ".join(f"[`{c}.{f}`]({c}.md#{f})" for c, f in refs)))
    facts.append(("Formats mapping to the class (schema-derived)", formats_cell(fmts.get(name, []))))
    if name in line_of:
        facts.append(("Source", f"[`ontology/common_schema.yaml`, line {line_of[name]}]({REPO_URL}ontology/common_schema.yaml#L{line_of[name]})"))
    p.append("| Property | Value |\n|---|---|\n" + "\n".join(f"| {k} | {v} |" for k, v in facts) + "\n")

    diagram = mermaid(name, model)
    if diagram:
        p.append(diagram + "\n")

    if xwalk.get((name, "")):
        p.append("## Crosswalk for the class (schema-derived)\n")
        p.append(crosswalk_block(xwalk[(name, "")]))

    attrs = cls.attributes
    if attrs:
        p.append("## Fields\n")
        p.append("Formats: which exchange formats have a field that maps here (schema-derived). "
                 "ILCD usage: verdict from the ILCD survey (usage-derived, ILCD processes and flows only).\n")
        p.append("| Field | Type | Card. | RDF property | Formats | ILCD usage |\n|---|---|---|---|---|---|")
        for fname, slot in attrs.items():
            target = f"{name}.{fname}"
            u = usage.get(target, {}).get("verdict", "")
            p.append(
                f"| [`{fname}`](#{fname}) | {type_cell(model, slot)} | {cardinality(slot)} | `{slot.slot_uri}` "
                f"| {formats_cell(fmts.get(target, []))} | {esc(u) or '–'} |"
            )
        p.append("")

    inherited = [(a, list(model.classes[a].attributes)) for a in model.ancestors(name)]
    inherited = [(a, fs) for a, fs in inherited if fs]
    if inherited:
        p.append("## Inherited fields\n")
        for a, fs in inherited:
            p.append(f"From {class_link(a, '')}: " + ", ".join(f"[`{f}`]({a}.md#{f})" for f in fs) + "\n")

    if attrs:
        p.append("## Field details\n")

    for fname, slot in attrs.items():
        target = f"{name}.{fname}"
        p.append(f"### {fname} {{ #{fname} }}\n")
        if slot.description:
            p.append(autolink(slot.description, model, files, "") + "\n")
        p.append(f"`{slot.slot_uri}` · {type_cell(model, slot)} · {cardinality(slot)}\n")
        p.append("**Crosswalk (schema-derived)**\n")
        p.append(crosswalk_block(xwalk.get((name, fname), {})))
        p.append(usage_block(usage.get(target)))
    return "\n".join(p)


VOCABULARY = {"Concept", "ConceptScheme", "Classification"}


def overview_diagram(names, model):
    """Class diagram of one section: its classes, inheritance and the fields linking them.

    Text fields (LangString) and controlled values (Concept, outside the vocabulary classes)
    are left out: nearly every class has them, and they would hide the structure.
    """
    inside = set(names) - {"LangString"}
    lines = ["```mermaid", "---", "config:", "  class:", "    hideEmptyMembersBox: true", "---", "classDiagram", "  direction LR"]
    lines += [f"  class {n}" for n in names if n in inside]
    for n in names:
        if n not in inside:
            continue
        cls = model.classes[n]
        if cls.is_a in inside:
            lines.append(f"  {cls.is_a} <|-- {n}")
        for fname, slot in cls.attributes.items():
            for r in model.ranges(slot):
                if r == "Concept" and n not in VOCABULARY:
                    continue
                if r in inside:
                    arrow = "-->" if slot.inlined is False else "*--"
                    lines.append(f'  {n} {arrow} "{cardinality(slot)}" {r} : {fname}')
    lines.append("```")
    return "\n".join(lines)


def overview_page(model, fmts, sections, files):
    """The whole schema on one page. Type links point to anchors on the same page."""
    by_section = defaultdict(list)
    for n, s in model.section.items():
        by_section[s].append(n)
    n_fields = sum(len(c.attributes) for c in model.classes.values())
    p = [
        "---\nhide:\n  - navigation\n---\n",
        "# Schema at a glance\n",
        f"All {len(model.classes)} classes and {n_fields} fields of the common schema on one page, "
        "grouped by the sections of the rationale. Class names link within this page; "
        "*full page →* after a class opens its page with crosswalks and ILCD usage.\n",
        "Notation: `Ref[T]` is a reference (IRI) to a resource of type `T`; other class-valued fields "
        "are part of their parent. Cardinality is `0..1` or `0..n`; no field is required except the `id` of classes that can be referenced "
        "and `Distribution.type` (`1..1`), which names the distribution's subclass. "
        "In diagrams, a filled diamond is containment, an arrow a reference, a hollow triangle inheritance; "
        "diagrams show the links between classes of one section and leave out text fields (`LangString`) and controlled values (`Concept`). "
        "*Formats* counts the exchange formats with a field that maps here (schema-derived).\n",
        '<div class="schema-overview" markdown>\n',
        "## Class hierarchy\n",
    ]

    def tree(name, depth):
        kids = sorted(model.children[name])
        if kids and not any(model.children[k] for k in kids):
            return [f"{'    ' * depth}- **[{name}](#{name})**: " + ", ".join(f"[{k}](#{k})" for k in kids)]
        out = [f"{'    ' * depth}- **[{name}](#{name})**"]
        for ch in kids:
            out += tree(ch, depth + 1)
        return out

    roots = [n for n in model.classes if not model.classes[n].is_a]
    with_children = sorted(n for n in roots if model.children[n])
    p += [line for r in with_children for line in tree(r, 0)]
    standalone = sorted(n for n in roots if not model.children[n])
    p.append(f"- *No superclass*: " + ", ".join(f"[{n}](#{n})" for n in standalone))
    p.append("")

    for heading, _ in sections:
        names = by_section.get(heading, [])
        classes = [n for n in names if n in model.classes]
        enums = [n for n in names if n in model.enums]
        if not names:
            continue
        p.append(f"## {heading}\n")
        p.append(f"[Rationale](sections/{slug(heading)}.md) · " + ", ".join(f"[{n}](#{n})" for n in names) + "\n")
        if len(classes) > 1:
            p.append(overview_diagram(classes, model) + "\n")
        for n in classes:
            cls = model.classes[n]
            p.append(f"### {n} {{ #{n} }}\n")
            meta = [f"`{cls.class_uri}`"]
            if cls.is_a:
                meta.append("subclass of " + " → ".join(f"[{a}](#{a})" for a in model.ancestors(n)))
            meta.append(f"formats: {formats_cell(fmts.get(n, []))}")
            meta.append(f"[full page →](classes/{n}.md)")
            p.append(" · ".join(meta) + "\n")
            if cls.description:
                p.append(esc(cls.description) + "\n")
            if cls.attributes:
                p.append("| Field | Type | Card. | RDF property | Formats | Definition |\n|---|---|---|---|---|---|")
                for fname, slot in cls.attributes.items():
                    f = fmts.get(f"{n}.{fname}", [])
                    shown = len([x for x in f if x in EXCHANGE])
                    p.append(
                        f"| [`{fname}`](classes/{n}.md#{fname}) | {type_cell(model, slot, '#', '')} | {cardinality(slot)} "
                        f"| `{slot.slot_uri}` | {shown or '–'} | {esc(slot.description)} |"
                    )
                p.append("")
            inherited = [(a, list(model.classes[a].attributes)) for a in model.ancestors(n)]
            for a, fs in inherited:
                if fs:
                    p.append(f"Inherited from [{a}](#{a}): " + ", ".join(f"`{x}`" for x in fs) + "\n")
        for n in enums:
            e = model.enums[n]
            p.append(f"### {n} {{ #{n} }}\n")
            p.append(f"Enumeration. {esc(e.description)}\n")
            p.append("| Value | Meaning |\n|---|---|")
            p += [f"| `{k}` | `{v.meaning}` |" for k, v in e.permissible_values.items()]
            p.append("")
    p.append("</div>")
    return "\n".join(p)


def classes_index(model):
    lines = ["# All classes\n", "| Class | Section | RDF class | Definition |", "|---|---|---|---|"]
    for n in sorted(model.classes):
        c = model.classes[n]
        s = model.section[n]
        lines.append(f"| {class_link(n, '')} | [{s.split(':')[0]}](../sections/{slug(s)}.md) | `{c.class_uri}` | {esc(c.description)} |")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ example


def example_objects(doc):
    for key, cls in EXAMPLE_ROOTS.items():
        items = doc.get(key, [])
        for obj in items if isinstance(items, list) else [items]:
            yield cls, obj


def validate_example(doc):
    """Validate every top-level object against its class; exit on errors."""
    problems = []
    for cls, obj in example_objects(doc):
        for r in validate(obj, str(LINKML), cls).results:
            problems.append(f"{cls} {obj.get('id', '')}: {r.message}")
    if problems:
        raise SystemExit("Example does not validate:\n" + "\n".join(problems))


def fields_used(doc, model):
    """{(declaring class, field)}: every field the example fills, walking inlined objects."""
    used = set()

    def walk(cls, obj):
        if not isinstance(obj, dict):
            return
        candidates = [cls] + sorted(n for n in model.classes if cls in model.ancestors(n))
        # a subclass instance in a superclass slot (LogNormal for Distribution): the type designator
        # names it; without one, pick the class that has all keys
        named = [c for c in candidates if model.classes[c].class_uri == obj.get("type")]
        cls = named[0] if named else next(c for c in candidates if all(model.declaring(c, k) for k in obj))
        for key, value in obj.items():
            owner = model.declaring(cls, key)
            used.add((owner, key))
            slot = model.classes[owner].attributes[key]
            ranges = [r for r in model.ranges(slot) if r in model.classes]
            if ranges and slot.inlined is not False:
                for v in value if isinstance(value, list) else [value]:
                    walk(ranges[0], v)

    for cls, obj in example_objects(doc):
        walk(cls, obj)
    return used


def example_flow_table(doc):
    names = {f["id"]: f["name"][0]["text"] for f in doc["flow_objects"]}
    types = {f["id"]: f["flow_type"].rsplit("/", 1)[1] for f in doc["flow_objects"]}
    lines = ["| Direction | Flow object | Type | Amount | Unit | GSD | Role |", "|---|---|---|---:|---|---:|---|"]
    for f in doc["activity"]["flows"]:
        a = f["amount"]
        gsd = a.get("uncertainty", {}).get("geometric_sd")
        gsd = f"{gsd:.2f}" if gsd else "–"
        ref = " **(reference)**" if f.get("is_reference") else ""
        lines.append(
            f"| {f['direction'].lower()} | {esc(names[f['flow_object']])}{ref} | {types[f['flow_object']]} "
            f"| {a['value']:.4g} | {a['unit'].rsplit('/', 1)[1]} | {gsd} | {f['role'].rsplit('/', 1)[1].replace('-', ' ')} |"
        )
    return "\n".join(lines)


def example_fields_table(used, model):
    n_all = sum(len(c.attributes) for c in model.classes.values())
    by_class = defaultdict(list)
    for c, f in used:
        by_class[c].append(f)
    order = {n: i for i, n in enumerate(model.classes)}
    lines = [
        f"The example fills **{len(used)} of the {n_all} fields** of the schema, in "
        f"{len(by_class)} of its {len(model.classes)} classes.\n",
        "| Class | Fields filled | Fields of the class |",
        "|---|---|---:|",
    ]
    for c in sorted(by_class, key=order.get):
        fs = [f for f in model.classes[c].attributes if f in by_class[c]]
        links = ", ".join(f"[`{f}`](classes/{c}.md#{f})" for f in fs)
        lines.append(f"| {class_link(c, 'classes/')} | {links} | {len(model.classes[c].attributes)} |")
    return "\n".join(lines)


def example_page(model, files):
    doc = yaml.safe_load(EXAMPLE.read_text())
    validate_example(doc)
    used = fields_used(doc, model)
    rel = EXAMPLE.relative_to(ROOT)
    yaml_block = "\n".join("    " + line for line in EXAMPLE.read_text().splitlines())
    def snippet(obj):
        return "```yaml\n" + yaml.safe_dump(obj, sort_keys=False, allow_unicode=True, width=100).rstrip() + "\n```"

    act = doc["activity"]
    header = {k: v for k, v in act.items() if k != "flows"}
    header["flows"] = ["... (below)"]
    fo_by_id = {f["id"]: f for f in doc["flow_objects"]}
    kind = lambda f: fo_by_id[f["flow_object"]]["flow_type"].rsplit("/", 1)[1]
    # the largest product input and the largest emission in kg: one of each kind of flow
    product_in = max((f for f in act["flows"] if kind(f) == "product" and f["direction"] == "INPUT"), key=lambda f: f["amount"]["value"])
    emission = max((f for f in act["flows"] if kind(f) == "elementary" and f["amount"]["unit"].endswith("/kg")), key=lambda f: f["amount"]["value"])
    parts = {
        "activity": snippet({"activity": header}),
        "flow": snippet({"flows": [product_in, emission]}),
        "flow_object": snippet({"flow_objects": [fo_by_id[product_in["flow_object"]], fo_by_id[emission["flow_object"]]]}),
        "flows": example_flow_table(doc),
        "fields": example_fields_table(used, model),
        "yaml": f'??? example "The full example: [`{rel}`]({REPO_URL}{rel}) ({len(EXAMPLE.read_text().splitlines())} lines)"\n\n    ```yaml\n{yaml_block}\n    ```',
    }
    text = EXAMPLE_MD.read_text()
    for key, value in parts.items():
        marker = f"<!-- example:{key} -->"
        if marker not in text:
            raise SystemExit(f"{EXAMPLE_MD.name}: marker {marker} missing")
        text = text.replace(marker, value)
    return autolink(text, model, files, "classes/")


# ------------------------------------------------------------------ main


def build_owl():
    OWL.parent.mkdir(parents=True, exist_ok=True)
    owl = OwlSchemaGenerator(
        str(LINKML),
        metaclasses=False,
        type_objects=False,
        consolidate_cardinality_axioms=True,
        skip_vacuous_min_zero_cardinality_axioms=True,
        skip_vacuous_local_range_axioms=True,
    )
    OWL.write_text(owl.serialize())


def main():
    text = SCHEMA_MD.read_text()
    sv = SchemaView(str(LINKML))
    names = [n for n, c in sv.all_classes().items() if c.class_uri != "linkml:Any"] + list(sv.all_enums())
    model = Model(sections_of_classes(text, names))
    build_owl()
    files = tracked_files()
    xwalk = load_crosswalk(model)
    fmts = load_formats()
    usage = load_usage()
    yaml_lines = LINKML.read_text().splitlines()
    line_of = {m.group(1): i + 1 for i, line in enumerate(yaml_lines) if (m := re.match(r"^  (\w+):$", line))}

    if DOCS.exists():
        shutil.rmtree(DOCS)
    (DOCS / "sections").mkdir(parents=True)
    (DOCS / "classes").mkdir()
    (DOCS / "downloads").mkdir()

    intro, sections = split_sections(text)
    toc = "\n".join(f"{i + 1}. [{h.split('. ', 1)[1]}](sections/{slug(h)}.md)" for i, (h, _) in enumerate(sections))
    downloads = (
        "## Downloads\n\n"
        "- [LinkML schema (YAML)](downloads/common_schema.yaml)\n"
        "- [OWL (Turtle)](downloads/common_schema.owl.ttl), generated by `gen-owl`\n"
    )
    overview = "The whole schema on one page: [Schema at a glance](schema.md).\n\n"
    (DOCS / "index.md").write_text(autolink(intro, model, files, "classes/") + "\n## Contents\n\n" + overview + toc + "\n\n" + downloads)
    (DOCS / "schema.md").write_text(overview_page(model, fmts, sections, files))
    (DOCS / "example.md").write_text(example_page(model, files))

    nav = []
    for heading, body in sections:
        (DOCS / "sections" / f"{slug(heading)}.md").write_text(section_page(heading, body, model, files))
        nav.append(heading)
    for name in model.classes:
        (DOCS / "classes" / f"{name}.md").write_text(class_page(name, model, xwalk, fmts, usage, files, line_of))
    (DOCS / "classes" / "index.md").write_text(classes_index(model))
    shutil.copy(LINKML, DOCS / "downloads")
    if OWL.exists():
        shutil.copy(OWL, DOCS / "downloads")
    shutil.copytree(ROOT / "docs_src" / "assets", DOCS / "assets")
    nav_yaml = "\n".join(f'      - "{h}": sections/{slug(h)}.md' for h in nav)
    (DOCS.parent / "mkdocs.yml").write_text(
        "# Generated by scripts/build_docs.py; edit docs_src/mkdocs.yml instead.\n"
        "INHERIT: ../docs_src/mkdocs.yml\n"
        "docs_dir: docs\n"
        "site_dir: site\n"
        "nav:\n"
        "  - Home: index.md\n"
        "  - Example: example.md\n"
        "  - Schema at a glance: schema.md\n"
        "  - Schema:\n"
        f"{nav_yaml}\n"
        "  - Classes: classes/index.md\n"
    )
    print(f"{DOCS.relative_to(ROOT)}: {len(sections)} sections, {len(model.classes)} class pages")


if __name__ == "__main__":
    main()
