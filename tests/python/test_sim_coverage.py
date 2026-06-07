import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
STATUS_JSON = ROOT / "examples" / "status.json"
SIM_DIR = ROOT / "tests" / "sim"


class SimCoverageTest(unittest.TestCase):
    def test_ready_valid_current_gates_have_sim_testbenches(self) -> None:
        entries = json.loads(STATUS_JSON.read_text(encoding="utf-8"))["examples"]
        ready_valid_gates = [
            Path(entry["path"]).stem
            for entry in entries
            if entry["status"] in {"phase0_mvp_gate", "limited_current_gate"}
            and (
                "ready_valid" in entry["path"]
                or entry["path"] == "examples/rv_pipeline_two_stage_by_instance.rvl"
            )
        ]

        self.assertGreaterEqual(len(ready_valid_gates), 8)
        missing = [
            gate for gate in ready_valid_gates if not (SIM_DIR / f"{gate}_tb.sv").is_file()
        ]
        self.assertEqual(missing, [])

    def test_hierarchy_current_gates_have_sim_testbenches(self) -> None:
        required = {
            "two_module_counter_top",
            "rv_pipeline_two_stage_by_instance",
            "fifo_wrapper",
            "param_instance_override",
        }

        missing = [gate for gate in sorted(required) if not (SIM_DIR / f"{gate}_tb.sv").is_file()]
        self.assertEqual(missing, [])

    def test_arbiter_current_gate_representatives_have_sim_testbenches(self) -> None:
        required = {
            "fsm_priority_arbiter_2",
            "fsm_priority_arbiter_4",
            "fsm_priority_arbiter_8",
            "fsm_round_robin_arbiter_2",
        }

        missing = [gate for gate in sorted(required) if not (SIM_DIR / f"{gate}_tb.sv").is_file()]
        self.assertEqual(missing, [])

    def test_memory_current_gate_representatives_have_sim_testbenches(self) -> None:
        required = {
            "single_port_mem",
            "guarded_sync_memory",
            "sync_fifo",
            "param_fifo_depth",
            "fifo_wrapper",
            "fsm_memory",
            "fsm_memory_guarded",
            "memory_accumulator",
        }

        missing = [gate for gate in sorted(required) if not (SIM_DIR / f"{gate}_tb.sv").is_file()]
        self.assertEqual(missing, [])

    def test_core_sequential_and_comb_representatives_have_sim_testbenches(self) -> None:
        required = {
            "counter",
            "simple_adder",
            "fsm_minimal",
            "edge_detect",
            "pulse_stretch",
        }

        missing = [gate for gate in sorted(required) if not (SIM_DIR / f"{gate}_tb.sv").is_file()]
        self.assertEqual(missing, [])

    def test_control_flow_and_expression_representatives_have_sim_testbenches(self) -> None:
        required = {
            "seq_when_else",
            "seq_else_if",
            "nested_seq_when",
            "saturating_add",
            "single_port_read",
            "fsm_3state",
        }

        missing = [gate for gate in sorted(required) if not (SIM_DIR / f"{gate}_tb.sv").is_file()]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
