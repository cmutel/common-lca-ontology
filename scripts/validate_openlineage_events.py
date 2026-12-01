"""Validate OpenLineage RunEvent JSON files against the official JSON Schemas.

Checks each event against the core spec it should conform to (OpenLineage 2-0-2
RunEvent, with format checking, so a non-UUID runId is reported) and checks every
facet whose schema is listed in FACETS. Schemas are downloaded from openlineage.io
on each run.

Usage
    uv run --no-project --with jsonschema --with rfc3339-validator --with rfc3987 \
        python scripts/validate_openlineage_events.py results/lca_lineage_openlineage/example_events/*.json
"""

import json
import sys
import urllib.request
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

CORE = "https://openlineage.io/spec/2-0-2/OpenLineage.json"
# facet key in the event -> (schema URL, $defs name)
FACETS = {
    "documentation": ("https://openlineage.io/spec/facets/1-0-1/DocumentationJobFacet.json", "DocumentationJobFacet"),
    "dataSource": ("https://openlineage.io/spec/facets/1-0-1/DatasourceDatasetFacet.json", "DatasourceDatasetFacet"),
}


def fetch(url):
    with urllib.request.urlopen(url) as response:
        return json.load(response)


def errors(schema, instance, registry):
    validator = Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
    return [
        f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}"
        for e in sorted(validator.iter_errors(instance), key=lambda e: list(e.path))
    ]


def main(paths):
    registry = Registry().with_resource(CORE, Resource.from_contents(fetch(CORE)))
    facet_schemas = {key: (fetch(url), name) for key, (url, name) in FACETS.items()}
    failed = False
    for path in paths:
        event = json.loads(Path(path).read_text())
        problems = errors({"$ref": f"{CORE}#/$defs/RunEvent"}, event, registry)
        facets = [("job", event["job"].get("facets", {}))] + [
            (f"{side}[{d['name']}]", d.get("facets", {}))
            for side in ("inputs", "outputs")
            for d in event.get(side, [])
        ]
        for owner, owned in facets:
            for key, value in owned.items():
                if key in facet_schemas:
                    schema, name = facet_schemas[key]
                    problems += [f"{owner}.{key}: {p}" for p in errors({**schema, "$ref": f"#/$defs/{name}"}, value, registry)]
        print(f"{path}: {'OK' if not problems else 'INVALID'}")
        for p in problems:
            print(f"  - {p}")
        failed |= bool(problems)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
