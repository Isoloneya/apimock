import json
import tempfile
import unittest
from pathlib import Path

from mockgen import generate, main, sample


def spec(paths, schemas=None):
    return {"openapi": "3.0.3", "paths": paths, "components": {"schemas": schemas or {}}}


class MockgenTest(unittest.TestCase):
    def test_example_file_builds_routes(self):
        source = Path(__file__).with_name("openapi.json")
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "mocks.json"
            main([str(source), "-o", str(output)])
            routes = json.loads(output.read_text(encoding="utf-8"))["routes"]
        self.assertEqual(
            [(r["method"], r["path"], r["status"]) for r in routes],
            [("GET", "/users/{user_id}", 200), ("DELETE", "/users/{user_id}", 204), ("POST", "/users", 201)],
        )
        self.assertEqual(routes[0]["body"]["email"], "user@example.com")
        self.assertNotIn("body", routes[1])

    def test_recursive_schema_stops(self):
        ref = {"$ref": "#/components/schemas/Node"}
        node = {"type": "object", "properties": {"children": {"type": "array", "items": ref}}}
        self.assertEqual(sample(spec({}, {"Node": node}), ref), {"children": []})

    def test_all_of_merges_objects(self):
        schema = {"allOf": [
            {"type": "object", "properties": {"a": {"type": "integer"}}},
            {"type": "object", "properties": {"b": {"type": "boolean"}}},
        ]}
        self.assertEqual(sample(spec({}), schema), {"a": 1, "b": True})

    def test_trailing_slash_matches_exactly(self):
        paths = {"/": {"get": {"responses": {"200": {"description": "ok"}}}}}
        self.assertEqual(generate(spec(paths))["routes"][0]["path"], "/{$}")

    def test_rejects_swagger_2(self):
        with self.assertRaises(ValueError):
            generate({"swagger": "2.0"})


if __name__ == "__main__":
    unittest.main()