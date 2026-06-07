import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "SCHEMA_REGISTRY.json"


class SchemaRegistryTest(unittest.TestCase):
    def load_registry(self) -> dict:
        return json.loads(REGISTRY.read_text(encoding="utf-8"))

    def test_registry_has_required_public_contracts(self) -> None:
        payload = self.load_registry()
        self.assertEqual(payload["schema"], "ravel.schema_registry.v1")
        names = {entry["name"] for entry in payload["schemas"]}

        self.assertIn("examples/status.json", names)
        self.assertIn("grammar/ravel_core.ebnf", names)
        self.assertIn("diagnostics JSON", names)
        self.assertIn("benchmark result JSONL v1", names)
        self.assertIn("benchmark result JSONL v2", names)
        self.assertIn("benchmark suites", names)
        self.assertIn("benchmark ablations", names)
        self.assertIn("benchmark baselines", names)

    def test_registry_owners_exist_and_versions_are_namespaced(self) -> None:
        payload = self.load_registry()
        versions: set[str] = set()
        for entry in payload["schemas"]:
            with self.subTest(entry=entry["name"]):
                self.assertTrue((ROOT / entry["owner"]).exists(), entry["owner"])
                self.assertRegex(entry["version"], r"^ravel\.[a-z0-9_.]+\.v[0-9]+$")
                self.assertNotIn(entry["version"], versions)
                versions.add(entry["version"])
                self.assertTrue(entry["compatibility"].strip())
                self.assertTrue(entry["validation"].strip())

    def test_registry_matches_live_schema_fields(self) -> None:
        payload = self.load_registry()
        by_name = {entry["name"]: entry for entry in payload["schemas"]}

        status = json.loads((ROOT / "examples" / "status.json").read_text(encoding="utf-8"))
        self.assertEqual(status["schema"], by_name["examples/status.json"]["version"])

        suites = json.loads((ROOT / "benchmarks" / "suites.json").read_text(encoding="utf-8"))
        self.assertEqual(suites["schema"], by_name["benchmark suites"]["version"])

        ablations = json.loads((ROOT / "benchmarks" / "ablations.json").read_text(encoding="utf-8"))
        self.assertEqual(ablations["schema"], by_name["benchmark ablations"]["version"])

        baselines = json.loads((ROOT / "benchmarks" / "baselines.json").read_text(encoding="utf-8"))
        self.assertEqual(baselines["schema"], by_name["benchmark baselines"]["version"])


if __name__ == "__main__":
    unittest.main()
