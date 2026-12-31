import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ops
import orchestration as flow


class GateTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(flow, "STORE", Path(tmp)))
        self.review = {
            "role": "review-project",
            "reviewer": "Oppi verifier",
            "verdict": "pass",
            "run": 7,
            "revision": "v1",
            "replay": True,
        }
        self.run_row = {
            "id": 7,
            "revision": "v1",
            "checks": '{"API":true}',
            "review": json.dumps(self.review),
            "approved": True,
        }

    def phase(self, **changes):
        return flow.phase(self.run_row | changes, "v1", ["API"])

    def test_archive_is_not_a_live_claim(self):
        data = {
            "summary": {
                "edition": "4.0 archive for 5.0 preview",
                "confirmed_5_0_facts": 0,
            },
            "facts": [
                {"topic": str(i), "section": "Archive", "urls": ["example"]}
                for i in range(17)
            ],
            "gaps": ["future schedule"],
            "private_turns": "never forward",
        }
        brief = ops.archive_brief(data)
        self.assertIn("ZERO confirmed HackNiche 5.0 facts", brief)
        self.assertNotIn("never forward", brief)
        data["summary"]["confirmed_5_0_facts"] = 1
        with self.assertRaises(ValueError):
            ops.archive_brief(data)

    def test_signed_and_stale(self):
        self.assertEqual(self.phase(), "Verified")
        self.assertEqual(self.phase(approved=False), "Needs signoff")
        self.assertEqual(self.phase(review=None), "Needs review")
        self.assertEqual(self.phase(revision="older"), "Changed")
        for values in [
            {"reviewer": "worker"},
            {"role": "execute-task"},
            {"run": 5},
            {"revision": "older"},
            {"verdict": "fail"},
            {"replay": False},
        ]:
            self.assertEqual(
                self.phase(review=json.dumps(self.review | values)), "Blocked"
            )

    def test_empty_or_wrong_evidence(self):
        for checks in ["{}", '{"API":false}', '{"UI":true}', '{"API":"pass"}']:
            self.assertEqual(self.phase(checks=checks), "Blocked")
        self.assertEqual(self.phase(checks=None, started=1), "Blocked")

    def test_worker_rejection(self):
        def event(role, value):
            return json.dumps(
                {
                    "type": "message_end",
                    "message": {
                        "role": role,
                        "content": [{"type": "text", "text": value}],
                        "stopReason": "stop",
                        "usage": {"cost": {"total": 0.01}},
                    },
                }
            )

        prefix = event("user", '<skill name="execute-task" location="local">') + "\n"
        for text in ["", "<|tool_call>call:bash:bash {command: ...}"]:
            self.assertEqual(
                ops.worker_result(prefix + event("assistant", text), "execute-task"),
                (None, 0.01),
            )
        data = prefix + event("assistant", "sample")
        self.assertEqual(ops.worker_result(data, "execute-task"), ("sample", 0.01))
        self.assertIsNone(ops.worker_result(data, "review-project")[0])
        self.assertFalse(ops.valid_report({"verdict": "pass"}))

    def test_dashboard_blocks_dependents(self):
        with flow.database() as db:
            db.execute(
                "INSERT INTO runs(task,revision,started,checks) VALUES('OPS',?,1,'{}')",
                (flow.revision("OPS"),),
            )
            db.execute(
                "INSERT INTO jobs(task,label,model,skill,started,state) VALUES('OPS','test','mock','review-project',1,'Running')"
            )
        data = flow.dashboard()
        self.assertEqual(data["tasks"][0]["state"], "Blocked")
        self.assertEqual(data["tasks"][1]["state"], "Waiting")
        self.assertEqual(data["jobs"][0]["state"], "Interrupted")
        self.assertEqual(data["active"], 0)

    def test_revision_changes_with_content(self):
        with (
            patch.object(flow, "ROOT", flow.STORE),
            patch.dict(flow.FILES, {"sample": ("code.py",)}),
        ):
            self.assertEqual(flow.revision("sample"), "")
            source = flow.STORE / "code.py"
            source.write_text("first")
            before = flow.revision("sample")
            source.write_text("changed")
            self.assertNotEqual(before, flow.revision("sample"))
