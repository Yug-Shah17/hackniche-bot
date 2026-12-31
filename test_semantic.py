import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import server
from routing import decide, prior
from semantic import index


class SemanticChecks(unittest.TestCase):
    def test_real_vectors_and_routing(self):
        model = index()
        self.assertIsNotNone(model, "Run with .venv/bin/python after model setup")
        self.assertEqual(model.vector("sign up").shape, (384,))
        for question, topic in [
            ("Do I need a partner to compete?", "Team size"),
            ("Whose intellectual property is the finished product?", "Rules"),
            ("Do I have to part with any money to enroll?", "Registration"),
            ("What sort of stuff do the judges look for?", "Judging"),
        ]:
            with self.subTest(question):
                answer, trace = decide(question)
                self.assertEqual(trace["route"], "Semantic match")
                self.assertEqual(answer[0], topic)
                self.assertTrue(answer[3].startswith("https://"))
                self.assertIsNone(trace["baseline"])

    def test_old_cases_still_safe(self):
        rows = (
            Path(__file__)
            .with_name("03_verification")
            .joinpath("questions.tsv")
            .read_text()
            .splitlines()
        )
        for line in rows:
            topic, question = line.split("\t")
            with self.subTest(question):
                answer, _ = decide(question)
                self.assertEqual(answer[0] if answer else "UNKNOWN", topic)
        for query in [
            "When does resume screening happen?",
            "When does mentoring round 2 finish?",
            "When is round 3?",
            "Who won round 1?",
            "Can we participate in HackNiche 5.0?",
            "Did I register?",
        ]:
            with self.subTest(query):
                self.assertIsNone(decide(query)[0])

    def test_context_meaning(self):
        for first, second, fragment in [
            ("Team size", "What is the upper limit?", "four students"),
            (
                "Do I need a partner to compete?",
                "What if there are five of us?",
                "outside",
            ),
            ("Prizes", "how much altogether?", "₹1 lakh"),
            ("Prizes", "And second place?", "₹30,000"),
            ("Registration", "When’s the cutoff?", "18 March"),
            ("Who heads development at GDG?", "And their LinkedIn?", "Jainam Gala"),
        ]:
            with self.subTest(first=first, second=second):
                fact, info = decide(second, prior(decide(first)[0]))
                self.assertEqual(info["route"], "Follow-up")
                self.assertIn(fragment, fact[2])
        self.assertEqual(
            decide("When is the hackathon?", prior(decide("Registration")[0]))[0][0],
            "Schedule",
        )

    def test_registration_instructions(self):
        last = prior(decide("Sponsors")[0])
        for question in [
            "what are the steps to register",
            "Walk me through the signup process",
            "How do I register for HackNiche 4.0?",
            "Can you guide me through applying as a team?",
            "How can we sign up via Devfolio?",
        ]:
            with self.subTest(question):
                fact, _ = decide(question, last)
                self.assertIsNotNone(fact)
                self.assertEqual(fact[0], "Registration")
                self.assertIn("closed", fact[2])
                self.assertIn("2–4", fact[2])
                self.assertIn("team admin", fact[2])
                self.assertIn("https://hackniche4-0.devfolio.co/", fact[2])
                self.assertTrue(fact[3].startswith("https://guide.devfolio.co/"))
        last = prior(decide("Registration")[0])
        for text in ["and the steps?", "how do I do that?"]:
            fact, trace = decide(text, last)
            self.assertEqual(trace["route"], "Follow-up")
            self.assertIn("team admin", fact[2])
        for text in ["On Unstop?", "why not Devfolio?", "Unstop or Devfolio?"]:
            fact, _ = decide(text, last)
            self.assertIn("Devfolio", fact[2])
            self.assertIn("closed", fact[2])
        self.assertIn(
            "couldn’t verify Unstop", decide("Can I register on Unstop?")[0][2]
        )
        for question in [
            "Did I register on Devfolio?",
            "How do I register late?",
            "How do I register my project?",
            "steps to register for HackNiche 5.0",
            "Can I register at the venue?",
            "What are the steps to register solo?",
            "How do I check whether my registration was approved?",
            "How to register as a mentor?",
            "How do I register another team member?",
            "How do I register on the day of the event?",
            "What are the steps to register a startup?",
            "How do I register for a workshop?",
        ]:
            with self.subTest(question):
                self.assertIsNone(decide(question, last)[0])

    def test_storage_isolation(self):
        with (
            patch.object(server, "ROOT", server.DB.parent),
            patch.object(server, "DB", server.DB),
            patch.object(server, "PREVIEW", False),
        ):
            server.configure("4.0")
            server.initialize()
            server.execute("/ask", {"body": "Registration"})
            server.configure("5.0")
            server.initialize()
            self.assertEqual(server.execute("/state", {})["messages"], [])
            server.configure("4.0")
            self.assertIn(
                "closed", server.execute("/state", {})["messages"][-1]["body"]
            )

    def test_no_model(self):
        with patch("routing.index", return_value=None):
            self.assertEqual(decide("Rules")[0][0], "Rules")
            self.assertIsNone(decide("Do I have to part with any money to enroll?")[0])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = patch.object(server, "DB", Path(tmp.name) / "chat.sqlite")
        db.start()
        self.addCleanup(db.stop)
        server.initialize()

    def test_compare_does_not_persist(self):
        result = server.compare(
            {"turns": ["Do I need a partner to compete?", "What about five?"]}
        )
        self.assertFalse(result["old"])
        self.assertIn("outside", result["current"]["body"])
        self.assertEqual(server.execute("/state", {})["messages"], [])
        for turns in [[], ["Registration"] * 7, [" "]]:
            with self.assertRaises(ValueError):
                server.compare({"turns": turns})

    def test_organizer_request_once(self):
        q = "Do I need a partner to compete?"
        state = server.execute("/ask", {"body": q})
        self.assertEqual(state["tickets"], [])
        message = state["messages"][-1]
        self.assertEqual(message["decision"]["route"], "Semantic match")

        def escalate(_):
            try:
                server.execute("/escalate", {"id": message["id"]})
                return "ok"
            except LookupError:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(escalate, range(2)), ["ok", "conflict"])
        tickets = server.execute("/state", {})["tickets"]
        self.assertEqual([t["body"] for t in tickets], [q])

    def test_webhook_context_isolation(self):
        with closing(sqlite3.connect(server.DB)) as db:
            server.ask(db, "Prizes", "11", "m1")
            server.ask(db, "And second place?", "22", "m2")
            server.ask(db, "And second place?", "11", "m3")
            rows = db.execute(
                "SELECT recipient,body FROM outbox ORDER BY id"
            ).fetchall()
            self.assertNotIn("30,000", rows[1][1])
            self.assertIn("₹30,000", rows[2][1])
            self.assertEqual(rows[2][0], "11")
