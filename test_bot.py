import hashlib
import hmac
import io
import json
import sqlite3
import statistics
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import cloud
import server
from directory import COMMITTEE, JUNIOR, LEADS, TEAM
from faq import DEV, FAQ, REPORT, SITE, TIME, lookup


class FAQTests(unittest.TestCase):
    def test_topics(self):
        for entry in FAQ:
            with self.subTest(entry[0]):
                self.assertEqual(lookup(entry[0]), entry)
                self.assertIn(
                    entry[3],
                    (SITE, DEV, TIME, REPORT + "18", REPORT + "19", REPORT + "23"),
                )
                self.assertTrue(entry[4])

    def test_public_directory(self):
        self.assertEqual((len(LEADS), len(COMMITTEE)), (15, 66))
        self.assertEqual(sum(bool(link) for _, _, link in LEADS), 14)
        for name, role, link in LEADS + COMMITTEE:
            with self.subTest(name):
                result = lookup("LinkedIn for " + name)
                self.assertEqual(
                    result[3], TEAM if [name, role, link] in LEADS else JUNIOR
                )
                self.assertIn(role, result[2])
                self.assertIn(link or "No LinkedIn link listed", result[2])
        self.assertIn(
            "Jainam Gala", lookup("Who is the technical head of GDG DJSCE?")[2]
        )
        self.assertIn("Daksh Goyal", lookup("Who is the events head?")[2])
        self.assertIn("Krupa Mehta", lookup("technical team")[2])
        self.assertIn("Vanshita Shah", lookup("Who all work in GDG DJSCE?")[2])
        self.assertIsNone(lookup("LinkedIn for unknown person"))

    def test_event_details(self):
        for question, expected in [
            ("Who were the sponsors?", "10 sponsors"),
            ("Who sponsored HackNiche 4.0?", "Vartul"),
            ("How many rounds were there?", "Two stages"),
            ("How many evaluation rounds?", "two judging"),
            ("How many winners were there?", "three"),
            ("How are winners decided?", "feasibility"),
            ("What were the prizes and rewards?", "₹50,000"),
            ("Rewards", "n8n"),
            ("Who were the organisers?", "Sanmesh Desai"),
            ("Who are the event sponsors?", "Urban Platter"),
            ("How many participants?", "143"),
            ("How can I network professionally?", "GDG DJSCE"),
        ]:
            with self.subTest(question):
                self.assertIn(expected, (lookup(question) or [None, None, ""])[2])
        for q in [
            "Who won first place?",
            "winners names",
            "sponsors for 2027",
            "sponsors and rules",
            "organizer phone numbers",
        ]:
            self.assertIsNone(lookup(q))

    def test_paraphrases(self):
        cases = {
            "Registration": [
                "How do I sign up?",
                "Can I register now?",
                "What is the registration fee?",
                "When is the registration deadline?",
                "How do I register for HackNiche 4.0?",
            ],
            "Eligibility": [
                "Who is allowed to enter?",
                "Am I eligible to join?",
                "Who can apply?",
                "Who can participate?",
            ],
            "Team size": [
                "What is the maximum team size?",
                "How many people per team?",
                "Can I participate solo?",
                "Can we be a team of 5?",
            ],
            "Schedule": [
                "When does the event start?",
                "What is the timetable?",
                "When was HackNiche held?",
            ],
            "Rules": [
                "What are the competition rules?",
                "Can I see the guidelines?",
                "Who owns the code?",
            ],
            "Venue": [
                "Where is the event held?",
                "Where is the location?",
                "Is it offline?",
            ],
        }
        for topic, questions in cases.items():
            for q in questions:
                with self.subTest(q):
                    self.assertEqual((lookup(q) or [None])[0], topic)

    def test_escalate(self):
        for q in [
            "Does the organization provide flights and hotels?",
            "Is this the same as the 2022 version and how do I join?",
            "Do registration fees cover the hotel, or is that a separate rule?",
            "Is the schedule flexible for students with exams during the finale?",
            "Are there different rules for team size if we are an official school club?",
            "Can teammates be from different colleges?",
            "What about that?",
            "Is it allowed?",
            "registration and team size",
            "HackNiche 5.0 dates",
            "2027 registration",
            "next event rules",
            "Can we use AI?",
            "Did my registration go through?",
            "team changes",
            "free food?",
            "???",
        ]:
            with self.subTest(q):
                self.assertIsNone(lookup(q))


class BotTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = patch.object(server, "DB", Path(tmp.name) / "test.sqlite")
        db.start()
        self.addCleanup(db.stop)
        server.initialize()
        http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{http.server_port}"

    def call(self, path, data=None, signature=""):
        req = Request(
            self.base + path,
            None if data is None else json.dumps(data).encode(),
            {"Content-Type": "application/json", "X-Hub-Signature-256": signature},
        )
        try:
            with urlopen(req, timeout=5) as res:
                return res.status, json.load(res)
        except HTTPError as err:
            err.close()
            return err.code, None

    def race(self, route, owners):
        barrier = threading.Barrier(2)

        def action(owner):
            barrier.wait()
            return self.call(
                route, {"id": 1, "owner": owner, "body": "We will check."}
            )[0]

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(action, owners)), [200, 409])

    def test_claim_and_reply(self):
        state = self.call("/ask", {"body": "Can I bring a pet?"})[1]
        self.assertEqual(len(state["people"]), 5)
        self.assertEqual(len(state["tickets"]), 1)
        self.assertEqual(self.call("/claim", {"owner": "Other", "id": 1})[0], 400)
        self.race("/claim", ["Mira", "Dev"])
        winner = self.call("/state")[1]["tickets"][0]["owner"]
        self.assertEqual(
            self.call("/reply", {"owner": "Riya", "id": 1, "body": "oops"})[0], 409
        )
        self.race("/reply", [winner, winner])
        chat = self.call("/state")[1]["messages"]
        self.assertEqual(len(chat), 3)
        self.assertEqual(chat[-1]["sender"], winner)
        self.assertEqual(chat[-1]["body"], "We will check.")

    @patch.dict("os.environ", RELAY_PUBLIC_DEMO="1", WA_SEND="1")
    def test_public_sessions_isolate_private_messages_and_actions(self):
        server.execute("/webhook", [("private", "12345", "Can I bring a pet?")])

        def visit(path, cookie="", data=None):
            req = Request(
                self.base + path,
                None if data is None else json.dumps(data).encode(),
                {"Content-Type": "application/json", "Cookie": cookie},
            )
            with urlopen(req, timeout=5) as res:
                return json.load(res), res.headers.get("Set-Cookie", "").split(";")[0]

        first, cookie = visit("/state")
        self.assertNotIn("Can I bring a pet?", json.dumps(first))
        self.assertTrue(cookie)
        ask, _ = visit("/ask", cookie, {"body": "Can I bring my parrot?"})
        ticket = next(t for t in ask["tickets"] if "parrot" in t["body"])
        self.assertIn("parrot", json.dumps(visit("/state", cookie)[0]))
        second, other = visit("/state")
        self.assertNotEqual(cookie, other)
        self.assertNotIn("parrot", json.dumps(second))
        action = {"owner": "Dev", "id": ticket["id"]}
        with patch.object(server, "flush_outbox") as flush:
            visit("/claim", cookie, action)
            visit("/reply", cookie, {**action, "body": "Demo reply"})
            flush.assert_not_called()
        real = server.execute("/state", {})
        self.assertEqual(len(real["tickets"]), 1)
        self.assertIsNone(real["tickets"][0]["owner"])
        self.assertNotIn("Demo reply", json.dumps(real))
        self.assertEqual(self.call("/ops.json")[0], 403)
        self.assertEqual(self.call("/ops")[0], 403)

    def test_local(self):
        self.assertEqual(self.call("/ask", {"body": "   "})[0], 400)
        state = self.call("/ask", {"body": "Registration"})[1]
        self.assertEqual(state["tickets"], [])
        self.assertEqual(state["messages"][-1]["url"], DEV)
        self.assertIn("closed", state["messages"][-1]["body"])
        with closing(sqlite3.connect(server.DB)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM outbox").fetchone()[0], 0)

    @patch.dict(
        "os.environ",
        WA_RECEIVE="1",
        WA_PHONE_ID="123",
        WA_APP_SECRET="fixture",
        WA_VERIFY_TOKEN="fixture",
    )
    def test_webhook(self):
        self.assertEqual(
            cloud.challenge(
                {
                    "hub.mode": "subscribe",
                    "hub.verify_token": "fixture",
                    "hub.challenge": "ok",
                },
                "fixture",
            ),
            "ok",
        )
        self.assertIsNone(cloud.challenge({}, ""))
        value = {
            "metadata": {"phone_number_id": "123"},
            "messages": [
                {"id": str(i), "type": "text", "from": "456", "text": {"body": q}}
                for i, q in enumerate(["Team size", "Can I bring a pet?"])
            ],
        }
        data = {"entry": [{"changes": [{"value": value}]}]}
        sig = (
            "sha256="
            + hmac.new(
                b"fixture", json.dumps(data).encode(), hashlib.sha256
            ).hexdigest()
        )
        self.assertEqual(self.call("/webhook", data)[0], 403)
        for _ in range(2):
            self.assertEqual(self.call("/webhook", data, sig)[0], 200)
        state = self.call("/state")[1]
        self.assertEqual(state["messages"], [])
        self.assertEqual(len(state["tickets"]), 1)
        self.call("/claim", {"owner": "Dev", "id": 3})
        self.call("/reply", {"owner": "Dev", "id": 3, "body": "Checking."})
        with closing(sqlite3.connect(server.DB)) as db:
            rows = db.execute(
                "SELECT recipient,body FROM outbox ORDER BY id"
            ).fetchall()
        self.assertEqual(len(rows), 3)
        self.assertIn(DEV, rows[0][1])
        self.assertEqual(rows[-1][0], "456")
        self.assertIn("Checking.", rows[-1][1])

    @patch.object(server, "PREVIEW", True)
    def test_preview(self):
        self.assertTrue(self.call("/state")[1]["preview"])
        for q, expected in [
            ("Who are the sponsors of HackNiche 5.0?", "Vartul"),
            ("what are the steps to register", "team admin"),
            ("Why not Devfolio?", "verified 5.0 registration link"),
            ("Are registrations open for 5.0?", "4.0 example"),
            ("What are the dates of HackNiche5.0?", "5.0 dates are unconfirmed"),
            ("When is round 1 for HackNiche 5.0?", "10:30 am"),
            ("and round 2?", "1:30 pm"),
            ("Team size", "2–4"),
            ("what about five?", "outside"),
            ("Prizes", "₹50,000"),
            ("and second place?", "₹30,000"),
            ("Is this sample data?", "4.0 examples"),
        ]:
            with self.subTest(q):
                state = self.call("/ask", {"body": q})[1]
                message = state["messages"][-1]
                self.assertIn(expected, message["body"])
                self.assertIn("4.0", message["body"])
                self.assertTrue(message["url"].startswith("https://"))
                self.assertEqual(state["tickets"], [])
        for q in [
            "How do I register for HackNiche 6.0?",
            "Did I register on Devfolio?",
        ]:
            message = self.call("/ask", {"body": q})[1]["messages"][-1]
            self.assertIn("saved for review", message["body"])

    @patch.object(server, "PREVIEW", True)
    @patch.dict(
        "os.environ", WA_RECEIVE="1", WA_PHONE_ID="123", WA_APP_SECRET="fixture"
    )
    def test_preview_whatsapp(self):
        questions = [
            "what are the steps to register for HackNiche 5.0",
            "and the cutoff?",
            "Did my registration go through?",
        ]
        value = {
            "metadata": {"phone_number_id": "123"},
            "messages": [
                {"id": str(i), "type": "text", "from": "456", "text": {"body": q}}
                for i, q in enumerate(questions)
            ],
        }
        payload = {"entry": [{"changes": [{"value": value}]}]}
        sig = (
            "sha256="
            + hmac.new(
                b"fixture", json.dumps(payload).encode(), hashlib.sha256
            ).hexdigest()
        )
        for _ in range(2):
            self.assertEqual(self.call("/webhook", payload, sig)[0], 200)
        state = self.call("/state")[1]
        self.assertEqual(state["messages"], [])
        self.assertEqual([t["body"] for t in state["tickets"]], questions[-1:])
        ticket = {"owner": "Dev", "id": state["tickets"][0]["id"]}
        self.assertEqual(self.call("/claim", ticket)[0], 200)
        self.assertEqual(
            self.call("/reply", {**ticket, "body": "Checking now."})[0], 200
        )
        with closing(sqlite3.connect(server.DB)) as db:
            rows = db.execute(
                "SELECT recipient,body FROM outbox ORDER BY id"
            ).fetchall()
        self.assertEqual(len(rows), 4)
        self.assertIn("team admin", rows[0][1])
        self.assertIn("guide.devfolio.co", rows[0][1])
        self.assertIn("18 March", rows[1][1])
        self.assertIn("saved for review", rows[2][1])
        self.assertIn("Checking now.", rows[3][1])
        sent = []

        def transport(req, timeout):
            sent.append(json.loads(req.data))
            return io.BytesIO(b'{"messages":[{"id":"mock"}]}')

        for recipient, text in rows:
            cloud.send("123", recipient, text, "v1.0", "fixture", transport)
        self.assertEqual([msg["to"] for msg in sent], ["456"] * 4)
        for msg in sent[:2]:
            self.assertIn("4.0", msg["text"]["body"])
        self.assertIn("saved for review", sent[2]["text"]["body"])
        self.assertIn("Checking now.", sent[3]["text"]["body"])

    def test_send_mock(self):
        def transport(req, timeout):
            self.assertTrue(req.full_url.endswith("/123/messages"))
            self.assertEqual(json.loads(req.data)["text"]["body"], "test")
            return io.BytesIO(b'{"messages":[{"id":"mock"}]}')

        self.assertEqual(
            cloud.send("123", "456", "test", "v1.0", "fixture", transport), "mock"
        )

    def inbound(self, rows):
        messages = [
            {"id": key, "from": sender, "type": "text", "text": {"body": body}}
            for key, sender, body in rows
        ]
        value = {"metadata": {"phone_number_id": "123"}, "messages": messages}
        payload = {"entry": [{"changes": [{"value": value}]}]}
        sig = (
            "sha256="
            + hmac.new(
                b"fixture", json.dumps(payload).encode(), hashlib.sha256
            ).hexdigest()
        )
        self.assertEqual(self.call("/webhook", payload, sig)[0], 200)

    @patch.object(server, "PREVIEW", True)
    @patch.dict(
        "os.environ", WA_RECEIVE="1", WA_PHONE_ID="123", WA_APP_SECRET="fixture", WA_GROUP_DEMO="1"
    )
    def test_mixed_load(self):
        from time import perf_counter

        barrier = threading.Barrier(2, timeout=8)
        ads = [
            "Buy now free cash",
            "Harassment! buy now free cash",
            "Join my telegram group for leaked exam questions",
            "Unsafe! Guaranteed 10x returns",
            "Win a free iphone click here",
        ]
        unknown = "Can teammates be from different colleges?"

        def flood(i):
            rows = [
                (f"junk-{i}-{n}", str(100 + n), ads[n % len(ads)]) for n in range(20)
            ]
            self.inbound(rows)
            self.inbound(rows)

        def participant(i):
            sender = str(200 + i % 10)
            rows = [(f"p-{i}", sender, "Team size" if i < 10 else unknown)]
            if i == 13:
                rows.append(("urgent", "311", "Someone asked for my OTP"))
            self.inbound(rows)

        def client(fn):
            times = []
            for wave in range(20):
                barrier.wait()
                start = perf_counter()
                fn(wave)
                times.append((perf_counter() - start) * 1000)
            return times

        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(client, fn) for fn in (flood, participant)]
            _, latencies = [job.result() for job in jobs]
        state = self.call("/state")[1]
        with closing(sqlite3.connect(server.DB)) as db:
            self.assertEqual(
                db.execute("SELECT count(external) FROM messages").fetchone()[0], 421
            )
            posts = db.execute("SELECT body FROM group_posts").fetchall()
            self.assertEqual(len(posts), 11)
            self.assertEqual(posts.count((unknown,)), 10)
            self.assertEqual(sum(body.startswith("Priority") for body, in posts), 1)
            for n in range(10):
                messages = db.execute(
                    "SELECT body FROM outbox WHERE recipient=? ORDER BY id",
                    (str(200 + n),),
                ).fetchall()
                self.assertEqual(len(messages), 2)
                self.assertIn("2–4", messages[0][0])
                self.assertIn("saved for review", messages[1][0])
            self.assertEqual(
                db.execute(
                    "SELECT sum(copies) FROM intake WHERE held IS NOT NULL"
                ).fetchone()[0],
                400,
            )
        self.assertEqual(state["filtered"], 20)
        self.assertEqual(len(state["tickets"]), 11)
        self.assertTrue(state["tickets"][0]["priority"])
        self.assertEqual([t["body"] for t in state["tickets"][1:]], [unknown] * 10)
        print(
            f"Mixed load: 20 genuine requests, median {statistics.median(latencies):.1f} ms, max {max(latencies):.1f} ms"
        )
        self.assertLess(max(latencies), 2000)

    @patch.dict(
        "os.environ", WA_RECEIVE="1", WA_PHONE_ID="123", WA_APP_SECRET="fixture"
    )
    def test_text_challenge(self):
        self.inbound([("a", "11", "Team size"), ("b", "22", "Prizes")])
        self.inbound(
            [("c", "22", "Who are the organizers?"), ("d", "11", "Ask an organizer")]
        )
        (t,) = self.call("/state")[1]["tickets"]
        self.assertEqual(t["body"], "Team size")
        action = {"owner": "Mira", "id": t["id"]}
        self.assertEqual(self.call("/claim", action)[0], 200)
        self.inbound([("d", "11", "Ask an organizer"), ("e", "11", "Human")])
        self.assertEqual(len(self.call("/state")[1]["tickets"]), 1)
        self.assertEqual(self.call("/reply", {**action, "body": "Test reply"})[0], 200)
        with closing(sqlite3.connect(server.DB)) as db:
            rows = db.execute(
                "SELECT recipient,body FROM outbox ORDER BY id"
            ).fetchall()
        self.assertIn("Devfolio", rows[0][1])
        self.assertIn("Synapse", rows[2][1])
        self.assertEqual(rows[-1][0], "11")
        self.assertIn("Test reply", rows[-1][1])
        self.inbound([("f", "33", "Team size")])
        with patch("server.time.time", return_value=time.time() + 901):
            self.inbound([("g", "33", "Human")])
        self.assertEqual(len(self.call("/state")[1]["tickets"]), 1)
