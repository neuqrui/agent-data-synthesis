#!/usr/bin/env python3
"""Tests for Harbor task discovery and sampling overrides."""

import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import infer
import pipeline


class DiscoverTasksTests(unittest.TestCase):
    def test_finds_run_dirs_and_a_single_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root / "pkg-a" / "harbor_task"
            (run / "environment").mkdir(parents=True)
            (run / "instruction.md").write_text("do the work\n", encoding="utf-8")
            (run / "task.toml").write_text('[task]\nid = "pkg-a-hash"\n', encoding="utf-8")
            lone = root / "standalone"
            lone.mkdir()
            (lone / "instruction.md").write_text("solo\n", encoding="utf-8")
            (lone / "task.toml").write_text('[task]\nid = "solo"\n', encoding="utf-8")
            (root / ".venv" / "harbor_task").mkdir(parents=True)

            found = infer.discover_tasks(root)
            self.assertEqual([path.name for path in found], ["harbor_task", "standalone"])
            self.assertEqual(infer.task_key(run), "pkg-a-hash")
            self.assertEqual(infer.discover_tasks(lone), [lone])


class SamplingOverrideTests(unittest.TestCase):
    def test_cli_overrides_keep_sibling_body_keys(self):
        base = {
            "limit": {"context": 100, "output": 32},
            "body": {"temperature": 0.7, "chat_template_kwargs": {"enable_thinking": True, "reasoning_effort": "medium"}},
        }
        merged = pipeline.merge_model_overrides(
            base,
            infer.sampling_overrides(max_tokens=8192, temperature=0.2, enable_thinking=False),
        )
        self.assertEqual(merged["limit"], {"context": 100, "output": 8192})
        self.assertEqual(merged["body"]["temperature"], 0.2)
        self.assertEqual(
            merged["body"]["chat_template_kwargs"],
            {"enable_thinking": False, "reasoning_effort": "medium"},
        )
        self.assertEqual(infer.sampling_overrides(max_tokens=None, temperature=None, enable_thinking=None), {})


if __name__ == "__main__":
    unittest.main()
