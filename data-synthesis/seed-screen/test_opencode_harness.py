"""Opt-in test of OpenCode v2 sessions against a deterministic local model fixture."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from agents import Templates, classify, package
from opencode_harness import OpenCodeHarness
from screen import build_candidates
from test_screen import ANCHOR, SUPPORT, TEMPLATE, card, citation, proposal


@unittest.skipUnless(os.environ.get("SEED_SCREEN_TEST_OPENCODE"), "requires the local OpenCode v2 binary and loopback sockets")
class OpenCodeTests(unittest.TestCase):
    def test_four_roles_use_independent_sessions(self):
        source = card()
        dictionary = "The reporting dictionary defines eligible procurement transactions."
        support = card(SUPPORT, dictionary)
        responses = [
            {"tool": "inspect", "blocks": ["E1"], "templates": [TEMPLATE]},
            proposal(),
            {"verdict": "pass", "issues": [], "citations": []},
            {"status": "approved", "use": "Validate the procurement population against eligibility criteria.",
             "standalone_viable": False, "deliverable": "Procurement audit workbook",
             "verification": "Recompute eligible IDs from the attached reporting dictionary and transaction rows.",
             "files": [{"id": ANCHOR[:16], "role": "primary", "contribution": "transaction population",
                        "without": "no rows to validate", "citations": citation()},
                       {"id": SUPPORT[:16], "role": "support", "contribution": "eligibility criteria",
                        "without": "no definition of eligibility", "citations": citation(dictionary)}]},
            {"verdict": "pass", "issues": []},
        ]
        seen = []

        class Fixture(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                position = len(seen)
                seen.append((self.path, payload))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                answer = json.dumps(responses[position])
                common = {"id": f"chatcmpl-fixture-{position}", "created": 1, "object": "chat.completion.chunk", "model": "Fixture"}
                chunks = (
                    {"choices": [{"index": 0, "delta": {"role": "assistant", "content": answer}, "finish_reason": None}]},
                    {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                     "usage": {"prompt_tokens": 30, "completion_tokens": 7, "total_tokens": 37}},
                )
                for chunk in chunks:
                    self.wfile.write(f"data: {json.dumps({**common, **chunk})}\n\n".encode())
                self.wfile.write(b"data: [DONE]\n\n")

        with TemporaryDirectory(prefix="seed-opencode-test-") as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as service:
            thread = Thread(target=service.serve_forever, daemon=True)
            thread.start()
            try:
                endpoint = f"http://127.0.0.1:{service.server_port}/v1"
                with OpenCodeHarness(Path(tmp), "Fixture", endpoint) as harness:
                    templates = Templates()
                    labelled = classify(harness, templates, source)
                    candidate, = build_candidates(
                        [source, support], {"group": {"file_ids": [ANCHOR, SUPPORT]}},
                        [{**labelled, "id": ANCHOR}, {"id": SUPPORT, "status": "auxiliary", "assignments": []}], 2,
                    )
                    packed = package(harness, templates, candidate, {ANCHOR[:16]: source, SUPPORT[:16]: support})
            finally:
                service.shutdown()
                thread.join()
        self.assertEqual(labelled["check_status"], "passed")
        self.assertEqual(packed["check_status"], "passed")
        ids = [m["session_id"] for m in labelled["metrics"] + packed["metrics"]]
        self.assertEqual(len(ids), 5)
        self.assertEqual(ids[0], ids[1])
        self.assertEqual(len(set(ids)), 4)
        self.assertEqual(len(seen), 5)
        self.assertTrue(all(path == "/v1/chat/completions" and req["model"] == "Fixture" for path, req in seen))
        for _, request in seen:
            self.assertLessEqual({tool["function"]["name"] for tool in request.get("tools", [])}, {"skill"})
        self.assertIn("Read-only tool response", seen[1][1]["messages"][-1]["content"])
        self.assertNotIn("Read-only tool response", str(seen[2][1]["messages"]))
        self.assertEqual(seen[0][1].get("chat_template_kwargs"), {"enable_thinking": False})
        self.assertEqual(seen[0][1].get("response_format"), {"type": "json_object"})


if __name__ == "__main__":
    unittest.main()
