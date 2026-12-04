#!/usr/bin/env python3
"""Unit tests for Hybrid Verifier, rubric discrepancy checks, and teacher config."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import checker
import office_verifier as ov
import pipeline


class OfficeVerifierTests(unittest.TestCase):
    def test_csv_and_text_assertions_with_anti_free_credit(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "extract.csv").write_text(
                "month,region,orders,on_time,excess_lates,on_time_flag\n"
                "2025-07,Central,1138,1033,65.2,BREACH\n"
                "2025-08,North,992,957,0.3,BREACH\n"
                "2025-12,North,1068,1031,-0.4,ok\n",
                encoding="utf-8",
            )
            (d / "report.md").write_text(
                "# Scope\nFY2025 review.\n"
                "# Method\nStrict less-than.\n"
                "# Findings\nCentral July had 105 late orders (90.77%, +65.2 excess).\n"
                "North August (+0.3) flagged, December (-0.4) passed.\n",
                encoding="utf-8",
            )
            spec = {
                "version": 1,
                "hybrid_weights": {"programmatic": 0.7, "rubric": 0.3},
                "assertions": [
                    {"id": "f1", "type": "file_exists", "path": "extract.csv", "weight": 1},
                    {"id": "s1", "type": "table_shape", "file": "extract.csv", "exact_rows": 3,
                     "required_columns": ["month", "region", "excess_lates", "on_time_flag"], "weight": 2},
                    {"id": "r1", "type": "table_row_matches", "file": "extract.csv",
                     "where": {"month": "2025-07", "region": "Central"},
                     "expected": {"excess_lates": 65.2, "on_time_flag": "BREACH"}, "weight": 3},
                    {"id": "agg1", "type": "table_column_aggregate", "file": "extract.csv",
                     "op": "count_where", "where": {"on_time_flag": "BREACH"}, "expected": 2, "weight": 2},
                    {"id": "m1", "type": "doc_contains_metric", "file": "report.md",
                     "value": "90.77%", "abs_tol": 0.01, "near_keywords": ["central", "july"], "weight": 2},
                    {"id": "sec1", "type": "doc_sections_in_order", "file": "report.md",
                     "sections": ["Scope", "Method", "Findings"], "weight": 1},
                    {"id": "x1", "type": "cross_file_reconciles", "doc_file": "report.md",
                     "table_file": "extract.csv", "where": {"month": "2025-07", "region": "Central"},
                     "column": "excess_lates", "near_keywords": ["central"], "weight": 2},
                    {"id": "neg1", "type": "doc_not_contains", "file": "report.md",
                     "patterns": ["$", "Q1-2026"], "weight": 3},
                    {"id": "neg2", "type": "table_column_absent", "file": "extract.csv",
                     "patterns": ["return_flag", "return_breach"], "weight": 2},
                ],
            }
            res = ov.verify_deliveries(spec, d)
            self.assertTrue(res["all_passed"], res)
            self.assertEqual(res["partial_credit"], 1.0)

            # Empty directory must score 0.0 despite negative assertions holding vacuously
            with tempfile.TemporaryDirectory() as empty:
                empty_res = ov.verify_deliveries(spec, Path(empty))
                self.assertEqual(empty_res["partial_credit"], 0.0)
                self.assertFalse(empty_res["all_passed"])

            # Injecting a forbidden '$' must trigger penalty and fail all_passed
            (d / "report.md").write_text((d / "report.md").read_text() + "\nPenalty: $5,000.\n", encoding="utf-8")
            pen_res = ov.verify_deliveries(spec, d)
            self.assertFalse(pen_res["all_passed"])
            self.assertLess(pen_res["partial_credit"], 1.0)
            self.assertEqual(pen_res["negative_penalty"], 3.0)

    def test_rubric_discrepancies_catches_prose_and_bullet_rubrics(self):
        prose_rubric = """# Rubric
Total positive = 10, plus penalties.

## A. First (5 pts)
A1. Item one (2).
A2. Item two (2).

## B. Second (6 pts)
B1. Item three (3).
B2. Item four (4).

## Penalties
P1. (-4) Bad thing.
"""
        issues = checker._rubric_discrepancies(prose_rubric)
        self.assertEqual(len(issues), 3, issues)  # A: 5 vs 4, B: 6 vs 7, Total: 10 vs 11

        bullet_rubric = """# Rubric
Total: 10 points, with penalties.

## A. Checks
- A1 (3) Something
- A2 (5) Another
"""
        issues2 = checker._rubric_discrepancies(bullet_rubric)
        self.assertEqual(len(issues2), 1, issues2)
        self.assertIn("10", issues2[0])
        self.assertIn("8", issues2[0])

    def test_teacher_config_qwen38_thinking_and_limits(self):
        base = pipeline.teacher_model_config("Qwen3.8-27B")
        s1 = pipeline.teacher_model_config("Qwen3.8-27B", "stage1")
        s2 = pipeline.teacher_model_config("Qwen3.8-27B", "stage2")
        chk = pipeline.teacher_model_config("Qwen3.8-27B", "checker")
        self.assertTrue(base["body"]["chat_template_kwargs"]["enable_thinking"])
        self.assertEqual(base["body"]["chat_template_kwargs"]["reasoning_effort"], "medium")
        self.assertEqual(base["body"]["temperature"], 0.7)
        self.assertEqual(base["limit"]["output"], 32768)
        self.assertTrue(s1["body"]["chat_template_kwargs"]["enable_thinking"])
        self.assertEqual(s1["body"]["chat_template_kwargs"]["reasoning_effort"], "medium")
        self.assertEqual(s1["body"]["temperature"], 0.7)
        self.assertEqual(s1["limit"]["output"], 32768)
        self.assertTrue(s2["body"]["chat_template_kwargs"]["enable_thinking"])
        self.assertEqual(s2["body"]["chat_template_kwargs"]["reasoning_effort"], "medium")
        self.assertEqual(s2["body"]["temperature"], 0.7)
        self.assertEqual(s2["limit"]["output"], 49152)
        self.assertTrue(chk["body"]["chat_template_kwargs"]["enable_thinking"])
        self.assertEqual(chk["body"]["chat_template_kwargs"]["reasoning_effort"], "low")
        self.assertEqual(chk["body"]["temperature"], 0.7)
        self.assertEqual(chk["limit"]["output"], 16384)

    def test_stage2_checker_repair_prompt_collects_static_and_agent_blockers(self):
        report = {
            "status": "blocked",
            "static_findings": [
                {
                    "area": "scoring",
                    "severity": "blocking",
                    "evidence": "rubric.md: Total states 100 but items sum to 97",
                    "change": "Fix rubric section totals to sum to 100.",
                },
                {
                    "area": "delivery",
                    "severity": "warning",
                    "evidence": "minor style note",
                    "change": "ignore warning",
                },
            ],
            "agent_review": {
                "coverage": {},
                "findings": [
                    {
                        "area": "leakage",
                        "severity": "blocking",
                        "evidence": "prompt.md line 14 gives away total breach count = 9",
                        "change": "Remove the computed count 9 from prompt.md.",
                    },
                    {
                        "area": "delivery",
                        "severity": "warning",
                        "evidence": "non-blocking wording nit",
                        "change": "optional",
                    },
                ],
            },
        }
        prompt = pipeline.stage2_checker_repair_prompt(report)
        self.assertIn("[scoring]", prompt)
        self.assertIn("Total states 100", prompt)
        self.assertIn("[leakage]", prompt)
        self.assertIn("breach count = 9", prompt)
        self.assertNotIn("ignore warning", prompt)
        self.assertNotIn("non-blocking wording nit", prompt)

        # Static-only leakage block (agent_review is None) must also work cleanly
        static_only = {
            "status": "blocked",
            "static_findings": [
                {
                    "area": "leakage",
                    "severity": "blocking",
                    "evidence": "symlink in reference_files/bad.csv",
                    "change": "Replace symlink with regular file.",
                }
            ],
            "agent_review": None,
        }
        prompt2 = pipeline.stage2_checker_repair_prompt(static_only)
        self.assertIn("[leakage]", prompt2)
        self.assertIn("Replace symlink", prompt2)


if __name__ == "__main__":
    unittest.main()
