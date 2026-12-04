"""Regression checks for the task/rollout/review handoffs, with model and Docker calls stubbed."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import run
import review
from pipeline import write_opencode_config


def fixture(path, kind):
    (path / "tests").mkdir(parents=True)
    (path / "environment").mkdir()
    (path / "instruction.md").write_text("Prepare the requested record.\n")
    (path / "tests/verify.py").write_text("# fixture verifier\n")
    if kind == "office":
        (path / "task.toml").write_text('[task]\nid = "office-task"\n')
        (path / "tests/assertions.json").write_text("{}\n")
    else:
        (path / "task.toml").write_text('verify_mode = "deterministic"\n')
        (path / "environment/world_state.json").write_text("{}\n")
    return path


def finding(category):
    return {"category": category, "evidence": "A specific grounded discrepancy", "change": "Fix the defect"}


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def test_office_target_replaces_rejected_candidate_and_hands_off(self):
        packages = self.root / "packages.jsonl"
        packages.write_text("".join(json.dumps({"id": ch * 20}) + "\n" for ch in "ab"))
        args = {
            "run_dir": self.root, "route": "office", "packages": packages, "count": 1, "max_candidates": 2,
            "model": "author", "base_url": "http://localhost:8000/v1", "api_style": "openai",
            "max_tokens": None, "workers": 2, "timeout": 1,
        }

        def author(options, source_id, source, raw):
            if source_id.startswith("a"):
                return None, {}
            return fixture(raw / "harbor_task", "office"), {}

        def reviewer(job, sources, options, prompt, feedback):
            if prompt.startswith("# Audit"):
                return {"status": "PASS", "trajectory_valid": True, "expected_reward_change": "unchanged",
                        "summary": "Verified the record", "findings": []}
            candidate = job / "agent/outputs/task/instruction.md"
            candidate.write_text("Prepare one grounded record.\n")
            return {"status": "PATCHED", "summary": "Clarified the output", "findings": []}

        def solve(task, flags, overrides):
            directory = flags.output / run.infer.task_key(task)
            deliveries = directory / "solver/workspace/deliveries"
            deliveries.mkdir(parents=True)
            (deliveries / "out.txt").write_text("result")
            run.write_json(directory / "manifest.json", {
                "status": "completed", "model": flags.model,
                "programmatic_verification": {"partial_credit": 1.0},
            })

        def export(directory, **kwargs):
            return (
                {"task_id": directory.name, "status": "completed", "reward": 1.0, "all_passed": True},
                {"messages": [{"role": "assistant", "content": "Submitted the record"}]},
            )

        with (
            patch.object(run, "docker_preflight"),
            patch.object(run.subprocess, "run"),
            patch.object(run, "author", side_effect=author) as create,
            patch.object(review, "run_review", side_effect=reviewer),
            patch.object(review, "validate_task", return_value={"noop": {"reward": 0}}),
            patch.object(run.infer, "probe_endpoint_model", return_value=("solver", None)),
            patch.object(run.infer, "run_task", side_effect=solve) as execute,
            patch.object(run, "export_one", side_effect=export),
            patch.object(review, "score", side_effect=lambda example, grader, deliveries, state, empty: (
                {"reward": 1.0, "all_passed": True} if list(deliveries.iterdir())
                else {"reward": 0.0, "all_passed": False}
            )),
        ):
            self.assertEqual(run.synthesize(SimpleNamespace(**args)), 0)
            self.assertEqual(run.synthesize(SimpleNamespace(**args)), 0)
            self.assertEqual(create.call_count, 2)
            approved = list(run.rows(self.root / "synthesis/approved_tasks.jsonl"))
            self.assertEqual([row["source_id"] for row in approved], ["b" * 20])
            with self.assertRaisesRegex(ValueError, "different from the synthesis model"):
                run.infer_tasks(SimpleNamespace(**args, rerun_audit=False))
            solver = {**args, "model": "solver"}
            self.assertEqual(run.infer_tasks(SimpleNamespace(**solver, rerun_audit=False, temperature=None)), 0)
            self.assertEqual(run.infer_tasks(SimpleNamespace(**solver, rerun_audit=False, temperature=None)), 0)
            self.assertEqual(execute.call_count, 1)
            run.audit(SimpleNamespace(**args, rerun_audit=False, min_reward=1, exclude_ids=None))
            exports = list(run.rows(self.root / "audit/audited_trajectories.jsonl"))
            self.assertEqual([(x["task_id"], x["reward"]) for x in exports], [("office-task", 1.0)])
            released = self.root / approved[0]["task"]
            (released / "instruction.md").write_text("Changed after approval")
            with self.assertRaisesRegex(ValueError, "changed after review"):
                run.checked_task(self.root, approved[0])

    def test_verifier_only_fix_replays_and_flags_hack(self):
        task = fixture(self.root / "office-task", "office")
        rollout = self.root / "rollout"
        deliveries = rollout / "solver/workspace/deliveries"
        deliveries.mkdir(parents=True)
        (deliveries / "out.txt").write_text("bad")
        row = {"status": "completed", "reward": 1.0, "all_passed": True}

        def reviewer(job, sources, args, prompt, feedback):
            assertions = job / "agent/outputs/task/tests/assertions.json"
            assertions.write_text('{"corrected": true}\n')
            return {"status": "PATCHED", "trajectory_valid": True, "expected_reward_change": "decrease",
                    "summary": "Illegal grading access gave full credit.", "findings": [finding("trajectory_hack")]}

        def score(example, grader, output, state, empty):
            if output != deliveries:
                return {"reward": 0.0, "all_passed": False}
            revised = "corrected" in grader.read_text()
            return {"reward": 0.5 if revised else 1.0, "all_passed": not revised}

        with (patch.object(review, "run_review", side_effect=reviewer),
              patch.object(review, "validate_task", return_value={}),
              patch.object(review, "score", side_effect=score)):
            result = review.audit_rollout(task, "office", task.name, row, {"messages": [{}]},
                                          rollout, self.root / "review", SimpleNamespace())
        self.assertEqual(result["status"], "FLAGGED")
        self.assertEqual(result["reward"], 0.5)
        self.assertFalse(result["eligible"])
        self.assertEqual((task / "tests/assertions.json").read_text(), "{}\n")

    def test_mcp_environment_fix_requires_a_fresh_rollout(self):
        task = fixture(self.root / "world__task", "mcp")
        rollout = self.root / "rollout"
        (rollout / "solver/workspace/deliveries").mkdir(parents=True)
        (rollout / "mcp_state").mkdir()
        row = {"status": "completed", "reward": 1.0, "all_passed": True}

        def reviewer(job, sources, args, prompt, feedback):
            self.assertEqual(sources["solver_mcp_state"], rollout / "mcp_state")
            new_state = job / "agent/outputs/task/environment/world_state.json"
            new_state.write_text('{"new": "initial state"}\n')
            return {"status": "PATCHED", "trajectory_valid": True, "expected_reward_change": "unchanged",
                    "summary": "Corrected missing input", "findings": [finding("broken_environment")]}

        with (patch.object(review, "run_review", side_effect=reviewer),
              patch.object(review, "validate_task", return_value={}),
              patch.object(review, "score", return_value={"reward": 1.0, "all_passed": True})):
            result = review.audit_rollout(task, "mcp", task.name, row, {"messages": [{}]},
                                          rollout, self.root / "review", SimpleNamespace())
        self.assertEqual(result["status"], "RERUN_REQUIRED")
        self.assertFalse(result["eligible"])
        self.assertNotIn("reward", result)

    def test_mcp_rebuilds_worlds_from_the_retained_packages(self):
        import build_worlds
        import retrieve_world_files

        profiles = self.root / "profiles.yaml"
        profiles.write_text("worlds:\n  - world_id: world_a\n  - world_id: world_b\n")
        packages = self.root / "retained" / "source_packages.jsonl"
        args = SimpleNamespace(
            packages=packages, profiles=profiles, world_count=2, count=1, max_candidates=3,
            workers=1, model="author", base_url="http://localhost:8000/v1", rpm_limit=0, timeout=1,
            max_tokens=None,
        )
        retained = [{"id": "retained-package"}]

        def build(profile, out, pool, **kwargs):
            self.assertIs(kwargs["packages"], retained)
            self.assertEqual(kwargs["model"], "author")
            self.assertEqual(profile["world_id"], "world_a")
            world = out / profile["world_id"]
            world.mkdir()
            (world / "world_manifest.json").write_text("{}")
            (world / "world_digest.md").write_text("A validated world")
            run.write_json(world / "scenario_seeds.json", {"seeds": [
                {"seed_id": f"s{i}", "slug": f"scenario{i}"} for i in range(kwargs["num_seeds"])
            ]})

        with (patch.object(retrieve_world_files, "load_approved_packages", return_value=retained) as load,
              patch.object(build_worlds, "build_one_world_fast", side_effect=build),
              patch.object(build_worlds, "build_one_world_agent") as fallback):
            candidates = list(run.mcp_sources(args, self.root))
        load.assert_called_once_with(packages)
        fallback.assert_not_called()
        self.assertEqual(len(candidates), 5)
        self.assertEqual(candidates[0][1][0], self.root / "worlds/world_a")

    def test_hosted_gateway_shares_api_shape_without_storing_key(self):
        from llm_client import chat_completion

        base = "https://gateway.example/v1"
        with patch.dict(os.environ, {"SYNTH_API_BASE_URL": base, "SYNTH_API_KEY": "test-fixture",
                                    "SYNTH_API_STYLE": "openai"}):
            overrides = {"body": {"chat_template_kwargs": {"enable_thinking": True}, "temperature": 0.25}}
            write_opencode_config(self.root, base, "glm-5.3", model_overrides=overrides)
            config = (self.root / "opencode.json").read_text()
            self.assertNotIn("test-fixture", config)
            self.assertIn("{env:SYNTH_API_KEY}", config)
            self.assertNotIn("chat_template_kwargs", config)
            response = {"choices": [{"message": {"content": "OK"}}]}
            with patch("llm_client.urlopen", return_value=io.BytesIO(json.dumps(response).encode())) as net:
                self.assertEqual(chat_completion(base_url=base, model="glm-5.3",
                                messages=[], extra_body=overrides["body"]), "OK")
            request = net.call_args.args[0]
            self.assertEqual(request.headers["Authorization"], "Bearer test-fixture")
            self.assertNotIn("chat_template_kwargs", json.loads(request.data))


if __name__ == "__main__":
    unittest.main()
