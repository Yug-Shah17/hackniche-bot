import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import server


class Dialogue(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(server, "DB", Path(tmp) / "test.sqlite"))
        self.enterContext(patch.object(server, "PREVIEW", True))
        server.initialize()

    def ask(self, *turns):
        return server.compare({"turns": list(turns)})

    def test_noisy_language(self):
        examples = [
            ("wen is round 1 hapen", "10:30 am"),
            ("where dis hackthon happn", "Vile Parle"),
            ("me n my frnd only 2 can join?", "2–4"),
            ("team mein kitne log aa skte hai", "2–4"),
            ("is it an online meet?", "offline"),
            ("how will the winners be picked?", "innovation"),
            ("Can I show up by myself?", "Solo"),
            ("registartion ka last date kya hai", "18 March"),
            ("ye event kaha hoga bhai", "Vile Parle"),
            ("who r d sponsers", "Vartul"),
            ("akele participate kar sakta hu?", "2–4"),
        ]
        for q, fragment in examples:
            with self.subTest(q=q):
                fact = self.ask(q)["current"]
                self.assertIn(fragment, fact.get("body", ""))
                self.assertTrue(fact["url"].startswith("https://"))

    def test_followups(self):
        for first, second, fragment in [
            ("Team size", "wat abt 5?", "outside"),
            ("Team size", "aur 3 log?", "within"),
            ("how do i regster", "kab tak?", "18 March"),
            ("Prizes", "aur doosre ko?", "30,000"),
            ("judging round 1 time", "n 2nd wala?", "1:30 pm"),
            ("Team size", "ab venue kidhar hai?", "Vile Parle"),
        ]:
            with self.subTest(second=second):
                self.assertIn(
                    fragment, self.ask(first, second)["current"].get("body", "")
                )

    def test_contrast_and_ambiguity(self):
        for q in [
            "will they allow 5 as an exception?",
            "my application status kya hai",
            "different colleges ke dost allowed?",
            "who won first prize?",
            "how to change my team",
            "what is the link to attend online?",
            "can i register after deadline?",
            "when is round 3?",
            "can I get travel costs back?",
            "Is the registration payment confirmed?",
        ]:
            with self.subTest(q=q):
                self.assertEqual(
                    self.ask("Team size", q)["decision"]["route"], "Organizer"
                )
        self.assertEqual(self.ask("is that allowed?")["decision"]["route"], "Clarify")
        self.assertEqual(
            self.ask("Is that allowed?", "that one?")["decision"]["route"], "Organizer"
        )

    def test_sender_scope_and_expiry(self):
        server.execute(
            "/webhook",
            [
                ("1", "100", "Team size"),
                ("2", "200", "wat abt 5?"),
                ("3", "100", "wat abt 5?"),
            ],
        )
        with closing(sqlite3.connect(server.DB)) as db, db:
            rows = db.execute(
                "SELECT recipient,body FROM outbox ORDER BY id"
            ).fetchall()
            self.assertNotIn("outside", rows[1][1])
            self.assertIn("outside", rows[2][1])
            db.execute("UPDATE messages SET stamp=0")
        server.execute("/webhook", [("4", "100", "wat abt 5?")])
        with closing(sqlite3.connect(server.DB)) as db:
            self.assertNotIn(
                "outside",
                db.execute(
                    "SELECT body FROM outbox ORDER BY id DESC LIMIT 1"
                ).fetchone()[0],
            )

    def test_clarification_does_not_alert(self):
        state = server.execute("/ask", {"body": "Is that allowed?"})
        self.assertFalse(state["tickets"])
        self.assertEqual(state["messages"][-1]["decision"]["route"], "Clarify")
        state = server.execute("/ask", {"body": "Is that allowed?"})
        self.assertEqual(len(state["tickets"]), 1)
        self.assertNotIn("Clarify", json.dumps(state["messages"][-1]))
