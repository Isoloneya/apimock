import argparse
import json
import re
import sys
from pathlib import Path

METHODS = ("get", "post", "put", "patch", "delete", "head", "options")
FORMATS = {
    "date": "2026-01-01",
    "date-time": "2026-01-01T12:00:00Z",
    "email": "user@example.com",
    "uuid": "00000000-0000-4000-8000-000000000000",
    "uri": "https://example.com",
}
MAX_DEPTH = 12


def resolve(spec, node):
    seen = set()
    while isinstance(node, dict) and "$ref" in node:
        ref = node["$ref"]
        if not ref.startswith("#/"):
            raise ValueError(f"unsupported $ref: {ref}")
        if ref in seen:
            raise ValueError(f"circular $ref: {ref}")
        seen.add(ref)
        node = spec
        for part in ref[2:].split("/"):
            key = part.replace("~1", "/").replace("~0", "~")
            if key not in node:
                raise ValueError(f"missing $ref: {ref}")
            node = node[key]
    return node


def sample(spec, schema, refs=()):
    if "$ref" in schema:
        ref = schema["$ref"]
        if ref in refs:
            return None
        refs = (*refs, ref)
        schema = resolve(spec, schema)
    if len(refs) > MAX_DEPTH:
        return None
    for key in ("example", "const", "default"):
        if key in schema:
            return schema[key]
    if schema.get("examples"):
        return schema["examples"][0]
    if schema.get("enum"):
        return schema["enum"][0]
    if "allOf" in schema:
        merged = {}
        for part in schema["allOf"]:
            value = sample(spec, part, refs)
            if isinstance(value, dict):
                merged.update(value)
        merged.update(sample_object(spec, schema, refs))
        return merged
    for key in ("oneOf", "anyOf"):
        if schema.get(key):
            return sample(spec, schema[key][0], refs)

    kind = schema.get("type")
    if isinstance(kind, list):
        kind = next((item for item in kind if item != "null"), "null")
    if kind == "object" or "properties" in schema:
        return sample_object(spec, schema, refs)
    if kind == "array":
        item = sample(spec, schema.get("items", {}), refs)
        return [] if item is None else [item]
    if kind == "string":
        return FORMATS.get(schema.get("format"), "string")
    if kind in ("integer", "number"):
        return schema.get("minimum", 1)
    if kind == "boolean":
        return True
    return None


def sample_object(spec, schema, refs):
    return {
        name: sample(spec, value, refs)
        for name, value in schema.get("properties", {}).items()
    }


def pick_response(responses):
    codes = sorted(str(code) for code in responses)
    for code in codes:
        if re.fullmatch(r"2\d\d", code):
            return int(code), responses[code]
    for code in ("2XX", "default"):
        if code in responses:
            return 200, responses[code]
    return None


def response_body(spec, response):
    content = response.get("content", {})
    media = next((value for name, value in content.items() if "json" in name), None)
    if media is None:
        return False, None
    if "example" in media:
        return True, media["example"]
    for example in media.get("examples", {}).values():
        example = resolve(spec, example)
        if "value" in example:
            return True, example["value"]
    if "schema" in media:
        return True, sample(spec, media["schema"])
    return False, None


def go_path(path):
    path = re.sub(
        r"\{([^}]+)\}",
        lambda match: "{" + re.sub(r"\W", "_", match.group(1)) + "}",
        path,
    )
    return path + "{$}" if path.endswith("/") else path


def generate(spec):
    if not str(spec.get("openapi", "")).startswith("3."):
        raise ValueError("only OpenAPI 3 is supported")
    routes = []
    for path, item in spec.get("paths", {}).items():
        item = resolve(spec, item)
        for method in METHODS:
            if method not in item:
                continue
            picked = pick_response(item[method].get("responses", {}))
            if picked is None:
                print(f"skipped {method.upper()} {path}: no success response", file=sys.stderr)
                continue
            status, response = picked
            route = {"method": method.upper(), "path": go_path(path), "status": status}
            found, body = response_body(spec, resolve(spec, response))
            if found and status != 204:
                route["body"] = body
            routes.append(route)
    return {"routes": routes}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate apimock config from OpenAPI 3")
    parser.add_argument("spec", type=Path)
    parser.add_argument("-o", "--output", type=Path, default=Path("config/mocks.json"))
    args = parser.parse_args(argv)
    try:
        config = generate(json.loads(args.spec.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(config['routes'])} routes written to {args.output}")


if __name__ == "__main__":
    main()