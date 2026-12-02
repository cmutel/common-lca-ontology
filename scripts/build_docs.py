# /// script
# requires-python = ">=3.11"
# dependencies = ["linkml", "pyyaml"]
# ///
"""Generate the Markdown sources of the documentation site (MkDocs Material).

First regenerates the LinkML schema (scripts/schema_to_linkml.py) and its OWL
serialisation (LinkML gen-owl) in build/linkml/.

Inputs
    ontology/common_schema.md             the schema (dataclasses) and its prose: intro, sections 1-19
    mappings/<format>_to_common.csv       crosswalks (schema-derived)
    results/schema_usage.csv              which formats map to each class and field
    results/ilcd_usage/common_targets.csv ILCD usage verdict per target (usage-derived)

Output: build/docs/
    index.md                  intro of common_schema.md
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
from linkml_runtime.utils.schemaview import SchemaView

import schema_to_linkml

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_MD = ROOT / "ontology" / "common_schema.md"
LINKML = ROOT / "build" / "linkml" / "common_schema.yaml"
OWL = ROOT / "build" / "linkml" / "common_schema.owl.ttl"
DOCS = ROOT / "build" / "docs"
REPO_URL = "https://github.com/cmutel/common-lca-ontology/blob/main/"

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

    def __init__(self):
        self.sv = SchemaView(str(LINKML))
        self.classes = {n: c for n, c in self.sv.all_classes().items() if n != "Any"}
        self.section = {n: c.annotations["section"].value for n, c in self.classes.items()}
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
    return "0..n" if slot.multivalued else "0..1"


def type_cell(model, slot, prefix=""):
    rs = model.ranges(slot)
    links = " \\| ".join(f"[{r}]({prefix}{r}.md)" if r in model.classes else r for r in rs)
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
        c = model.classes[n]
        lines.append(f"| {class_link(n, prefix)} | `{c.class_uri}` | {esc(c.description)} |")
    return "\n".join(lines)


def section_page(heading, body, model, files):
    def replace_block(m):
        code = m.group(1)
        names = [n for n in re.findall(r"^class (\w+)\b", code, flags=re.M) if n in model.classes]
        if not names:
            return m.group(0)
        return class_table(names, model, "../classes/")

    body = re.sub(r"```python\n(.*?)```", replace_block, body, flags=re.S)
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
    if "rdfs_subClassOf" in cls.annotations:
        facts.append(("Also subclass of (RDF)", ", ".join(f"`{x.strip()}`" for x in cls.annotations["rdfs_subClassOf"].value.split(","))))
    if model.children[name]:
        facts.append(("Subclasses", ", ".join(class_link(c, "") for c in sorted(model.children[name]))))
    refs = sorted(set(model.referenced_by[name]))
    if refs:
        facts.append(("Used by", ", ".join(f"[`{c}.{f}`]({c}.md#{f})" for c, f in refs)))
    facts.append(("Formats mapping to the class (schema-derived)", formats_cell(fmts.get(name, []))))
    if name in line_of:
        facts.append(("Source", f"[`ontology/common_schema.md`, line {line_of[name]}]({REPO_URL}ontology/common_schema.md#L{line_of[name]})"))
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


def classes_index(model):
    lines = ["# All classes\n", "| Class | Section | RDF class | Definition |", "|---|---|---|---|"]
    for n in sorted(model.classes):
        c = model.classes[n]
        s = model.section[n]
        lines.append(f"| {class_link(n, '')} | [{s.split(':')[0]}](../sections/{slug(s)}.md) | `{c.class_uri}` | {esc(c.description)} |")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ main


def build_linkml():
    LINKML.parent.mkdir(parents=True, exist_ok=True)
    with open(LINKML, "w") as fh:
        yaml.safe_dump(schema_to_linkml.convert(), fh, sort_keys=False, allow_unicode=True, width=100)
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
    build_linkml()
    model = Model()
    files = tracked_files()
    xwalk = load_crosswalk(model)
    fmts = load_formats()
    usage = load_usage()
    text = SCHEMA_MD.read_text()
    line_of = {m.group(1): text[: m.start()].count("\n") + 1 for m in re.finditer(r"^class (\w+)\b", text, flags=re.M)}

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
    (DOCS / "index.md").write_text(autolink(intro, model, files, "classes/") + "\n## Contents\n\n" + toc + "\n\n" + downloads)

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
        "  - Schema:\n"
        f"{nav_yaml}\n"
        "  - Classes: classes/index.md\n"
    )
    print(f"{DOCS.relative_to(ROOT)}: {len(sections)} sections, {len(model.classes)} class pages")


if __name__ == "__main__":
    main()
