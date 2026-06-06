import unittest
from pathlib import Path

from scripts import fifo_depth_evidence


ROOT = Path(__file__).resolve().parents[2]


class FifoDepthEvidenceTest(unittest.TestCase):
    def test_variants_cover_d2_depths(self) -> None:
        self.assertEqual(
            {variant.depth for variant in fifo_depth_evidence.VARIANTS},
            {2, 4, 16},
        )
        self.assertEqual(
            {variant.name for variant in fifo_depth_evidence.VARIANTS},
            {"fifo_depth_2", "fifo_depth_4", "fifo_depth_16"},
        )

    def test_rendered_sources_share_parameterized_shape(self) -> None:
        sources = [
            fifo_depth_evidence.render_fifo_source(variant)
            for variant in fifo_depth_evidence.VARIANTS
        ]

        for variant, source in zip(fifo_depth_evidence.VARIANTS, sources):
            self.assertIn(f"module {variant.module} {{", source)
            self.assertIn(f"param BASE_DEPTH: u32 = {variant.depth};", source)
            self.assertIn("param DEPTH: u32 = BASE_DEPTH;", source)
            self.assertIn("param ADDR_W: u32 = log2ceil(DEPTH);", source)
            self.assertIn("param COUNT_W: u32 = ADDR_W + 1;", source)
            self.assertIn("sync_mem<uDATA_W, depth=DEPTH", source)
            self.assertIn("count := count + (in.fire ? 1 : 0) - (out.fire ? 1 : 0);", source)

        normalized = [
            source
            .replace("FifoDepth2", "FifoDepthX")
            .replace("FifoDepth4", "FifoDepthX")
            .replace("FifoDepth16", "FifoDepthX")
            .replace("BASE_DEPTH: u32 = 2", "BASE_DEPTH: u32 = X")
            .replace("BASE_DEPTH: u32 = 4", "BASE_DEPTH: u32 = X")
            .replace("BASE_DEPTH: u32 = 16", "BASE_DEPTH: u32 = X")
            for source in sources
        ]
        self.assertEqual(len(set(normalized)), 1)

    def test_randomized_testbench_is_macro_driven(self) -> None:
        testbench = (ROOT / "tests" / "sim" / "fifo_randomized_tb.sv").read_text(
            encoding="utf-8"
        )

        self.assertIn("localparam integer DEPTH = `FIFO_DEPTH;", testbench)
        self.assertIn("`FIFO_MODULE dut(.*);", testbench)
        self.assertIn("PASS: %s", testbench)
        self.assertIn("randomized push/pop stream preserved order", testbench)


if __name__ == "__main__":
    unittest.main()
