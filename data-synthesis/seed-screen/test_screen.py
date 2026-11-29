"""Regression checks for evidence attribution, correction and group selection."""

from copy import deepcopy
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from agents import (QUALITY_WEIGHTS, LocalModel, Templates, classify, package, validate_classification,
                    validate_package, validate_profile)
from evidence import atomic_json
from screen import (append_attempt, attempt_totals, build_candidates, build_source_candidates, classify_files,
                    logical_variant, make_packages, read_rows)


TEMPLATE = "task_types/a1_audit_sampling.md"
ANCHOR = "a" * 64
SUPPORT = "b" * 64
TEXT = "The validation sheet contains 42 sampled procurement transactions."


def card(digest=ANCHOR, text=TEXT):
    return {"id": digest, "display_name": "example.csv", "domain": "procurement", "ext": "csv",
            "publisher": "publisher", "family": "publication", "groups": ["group"],
            "sources": [{"publisher": "publisher", "role": "data", "published_at": None,
                         "file_path": f"{digest}.csv", "raw_url": f"https://example.com/{digest}.csv"}],
            "blocks": [{"id": "E1", "location": "row sample", "text": text}],
            "extraction_problem": None, "integrity": "ok", "body_chars": len(text)}


def citation(text=TEXT):
    return [{"block": "E1", "quote": text}]


def proposal():
    return {"status": "primary", "reason": "substantive_reference", "work_domain": "Procurement", "annotation": "Procurement rows",
            "citations": citation(), "assignments": [{"template_id": TEMPLATE,
            "rationale": "Procurement transactions provide the audit population.", "citations": citation()}]}


class ScriptedModel:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.messages = []

    def session(self, system):
        return nullcontext(self)

    def generate(self, messages, metrics):
        self.messages.append(deepcopy(messages))
        metrics.append({"seconds": 0, "input_tokens": 0, "output_tokens": 0})
        return next(self.outputs)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.templates = Templates()

    def test_remote_endpoint_and_user_info_fail(self):
        for url in ("https://example.com/v1", "http://127.0.0.1@example.com/v1",
                    "http://localhost/v1?url=https://example.com"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                LocalModel(url, "Qwen3.5-27B")

    def test_taxonomy_has_real_requirement_sections(self):
        self.assertEqual(len(self.templates.rows), 57)
        self.assertIn("Reference File Requirements", self.templates.fetch([TEMPLATE])[TEMPLATE]["requirements"])

    def test_false_quote_blocks_assignment(self):
        row = proposal()
        row["assignments"][0]["citations"] = citation("The file was signed by the minister")
        with self.assertRaisesRegex(ValueError, "quote must be exact"):
            validate_classification(card(), self.templates, row)

    def test_tool_review_and_corrected_proposal_use_different_conversations(self):
        model = ScriptedModel([
            {"tool": "inspect", "blocks": ["E1", "unknown"], "templates": [TEMPLATE]},
            proposal(),
            {"verdict": "revise", "issues": ["Verify that the rows are transaction level."], "citations": citation()},
            proposal(),
            {"verdict": "pass", "issues": [], "citations": citation()},
        ])
        actual = classify(model, self.templates, card())
        self.assertEqual(actual["check_status"], "passed")
        self.assertEqual(len(actual["audit"]), 2)
        self.assertEqual(actual["audit"][0]["proposal_trace"][0]["returned"]["evidence_blocks"], ["E1"])
        self.assertEqual(len(model.messages[2]), 2)
        self.assertIn("Verify that", model.messages[3][1]["content"])

    def test_checker_receives_cited_blocks_outside_initial_excerpt(self):
        source = card()
        source["blocks"].extend({"id": f"E{i}", "location": f"row {i}", "text": f"Recorded evidence in row {i}."}
                                for i in range(2, 10))
        classification = proposal()
        classification["assignments"][0]["citations"] = [{"block": "E5"}]
        verifier = {"verdict": "pass", "issues": [], "citations": []}
        model = ScriptedModel([classification, verifier])
        actual = classify(model, self.templates, source)
        self.assertEqual(actual["check_status"], "passed")
        submitted = actual["assignments"][0]["citations"][0]
        self.assertEqual(submitted["quote"], "Recorded evidence in row 5.")
        self.assertEqual(submitted["scope"], "block")
        self.assertIn('"cited_evidence":', model.messages[1][1]["content"])
        self.assertIn("Recorded evidence in row 5.", model.messages[1][1]["content"])

    def test_unsupported_primary_can_be_repaired_into_grounded_support(self):
        support = {"role": "context", "contribution": "States the methodology used to collect these data.",
                   "pairs_with": "A workbook from the same reporting period.", "citations": citation()}
        auxiliary = {**proposal(), "status": "auxiliary", "reason": "reference_or_template",
                     "assignments": [], "support": support}
        model = ScriptedModel([
            {**proposal(), "support": support},
            {"verdict": "revise", "issues": ["The audit assignment lacks population data; preserve the methodology."],
             "citations": []},
            auxiliary,
            {"verdict": "pass", "issues": [], "citations": []},
        ])
        result = classify(model, self.templates, card())
        self.assertEqual(result["status"], "auxiliary")
        self.assertEqual(result["assignments"], [])
        self.assertEqual(result["support"], support)
        self.assertEqual(result["check_status"], "passed")

    def test_rejection_cannot_call_single_file_viable(self):
        row = {"status": "rejected", "use": "Review the workbook.", "standalone_viable": True,
               "blocking_requirement": "No extra attachment", "files": []}
        with self.assertRaisesRegex(ValueError, "approve a viable standalone anchor"):
            validate_package({}, {}, row)

    def test_profile_keeps_only_link_values_found_in_the_source(self):
        row = {"scores": dict.fromkeys(QUALITY_WEIGHTS, 3), "topics": ["procurement"],
               "sector": "Government", "occupation": "Auditor",
               "identifiers": [{"value": "PROC-204", "block": "E1"}, {"value": "FAKE-100", "block": "E1"}],
               "entities": [], "evidence": [{"block": "E1"}]}
        validate_profile(card(text="Procurement register PROC-204 has 42 transactions."), row)
        self.assertEqual([x["value"] for x in row["identifiers"]], ["PROC-204"])
        self.assertEqual(row["unverified_link_values_discarded"], 1)

    def test_full_grouping_considers_cross_release_links_and_all_assignments(self):
        primary, supporting = card(), card(SUPPORT)
        supporting["groups"] = ["other"]
        profile = {"identifiers": [{"value": "PROC-204", "block": "E1"}]}
        label = proposal()
        label["assignments"].append({**label["assignments"][0], "template_id": "task_types/a5_operational_metrics_dashboard.md"})
        rows = [{**label, "id": ANCHOR, "profile": profile},
                {"id": SUPPORT, "status": "auxiliary", "assignments": [], "profile": profile}]
        candidates = build_candidates([primary, supporting], {"group": {"file_ids": [ANCHOR]},
                                       "other": {"file_ids": [SUPPORT]}}, rows, 0)
        self.assertEqual(len(candidates), 2)
        for candidate in candidates:
            self.assertEqual(candidate["short_ids"][SUPPORT[:16]], SUPPORT)
            self.assertEqual(candidate["attachment_links"][SUPPORT[:16]]["kind"], "identifier")

    def test_source_grouping_sends_no_template_to_the_model(self):
        source, support = card(), card(SUPPORT)
        profiles = {key: {"score": 75, "scores": {"complementary_value": 3}} for key in (ANCHOR, SUPPORT)}
        candidate = next(row for row in build_source_candidates([source, support],
                         {"group": {"file_ids": [ANCHOR, SUPPORT]}}, profiles) if row["anchor"] == ANCHOR[:16])
        reply = {"status": "approved", "use": "Source rows are usable for review.", "standalone_viable": True,
                 "files": [{"id": ANCHOR[:16], "role": "primary", "contribution": "transaction rows",
                            "without": "no transaction rows would remain", "citations": citation()}]}
        model = ScriptedModel([reply, {"verdict": "pass", "issues": []}])
        result = package(model, None, candidate, {ANCHOR[:16]: source, SUPPORT[:16]: support})
        self.assertEqual(result["check_status"], "passed")
        self.assertNotIn("template_id", candidate)
        provided = model.messages[0][1]["content"]
        self.assertNotIn('"template"', provided)
        self.assertNotIn('"variant_options"', provided)

    def test_unreadable_file_is_held(self):
        model = ScriptedModel([])
        actual = classify(model, self.templates, card(text=""))
        self.assertEqual(actual["status"], "review")
        self.assertEqual(model.messages, [])

    def test_socrata_variants_group_separately_from_dictionary(self):
        anchor, support = card(), card(SUPPORT)
        anchor["sources"][0]["raw_url"] = "https://data.example.gov/api/v3/views/abcd-1234/query.json"
        support["sources"][0]["raw_url"] = "https://data.example.gov/api/v3/views/abcd-1234/query.xml"
        group = "datagov:example"
        self.assertEqual(logical_variant(anchor, group), logical_variant(support, group))
        support["sources"][0]["role"] = "data_dictionary"
        self.assertNotEqual(logical_variant(anchor, group), logical_variant(support, group))

    def test_package_selects_anchor_and_checked_support(self):
        supporting_text = "The reporting dictionary defines eligible procurement transactions."
        cards = [card(), card(SUPPORT, supporting_text)]
        review = [{**proposal(), "id": ANCHOR}, {"id": SUPPORT, "status": "auxiliary", "assignments": []}]
        candidate, = build_candidates(cards, {"group": {"file_ids": [ANCHOR, SUPPORT]}}, review, 3)
        anchors = {digest[:16]: row for digest, row in zip((ANCHOR, SUPPORT), cards)}
        response = {"status": "approved", "use": "Check procurement transactions for eligibility.",
                    "standalone_viable": False, "deliverable": "An audit workbook",
                    "verification": "Compare the selected row IDs with the dictionary's eligibility rules.", "files": [
            {"id": ANCHOR[:16], "role": "primary", "contribution": "transaction population",
             "without": "there are no rows to sample", "citations": citation()},
            {"id": SUPPORT[:16], "role": "support", "contribution": "eligibility definition",
             "without": "eligibility criteria are missing", "citations": citation(supporting_text)},
        ]}
        model = ScriptedModel([response, {"verdict": "pass", "issues": []}])
        result = package(model, self.templates, candidate, anchors)
        self.assertEqual(result["check_status"], "passed")
        self.assertEqual(len(result["files"]), 2)

    def test_classification_and_packages_persist_and_resume(self):
        dictionary = "The dictionary specifies allowable procurement transaction codes."
        rows = [card(), card(SUPPORT, dictionary)]
        group = {"group": {"file_ids": [ANCHOR, SUPPORT]}}
        identity = {"model": "test-only", "workflow_version": 2, "evidence_version": 2}
        with TemporaryDirectory(prefix="seed-screen-test-") as scratch:
            out = Path(scratch)
            for row in rows:
                row["path"] = str(out / row["display_name"])
                row["explicit_license_reference"] = True
                atomic_json(out / "cards" / f"{row['id']}.json", row)
            aux = {"status": "auxiliary", "reason": "dictionary_or_metadata", "work_domain": "Procurement",
                   "annotation": "Transaction-code dictionary", "assignments": [], "citations": citation(dictionary),
                   "support": {"role": "definitions", "contribution": "Lists allowable procurement codes.",
                               "pairs_with": "Transactions containing procurement codes.", "citations": citation(dictionary)}}
            reviewer = {"verdict": "pass", "issues": [], "citations": []}
            model = ScriptedModel([proposal(), reviewer, aux, reviewer])
            with patch("screen.EXPECTED", 2):
                labels = classify_files(out, model, self.templates, identity, rows, 1)
                resumed = classify_files(out, ScriptedModel([]), self.templates, identity, rows, 1)
            self.assertEqual(labels, resumed)
            manifest = read_rows(out / "metatemplate_assignments.jsonl")
            self.assertEqual(set(manifest[0]["assignments_json"]["assignments"][0]), {"template_id", "rationale"})
            reply = {"status": "approved", "use": "Validate reported transaction codes.",
                     "standalone_viable": False, "deliverable": "A workbook of checked codes",
                     "verification": "Every flagged code is outside the dictionary.", "files": [
                {"id": ANCHOR[:16], "role": "primary", "contribution": "transaction rows",
                 "without": "transaction codes to validate would be missing", "citations": citation()},
                {"id": SUPPORT[:16], "role": "support", "contribution": "code definitions",
                 "without": "the allowed-code list would be missing", "citations": citation(dictionary)},
            ]}
            _, selected = make_packages(out, ScriptedModel([reply, reviewer]), self.templates, identity,
                                        rows, group, labels, 4, 1, 1)
            self.assertEqual(len(selected), 1)
            bundle, = read_rows(out / "seed_packages.jsonl")
            self.assertEqual([r["id"] for r in bundle["files"]], [ANCHOR, SUPPORT])
            self.assertEqual(bundle["files"][1]["annotation"], aux["annotation"])
            timings = attempt_totals(out, identity)
            self.assertEqual(timings["classification"]["attempts"], 2)
            self.assertEqual(timings["packages"]["attempts"], 1)
            self.assertEqual(read_rows(out / "attempts.jsonl")[5]["reused"], 2)

    def test_phase_timing_reports_completed_and_interrupted_work(self):
        identity = {"model": "fit"}
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            append_attempt(out, "calibration", "cal", "started", identity=identity)
            append_attempt(out, "calibration", "cal", "finished", wall_seconds=15.2)
            append_attempt(out, "classification", "old", "started", identity={"model": "other"})
            append_attempt(out, "classification", "old", "finished", wall_seconds=99)
            append_attempt(out, "classification", "first", "started", identity=identity)
            append_attempt(out, "classification", "first", "progress", wall_seconds=12.5)
            append_attempt(out, "classification", "second", "started", identity=identity)
            append_attempt(out, "classification", "second", "finished", wall_seconds=65.3)
            timings = attempt_totals(out, identity)
            self.assertEqual(timings["calibration"]["completed_attempt_wall_seconds"], 15.2)
            self.assertEqual(timings["classification"]["completed_attempt_wall_seconds"], 65.3)
            self.assertEqual(timings["classification"]["interrupted_wall_seconds_lower_bound"], 12.5)


if __name__ == "__main__":
    unittest.main()
