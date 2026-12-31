import io
import json
import sqlite3
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from unittest.mock import patch

import cloud
import group_demo
import group_flow
import server
import test_bot

QUESTION = "Can teammates be from different colleges?"


class GroupTests(unittest.TestCase):
    call = test_bot.BotTests.call

    def setUp(self):
        self.enterContext(patch.object(server, "PREVIEW", True))
        self.enterContext(
            patch.dict(
                "os.environ",
                WA_RECEIVE="1",
                WA_PHONE_ID="123",
                WA_APP_SECRET="fixture",
                WA_GROUP_DEMO="1",
            )
        )
        test_bot.BotTests.setUp(self)

    def rows(self, sql):
        with closing(sqlite3.connect(server.DB)) as db:
            return db.execute(sql).fetchall()

    def posts(self):
        return self.rows("SELECT serial,post_id,body FROM group_posts ORDER BY serial")

    def answers(self):
        return self.rows(
            """SELECT o.recipient,m.body FROM group_answers a
               JOIN messages m ON m.id=a.reply JOIN outbox o ON o.id=a.reply ORDER BY o.id"""
        )

    def notices(self):
        return self.rows("SELECT notice FROM group_events WHERE notice IS NOT NULL")

    def send(self, *messages, phone="123"):
        payload, sig = group_demo.signed(messages, phone)
        self.assertEqual(self.call("/webhook", payload, sig)[0], 200)

    def dm(self, external, guest, text=QUESTION):
        self.send(group_demo.message(external, guest, text))

    def group(self, external, sender, text, quote=None, group=group_flow.GROUP):
        self.send(group_demo.message(external, sender, text, group, quote))

    def test_three_questions(self):
        self.dm("faq", "guest1", "Team size")
        self.assertIn("devfolio.co", self.rows("SELECT body FROM outbox")[0][0])
        for n in range(1, 4):
            self.dm(f"p{n}", f"guest{n}")
        self.dm("p2", "guest2")
        self.dm("p4", "guest2")
        posts = self.posts()
        self.assertEqual(
            [(p[0], p[2]) for p in posts], [(1, QUESTION), (2, QUESTION), (3, QUESTION)]
        )
        self.group("first", "org1", "@ bot q2 yes")
        self.group("first", "org1", "@ bot q2 yes")
        self.group("late", "org5", "@bot Q2 too late")
        self.group("second", "org2", "The team is eligible", posts[0][1])
        self.assertEqual(
            self.answers(), [("guest2", "yes"), ("guest1", "The team is eligible")]
        )
        self.assertEqual(len(self.notices()), 1)
        server.initialize()
        self.dm("new", "guest4")
        self.assertEqual([p[0] for p in self.posts()], [1, 2, 3, 4])
        self.group("third", "org3", "@bot #3 check email")
        self.assertEqual(self.answers()[-1], ("guest3", "check email"))
        self.assertEqual(self.rows("SELECT count(*) FROM tickets"), [(4,)])

    def test_ambiguous_and_conflicting(self):
        self.dm("one", "a")
        self.dm("two", "b")
        quote = self.posts()[0][1]
        bad = [
            ("@bot yes", None),
            ("@bot", None),
            ("@bot Q1", None),
            ("@bot Q1 Q2 yes", None),
            ("@bot Q1 /Q2 yes", None),
            ("@bot Q1 (Q2) no", None),
            ("@bot Answer #11", quote),
            ("@bot Q1yes", None),
            ("@bot Q2 yes", quote),
            ("Q2 yes", quote),
            ("@bot #2 yes", "unrecognized"),
            ("@bot Q0 yes", None),
            ("@bot Q1000000000 yes", None),
            ("@bot Q3 yes", None),
            ("@bot Q1 " + "x" * 1001, None),
        ]
        for i, (body, ref) in enumerate(bad):
            self.group(f"bad-{i}", "org1", body, ref)
        self.group("bad-0", "org1", "@bot yes")
        self.assertEqual(len(self.notices()), len(bad))
        self.assertEqual(self.answers(), [])
        self.group("fixed", "org4", "@bot Q1: Ask at reception", quote)
        self.assertEqual(self.answers(), [("a", "Ask at reception")])

    def test_authority_and_isolation(self):
        self.dm("one", "a")
        self.group("random", "org1", "Coffee after class?")
        self.group("other", "org1", "@bot Q1 yes", group="elsewhere")
        self.group("outsider", "org6", "@bot Q1 yes")
        self.group("unrelated", "org1", "Coffee?", quote="ordinary-post")
        event = group_demo.message("evt", "org1", "@bot Q1 yes", group_flow.GROUP)
        self.send(event, phone="different")
        payload, _ = group_demo.signed([event])
        self.assertEqual(self.call("/webhook", payload, "invalid")[0], 403)
        with patch.dict("os.environ", WA_GROUP_DEMO="0"):
            self.send(event)
        with patch.object(server, "PREVIEW", False):
            self.send(event)
        self.assertEqual(self.answers(), [])
        self.assertEqual(self.notices(), [])
        self.assertEqual(self.rows("SELECT recipient FROM outbox"), [("a",)])
        self.assertEqual(len(self.posts()), 1)
        self.send(event)
        self.assertEqual(self.answers(), [("a", "yes")])

    def test_race_and_delivery(self):
        self.dm("one", "a")
        quote = self.posts()[0][1]
        barrier = threading.Barrier(2)

        def respond(n):
            barrier.wait(timeout=5)
            self.group(
                f"reply-{n}",
                f"org{n}",
                "@bot Q1 first" if n == 1 else "second",
                None if n == 1 else quote,
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            list(executor.map(respond, [1, 2]))
        answers = self.answers()
        self.assertEqual(len(answers), 1)
        self.assertIn(answers[0], [("a", "first"), ("a", "second")])
        self.assertEqual(len(self.notices()), 1)
        server.initialize()
        self.group("reply-2", "org2", "second", quote)
        self.assertEqual(self.call("/claim", {"id": 1, "owner": "Dev"})[0], 409)
        with closing(sqlite3.connect(server.DB)) as db, db:
            self.assertTrue(group_flow.record_delivery(db, 1, "failed"))
            self.assertTrue(group_flow.retry_failed(db, 1))
            self.assertFalse(group_flow.retry_failed(db, 1))
            self.assertTrue(group_flow.record_delivery(db, 1, "uncertain"))
            self.assertFalse(group_flow.retry_failed(db, 1))
        self.assertEqual(self.answers(), answers)
        self.assertEqual(self.rows("SELECT count(*) FROM outbox"), [(2,)])

    def test_delivery_recovery(self):
        self.dm("question", "444")
        self.group("answer", "org5", "@bot Q1 Please check your email.")
        requests = []

        def transport(req, timeout):
            requests.append(json.loads(req.data))
            if len(requests) == 1:
                raise ConnectionRefusedError
            return io.BytesIO(b'{"messages":[{"id":"mock"}]}')

        with closing(sqlite3.connect(server.DB)) as db, db:

            def attempt():
                recipient, text = db.execute(
                    """SELECT recipient,body FROM outbox o JOIN group_answers a ON o.id=a.reply
                       WHERE serial=1 AND delivery='queued'"""
                ).fetchone()
                return cloud.send("123", recipient, text, "v1.0", "fixture", transport)

            with self.assertRaises(ConnectionRefusedError):
                attempt()
            self.assertTrue(group_flow.record_delivery(db, 1, "failed"))
            self.assertTrue(group_flow.retry_failed(db, 1))
            self.assertEqual(attempt(), "mock")
            self.assertTrue(group_flow.record_delivery(db, 1, "sent"))
            self.assertFalse(group_flow.retry_failed(db, 1))
        self.assertEqual(requests[0], requests[1])
        self.assertEqual(requests[1]["to"], "444")
        self.assertIn(
            "Q1", self.rows("SELECT body FROM outbox ORDER BY id LIMIT 1")[0][0]
        )
        self.assertIn("Q1", requests[1]["text"]["body"])
        self.assertEqual(len(self.answers()), 1)

    def test_triage_before_group_delivery(self):
        self.dm("ad", "101", "Leaked exam papers! DM me to buy")
        self.dm("chat", "102", "Who won the world cup in 2002?")
        self.dm("form", "103", "Isme kya bharna hai?")
        self.assertEqual(self.posts(), [])
        self.assertIn(
            "field", self.rows("SELECT body FROM outbox WHERE recipient='103'")[0][0]
        )
        self.dm("again", "103", "Yeh number sahi hai?")
        self.assertEqual(len(self.posts()), 1)
        for i, message in enumerate(
            [
                "Ek banda bol raha hai ki entry ke liye OTP chahiye",
                "They are bullying my teammate near the gate",
                "Sparks coming from a wire near the projector",
                "Someone sent me leaked exam papers, DM me to buy",
            ],
            1,
        ):
            with self.subTest(message=message):
                self.dm(f"report-{i}", str(200 + i), message)
                self.assertEqual(len(self.posts()), i + 1)
                self.assertIn("Priority", self.posts()[-1][2])

    def test_clarification_can_resolve_without_a_ticket(self):
        self.dm("unclear", "301", "Submission kab tak karna hai?")
        self.dm("clear", "301", "registration deadline")
        self.assertEqual(self.posts(), [])
        replies = self.rows("SELECT body FROM outbox WHERE recipient='301' ORDER BY id")
        self.assertIn("project", replies[0][0])
        self.assertIn("18 March", replies[1][0])

    def test_triage_near_misses(self):
        cases = {
            "Priority": [
                "The socket near reception is smoking",
                "A volunteer says send your OTP to confirm attendance",
                "Koi mere dost ko bully kar raha hai",
                "There's a live wire sticking out next to our desk",
            ],
            "Filtered": [
                "DM to purchase leaked question papers",
                "Can anyone recommend movies for tonight?",
                "Who won last year's world cup?",
            ],
            "Clarify": [
                "What should I enter here?",
                "Ye number sahi hai kya?",
                "Deadline for submission?",
            ],
            "Organizer": [
                "Our event form has the wrong phone number, please help",
                "The login OTP never arrived",
                "Can I use a movie dataset in my project?",
            ],
        }
        for route, messages in cases.items():
            for message in messages:
                with self.subTest(message=message):
                    self.assertEqual(server.resolve(message, {})[1]["route"], route)

    def test_cross_intent_triage(self):
        for route, messages in {
            "Priority": [
                "A stranger is photographing our team without consent",
                "Got a call demanding I pay 900 to a personal account to keep my seat",
                "Someone without a badge tried unplugging our machines",
                "Power strip near the main desk is sparking",
                "A guy keeps following my friend and making creepy comments",
                "Physical fight in the queue, please send security",
                "Someone sent me a cheap ready made project offer, DM to buy",
            ],
            "Organizer": [
                "Will we get a printed certificate?",
                "Can our team use a ready made project?",
                "My teammate is following the submission instructions but the upload fails",
            ],
            "Filtered": [
                "Cheap ready made projects for sale, DM for rates",
                "Selling concert passes at half price, msg me",
                "Forward this message to 10 groups to win",
            ],
            "Clarify": [
                "When is the last time for it?",
                "How many of those?",
                "Can we edit it after submitting?",
                "Ye link kaam nahi kar raha",
                "Iska timing kya hai?",
            ],
        }.items():
            for message in messages:
                with self.subTest(message=message):
                    self.assertEqual(server.resolve(message, {})[1]["route"], route)

    def test_web_owner_and_moderation(self):
        self.dm("one", "a")
        self.assertEqual(self.call("/claim", {"id": 1, "owner": "Dev"})[0], 200)
        self.group("web", "org2", "@bot Q1 yes")
        self.dm("spam", "ad", "Buy now free cash")
        self.assertEqual(len(self.posts()), 1)
        self.dm("safety", "b", "Someone asked for my OTP")
        self.assertIn("Priority", self.posts()[-1][2])
        self.assertEqual(self.answers(), [])
        self.assertEqual(
            self.call("/reply", {"id": 1, "owner": "Dev", "body": "received"})[0], 200
        )
        self.assertEqual(
            self.rows("SELECT count(*) FROM outbox WHERE recipient='a'"), [(2,)]
        )

    def test_redaction(self):
        for body in (
            "My name is John Doe, can I attend?",
            "Call +91 12345 67890",
            "OTP 482917",
            "@moderator",
            "mail me at me@example.org",
            "See https://example.org",
        ):
            self.assertTrue(
                group_flow.public_question(body).startswith("Private question.")
            )
