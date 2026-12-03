import subprocess
import sys
import unittest
from pathlib import Path

import pl02
import prediloom
from pl02 import budget, constraints, cost, domain, joint
from pl03.protocol import load_protocol


ROOT = Path(__file__).resolve().parents[1]


class ApiAndExampleTests(unittest.TestCase):
    def test_top_level_exports_match_canonical_modules(self):
        self.assertIs(prediloom.Matrix, prediloom.model.Matrix)
        self.assertIs(prediloom.design, prediloom.search.design)
        self.assertIs(prediloom.adaptive, prediloom.search.adaptive)
        self.assertIs(prediloom.compatible, prediloom.uncertainty.compatible)
        self.assertIs(pl02.guarded_design, joint.guarded_design)
        self.assertIs(pl02.Meter, cost.Meter)
        self.assertIs(pl02.feasible, constraints.feasible)
        self.assertIs(pl02.forecast, budget.forecast)
        self.assertIs(pl02.filter_capabilities, domain.filter_capabilities)

    def test_frozen_locks_remain_valid(self):
        joint.read_lock()
        load_protocol()

    def test_minimal_identification_example_runs(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "examples/minimal_identification.py")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("PrediLoom Minimal Identification Example", result.stdout)
        self.assertIn("6/6 unique leaves", result.stdout)


if __name__ == "__main__":
    unittest.main()
