import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import server
from faq import REPORT, lookup


class RoundTests(unittest.TestCase):
    def test_number_and_session(self):
        for question, expected, absent in [
            (
                "when does the round 1 hapen.",
                ["25 March", "7:00 pm", "26 March", "10:30 am", "12:30 pm"],
                "1:30 pm",
            ),
            ("2nd round kab hai?", ["1:00 am", "1:30 pm"], "25 March"),
            (
                "What time did the first evaluation start?",
                ["10:30 am", "noon"],
                "7:00 pm",
            ),
            ("When is mentoring round two?", ["26 March", "1:00 am"], "1:30 pm"),
            ("When were round 1 results announced?", ["12:30 pm"], "7:00 pm"),
            (
                "Dates for each round?",
                ["7:00 pm", "1:00 am", "10:30 am", "1:30 pm"],
                "screening",
            ),
            ("r1 timings", ["25 March", "26 March"], "1:30 pm"),
        ]:
            with self.subTest(question):
                answer = lookup(question)
                self.assertIsNotNone(answer)
                self.assertEqual(answer[3], REPORT + "19")
                for detail in expected:
                    self.assertIn(detail, answer[2])
                self.assertNotIn(absent, answer[2])

    def test_unknown(self):
        for q in [
            "When is round 3?",
            "When is round 1 of HackNiche 5.0?",
            "When does resume screening happen?",
            "Can I miss round 1?",
            "When does mentoring round 2 finish?",
            "Who won round 1?",
            "What time are the results of round 2?",
            "When is the next edition's round 1?",
        ]:
            with self.subTest(q):
                self.assertIsNone(lookup(q))

    def test_context(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(server, "DB", Path(tmp) / "bot.sqlite"),
        ):
            server.initialize()
            db = sqlite3.connect(server.DB)
            self.addCleanup(db.close)

            def send(q, guest="one"):
                server.ask(db, q, guest)
                return db.execute(
                    "SELECT body FROM messages WHERE guest=? ORDER BY id DESC LIMIT 1",
                    (guest,),
                ).fetchone()[0]

            first = send("when does the round 1 hapen.")
            self.assertIn("10:30 am", first)
            self.assertEqual(
                send("are u sure u dont have access to the dates ??"), first
            )
            self.assertEqual(
                db.execute("SELECT count(*) FROM tickets").fetchone()[0], 0
            )
            self.assertEqual(send("when is it?", "two"), server.WAIT)
            self.assertIn("1:30 pm", send("and the second?"))
            self.assertIn("1:00 am", send("just mentoring"))
            self.assertNotIn("1:30 pm", send("and the first?"))
            self.assertEqual(send("what about round 3?"), server.WAIT)
            send("when is judging round 1?")
            send("prizes")
            self.assertEqual(send("and the second?"), server.WAIT)
            send("round 1 date")
            db.execute("UPDATE messages SET stamp=0")
            self.assertEqual(send("when is it?"), server.WAIT)
