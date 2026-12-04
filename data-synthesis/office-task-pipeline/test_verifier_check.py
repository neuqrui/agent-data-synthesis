import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verifier_check as audit


class ScoreReplayTests(unittest.TestCase):
    def test_office_pretty_json_reports_partial_credit_on_exit_one(self):
        with tempfile.TemporaryDirectory() as directory:
            task = Path(directory)
            (task / "tests").mkdir()
            grader = task / "tests/assertions.json"
            grader.write_text("{}")
            example = audit.Example("example", task, task, 0.5)
            stdout = json.dumps({"partial_credit": 0.5, "all_passed": False}, indent=2)
            process = subprocess.CompletedProcess([], 1, stdout, "")
            with patch.object(audit.subprocess, "run", return_value=process) as run:
                score = audit.score(example, grader, task, None, task)
            self.assertEqual(score, {"reward": 0.5, "all_passed": False})
            invocation = run.call_args.args[0]
            self.assertIn("--read-only", invocation)
            self.assertEqual(invocation[invocation.index("--network") + 1], "none")

    def test_reject_nonzero_noop_and_nondiscriminating_counterexample(self):
        teacher = {"reward": 1.0, "all_passed": True}
        before = {"teacher": teacher}
        cases = {"teacher": teacher, "noop": {"reward": 0.5}, "counterexample": {"reward": 0.0}}
        self.assertIn("nonzero", audit.gate_problem(before, cases, 0.8))
        cases["noop"]["reward"] = 0.0
        cases["counterexample"]["reward"] = 1.0
        self.assertIn("same score", audit.gate_problem(before, cases, 0.8))
        cases["counterexample"]["reward"] = 0.5
        self.assertIsNone(audit.gate_problem(before, cases, 0.8))

    def test_counterexample_has_to_preserve_other_files(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            positive, negative = parent / "p", parent / "n"
            for path in (positive, negative):
                path.mkdir()
                (path / "untouched.txt").write_text("same")
            (positive / "memo.txt").write_text("correct")
            (negative / "memo.txt").write_text("wrong")
            self.assertEqual(audit.mutated_file(positive, negative), "memo.txt")
            (negative / "untouched.txt").unlink()
            with self.assertRaisesRegex(ValueError, "preserve the file inventory"):
                audit.mutated_file(positive, negative)


if __name__ == "__main__":
    unittest.main()
