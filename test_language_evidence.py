import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import routing
import server


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(server, "DB", Path(tmp) / "test.sqlite"))
        self.enterContext(patch.object(server, "PREVIEW", True))
        server.initialize()

    def ask(self, question):
        return server.compare({"turns": [question]})

    def test_answer_and_source(self):
        for question, topic, detail in [
            ("Which college should we come to for the hack?", "Venue", "Sanghvi"),
            ("who wr the titlle sponsers for hackniche", "Sponsors", "Vartul"),
            ("resume pehle ya coding?", "Selection", "résumé screening"),
            (
                "jeete nahi toh bhi certificate milega na",
                "Certificates",
                "participants",
            ),
            ("do we need to sign paperwork", "Rules", "waiver"),
            ("how many judging sessions on campus", "Evaluation rounds", "two judging"),
            ("how many teams shortlisted", "Participation", "39 teams"),
            ("second place cash kitna", "Prizes", "30,000"),
            ("hackathon kis din start hoga", "Schedule", "25 March"),
        ]:
            with self.subTest(question=question):
                result = self.ask(question)["current"]
                self.assertIn(detail, result.get("body", ""))
                self.assertIn("4.0", result["body"])
                self.assertEqual(result["url"], routing.FACTS[topic][3])

    def test_missing_conditions(self):
        for question in [
            "Will winners have to pay tax?",
            "Do we have to sign paperwork if we drop out?",
            "Did we sign up?",
            "Have I already registered?",
            "How much will I get?",
            "Who is the most active member?",
            "How many winners in HackNiche 5.0?",
            "can we change our title sponsor",
            "Who do I pay the registration fee to?",
            "will my college pay the entry fee",
            "is the registration portal compatible with screen readers",
            "do sponsors get parking at the venue",
            "when is my resume screening result",
            "can I get a replacement certificate",
            "is registration fee refundable",
        ]:
            with self.subTest(question=question):
                self.assertFalse(self.ask(question)["current"].get("url"))

    def test_evaluation_rounds_and_ambiguous_mandatory(self):
        for question in [
            "venue pe total kitne evaluation rounds honge?",
            "once we are at the venue, total how many judging rounds happen on site?",
        ]:
            with self.subTest(question=question):
                fact, info = server.resolve(question, {})
                self.assertEqual(info["topic"], "Evaluation rounds")
                self.assertEqual(fact[3], routing.FACTS["Evaluation rounds"][3])
                self.assertIn("4.0", fact[2])

        fact, info = server.resolve(
            "hey is that mandatory for every single member or can just the team lead do it?",
            {},
        )
        self.assertEqual(info["route"], "Clarify")
        self.assertIsNone(info["topic"])
        self.assertIsNone(fact[0])

    def test_casual_preamble_vs_constrained_preamble(self):
        fact, info = server.resolve(
            "our team is still finalizing the pitch deck, when is the registration deadline?",
            {},
        )
        self.assertEqual(info["topic"], "Registration")
        self.assertIn("18 March", fact[2])
        self.assertIn("4.0", fact[2])

        fact, info = server.resolve(
            "my teammate is from another college, what is the max team size?",
            {},
        )
        self.assertIsNone(fact)
        self.assertEqual(info["route"], "Organizer")

    def test_interleaved_and_expired(self):
        follow = "which of those did drinks"
        server.execute(
            "/webhook",
            [("1", "100", "sponsors"), ("2", "200", follow), ("3", "100", follow)],
        )
        with closing(sqlite3.connect(server.DB)) as db, db:
            rows = db.execute(
                "SELECT recipient,body FROM outbox ORDER BY id"
            ).fetchall()
            self.assertEqual([r[0] for r in rows], ["100", "200", "100"])
            self.assertNotIn("ETTaRRA", rows[1][1])
            self.assertIn("ETTaRRA", rows[2][1])
            self.assertIn("Red Bull", rows[2][1])
            db.execute("UPDATE messages SET stamp=0")
        server.execute("/webhook", [("4", "100", follow)])
        with closing(sqlite3.connect(server.DB)) as db:
            self.assertNotIn(
                "ETTaRRA",
                db.execute(
                    "SELECT body FROM outbox ORDER BY id DESC LIMIT 1"
                ).fetchone()[0],
            )
