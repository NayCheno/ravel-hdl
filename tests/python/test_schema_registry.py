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
        self.assertIn("ast-json compile unit", names)
        self.assertIn("typed-ast-json summary", names)
        self.assertIn("typed-ast-json compile unit summary", names)
        self.assertIn("trace map", names)
        self.assertIn("sv trace sidecar", names)
        self.assertIn("parser v1 block tree", names)
        self.assertIn("benchmark result JSONL v1", names)
        self.assertIn("benchmark result JSONL v2", names)
        self.assertIn("benchmark suites", names)
        self.assertIn("benchmark ablations", names)
        self.assertIn("benchmark baselines", names)
        self.assertIn("trace localization registry", names)
        self.assertIn("human review study registry", names)
        self.assertIn("release artifact manifest", names)
        self.assertIn("paper tables summary", names)
        self.assertIn("paper figures summary", names)
        self.assertIn("benchmark artifacts manifest", names)
        self.assertIn("evidence summary", names)
        self.assertIn("simulation smoke summary", names)
        self.assertIn("behavior evidence summary", names)
        self.assertIn("protocol evidence summary", names)
        self.assertIn("protocol mutant fixture", names)
        self.assertIn("protocol monitor case", names)
        self.assertIn("formal smoke summary", names)
        self.assertIn("formal Yosys smoke summary", names)
        self.assertIn("formal Yosys mutant fixture", names)
        self.assertIn("formal Yosys mutant result row", names)
        self.assertIn("formal Yosys mutant summary", names)
        self.assertIn("fifo bounded formal summary", names)
        self.assertIn("arbiter bounded formal summary", names)
        self.assertIn("protocol fsm bounded formal summary", names)
        self.assertIn("synthesis QoR smoke summary", names)
        self.assertIn("circt mlir smoke summary", names)
        self.assertIn("trace localization summary", names)
        self.assertIn("trace repair ablation result row", names)
        self.assertIn("trace repair ablation summary", names)
        self.assertIn("trace repair ablation pilot summary", names)
        self.assertIn("trace repair scale registry summary", names)
        self.assertIn("human review summary", names)
        self.assertIn("benchmark experiment plan", names)
        self.assertIn("semantic closure result row", names)
        self.assertIn("semantic closure summary", names)
        self.assertIn("CCF-A readiness report", names)
        self.assertIn("live benchmark campaign manifest", names)
        self.assertIn("paired live benchmark summary", names)
        self.assertIn("live benchmark multimodel result row", names)
        self.assertIn("live benchmark multimodel summary", names)
        self.assertIn("live benchmark coverage result row", names)
        self.assertIn("live benchmark coverage summary", names)
        self.assertIn("live failure taxonomy result row", names)
        self.assertIn("live failure taxonomy summary", names)
        self.assertIn("pi provider client response row", names)
        self.assertIn("pi provider client summary", names)
        self.assertIn("repair replay result", names)
        self.assertIn("repair evaluation summary", names)
        self.assertIn("repair live result", names)
        self.assertIn("live repair artifact row", names)
        self.assertIn("live repair artifact summary", names)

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

        trace_registry = json.loads(
            (ROOT / "benchmarks" / "trace_localization.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            trace_registry["schema"], by_name["trace localization registry"]["version"]
        )

        human_review = json.loads(
            (ROOT / "benchmarks" / "human_review_study.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            human_review["schema"], by_name["human review study registry"]["version"]
        )

        evidence_summary = json.loads(
            (ROOT / "build" / "evidence" / "summary.json").read_text(encoding="utf-8")
        )
        self.assertEqual(evidence_summary["schema"], by_name["evidence summary"]["version"])

        protocol_summary = json.loads(
            (ROOT / "build" / "evidence" / "protocol_summary.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            protocol_summary["schema"], by_name["protocol evidence summary"]["version"]
        )

        behavior_summary = json.loads(
            (ROOT / "build" / "evidence" / "behavior_evidence_summary.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            behavior_summary["schema"], by_name["behavior evidence summary"]["version"]
        )

        formal_summary = json.loads(
            (ROOT / "build" / "evidence" / "formal_summary.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            formal_summary["schema"], by_name["formal smoke summary"]["version"]
        )


if __name__ == "__main__":
    unittest.main()
