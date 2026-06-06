import unittest
from pathlib import Path

from scripts.render_example_status_tables import (
    filtered_entries,
    load_entries,
    render_table,
)


ROOT = Path(__file__).resolve().parents[2]


class RenderExampleStatusTablesTest(unittest.TestCase):
    def test_current_filter_matches_status_source_counts(self) -> None:
        entries = load_entries(ROOT / "examples" / "status.json")
        current = filtered_entries(entries, "current")
        advanced = filtered_entries(entries, "advanced")
        expected_current = sum(
            1
            for entry in entries
            if entry["status"] in {"phase0_mvp_gate", "limited_current_gate"}
        )
        expected_advanced = sum(
            1 for entry in entries if entry["status"] == "advanced_design_target"
        )

        self.assertEqual(len(current), expected_current)
        self.assertGreaterEqual(len(current), 33)
        self.assertEqual(len(advanced), expected_advanced)
        self.assertTrue(
            all(
                entry["status"] in {"phase0_mvp_gate", "limited_current_gate"}
                for entry in current
            )
        )
        self.assertEqual(
            {entry["path"] for entry in advanced},
            {"examples/memory_accumulator.rvl"},
        )

    def test_rendered_table_is_markdown_fragment(self) -> None:
        table = render_table(
            [
                {
                    "path": "examples/counter.rvl",
                    "status": "phase0_mvp_gate",
                    "validation_commands": ["check", "ast-json", "emit-sv"],
                    "notes": "Counter-class MVP path.",
                }
            ]
        )

        self.assertIn("| Example | Status | Validation | Notes |", table)
        self.assertIn(
            "| `examples/counter.rvl` | `phase0_mvp_gate` | check, ast-json, emit-sv | Counter-class MVP path. |",
            table,
        )


if __name__ == "__main__":
    unittest.main()
