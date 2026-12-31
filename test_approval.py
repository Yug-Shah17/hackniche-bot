import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import server

QUESTION = "Can teammates be from different colleges?"
PARAPHRASE = "Can students from different colleges be teammates?"
PUBLIC = "Demo policy: mixed-college teams can apply together."


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        for field, value in [
            ("DB", Path(directory.name) / "demo.sqlite"),
            ("PREVIEW", True),
        ]:
            change = patch.object(server, field, value)
            change.start()
            self.addCleanup(change.stop)
        server.initialize()

    def resolve_ticket(self, text=QUESTION):
        ticket = server.execute("/ask", {"body": text})["tickets"][0]
        action = {"owner": "Mira", "id": ticket["id"]}
        server.execute("/claim", action)
        server.execute("/reply", {**action, "body": "Private conversation"})
        return {**action, "body": PUBLIC}

    def test_learning(self):
        action = self.resolve_ticket()
        self.assertFalse(server.compare({"turns": [PARAPHRASE]})["current"])
        server.execute("/approve", action)
        server.initialize()
        server.execute("/webhook", [("m1", "33", PARAPHRASE)])
        with closing(sqlite3.connect(server.DB)) as db:
            text = db.execute(
                "SELECT body FROM outbox WHERE recipient='33'"
            ).fetchone()[0]
        self.assertIn(PUBLIC, text)
        self.assertIn("Mira", text)
        self.assertNotIn("Private conversation", text)
        for q in [
            "Can teammates be from the same college?",
            "Can we switch colleges?",
            "Can students from different colleges join solo?",
            "Can teammates be from different colleges for HackNiche 6.0?",
            "Can teammates be from different colleges and get free food?",
            "Buy now free cash",
        ]:
            self.assertNotIn(PUBLIC, str(server.compare({"turns": [q]})))
        server.execute("/webhook", [("m2", "33", "HUMAN")])
        self.assertEqual(server.execute("/state", {})["tickets"][0]["body"], PARAPHRASE)
        server.execute("/withdraw", action)
        self.assertFalse(server.compare({"turns": [PARAPHRASE]})["current"])

    def test_control(self):
        action = self.resolve_ticket()
        with self.assertRaises(LookupError):
            server.execute("/approve", {**action, "owner": "Dev"})
        for text in ["", "email me a@example.org", "https://example.org", "OTP 123456"]:
            with self.assertRaises(ValueError):
                server.execute("/approve", {**action, "body": text})

        def approve(_):
            try:
                server.execute("/approve", action)
                return True
            except LookupError:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(approve, range(2)), [True, False])
        with self.assertRaises(LookupError):
            server.execute("/withdraw", {**action, "owner": "Dev"})
        unsafe = self.resolve_ticket("Someone asked for my OTP")
        with self.assertRaises(LookupError):
            server.execute("/approve", unsafe)

    def test_other_topics(self):
        for question, other in [
            ("Are meals provided?", "Is food provided?"),
            ("Is travel covered?", "Will travel expenses be reimbursed?"),
        ]:
            action = self.resolve_ticket(question)
            server.execute("/approve", action)
            self.assertIn(PUBLIC, server.compare({"turns": [other]})["current"]["body"])
