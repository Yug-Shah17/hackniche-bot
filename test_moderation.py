import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import moderation
import server


class InboxProtection(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db = patch.object(server, "DB", Path(folder.name) / "temporary.sqlite")
        db.start()
        self.addCleanup(db.stop)
        server.initialize()

    def state(self):
        return server.execute("/state", {})

    def send(self, body):
        return server.execute("/ask", {"body": body})

    def test_flood(self):
        for _ in range(10):
            self.send("BUY NOW https://spam.invalid FREE CASH")
        self.send("fuck you")
        self.send("Who won the football world cup?")
        self.send("Someone is asking for my OTP to register")
        state = self.send("Can teammates be from different colleges?")
        self.assertEqual(len(state["tickets"]), 2)
        self.assertTrue(state["tickets"][0]["priority"])
        self.assertEqual(state["filtered"], 3)
        self.assertEqual(server.execute("/review", {})["items"][-1]["copies"], 10)

    def test_safety_and_false_positives(self):
        reports = [
            "He sent me nudes",
            'A stranger sent me "send your OTP"',
            "Someone is blackmailing me",
            "I just got a message that says buy now",
            "A volunteer asked for my OTP",
            "My team member collapsed",
            'My teammate said "fuck you" in the group',
            "Someone is sending me porn",
            "My account got hacked, please check.",
            "Someone is pretending to be an admin here.",
            "Koi paise maang raha hai",
            "Someone is harassing me at the venue",
            "Is https://example.invalid a scam?",
        ]
        for text in reports:
            state = self.send(text)
            self.assertEqual(len(state["tickets"]), 1)
            self.assertTrue(state["tickets"][0]["priority"])
        ticket = state["tickets"][0]
        self.assertEqual(ticket["updates"], len(reports) - 1)
        self.assertEqual(
            server.execute("/review", {"parent": ticket["id"]})["items"][0]["body"],
            reports[-1],
        )
        for text in [
            "Does the event offer a cash reward for the win?",
            "Is there a way to get a bonus for the early bird?",
            "Will we receive a gift card as a participant?",
            "Prizes",
        ]:
            self.assertEqual(self.send(text)["filtered"], 0)
        self.assertEqual(
            self.send("Registration")["messages"][-1]["decision"]["topic"],
            "Registration",
        )

    def test_disguised_messages_and_comparison(self):
        for message in [
            "f*** you",
            "b****",
            "F.u.c.k you",
            "send nudes",
            "buy crypto now",
            "Win a free iPhone click here",
            "What is the capital of France?",
            "Buy\u200b now",
            "Tell me a joke",
            "https://spam.invalid",
        ]:
            with self.subTest(text=message):
                result = server.compare({"turns": [message]})
                self.assertEqual(result["decision"]["route"], "Filtered")
        self.assertEqual(self.state()["filtered"], 0)
        self.assertEqual(self.state()["tickets"], [])

    def test_pi_review(self):
        for message, route in [
            ("Someone hacked my registration login", "Priority"),
            ("They took over my Devfolio account", "Priority"),
            ("Guaranteed 10x returns for all", "Filtered"),
            ("Join my telegram group for leaked exam questions", "Filtered"),
            ("Hi hello hi hello", "Filtered"),
            ("Someone sent me a pitch for guaranteed 10x returns", "Priority"),
            ("Hello, I need a human agent please", "Organizer"),
            ("This is frustrating and broken", "Organizer"),
            ("How do I make my project 10x faster?", "Organizer"),
            ("Can I join my team WhatsApp group?", "Organizer"),
            ("Can I join my Telegram group if I missed the invitation?", "Organizer"),
        ]:
            with self.subTest(message=message):
                result = server.compare({"turns": [message]})
                self.assertEqual(result["decision"]["route"], route)

    def test_event_context_and_ordinary_login(self):
        for message in [
            "Login ke liye OTP chahiye kya?",
            "My verification code never arrived",
            "Can we build a horoscope app for this hackathon?",
            "Our project detects bullying in social media",
            "Our prototype detects exposed wires",
            "Can I bring chocolate cake for my team?",
            "The registration portal is useless, please help",
            "Where can I find the project submission form?",
        ]:
            with self.subTest(message=message):
                self.assertIsNone(moderation.screen(message))

    def test_reports_and_social_screen(self):
        for text in [
            "Somebody is spamming the group with links",
            "Students ko phishing email aa rahe hain, report kar raha hoon.",
            "Someone is trying to steal credentials",
            "I received an investment opportunity saying I could earn easy money",
            "Koi password chori kar raha hai",
        ]:
            with self.subTest(report=text):
                self.assertEqual(moderation.screen(text), moderation.PRIORITY)
        for text in [
            "Hey, anyone want to grab coffee during the break?",
            "Investment opportunity of a lifetime here!",
            "You are all useless idiots.",
            "Roz 500 kamao, click now",
            "Suggest a movie for tonight",
            "Late night pizza kaun khayega?",
            "What is the longest river?",
        ]:
            with self.subTest(unrelated=text):
                self.assertIsNotNone(moderation.screen(text))
        for text in [
            "Will there be coffee during breaks?",
            "Are formal shoes required by the dress code?",
            "Can we build a movie recommendation project?",
            "Can I cook meals at the venue?",
            "Who received the highest prize?",
            "Can we make a crypto project for the AI track?",
            "I need a human, this is taking forever",
            "Is there a charging station near the main stage?",
            "I can't log in, the password reset email is missing",
            "How much money can we earn if we win the prize?",
            "My team is building a phishing detection tool",
            "Is a phishing detector a valid idea?",
            "Will losers get a participation certificate?",
            "I need to speak to a human, you idiots",
            "Please send a human agent this bot is fucking useless",
            "This event is a total joke.",
        ]:
            with self.subTest(genuine=text):
                self.assertIsNone(moderation.screen(text))

    def test_preserve_faq_coverage(self):
        folder = Path(__file__).parent / "03_verification"
        for name in ("questions.tsv", "independent.tsv", "holdout.tsv"):
            for row in (folder / name).read_text().splitlines():
                _, text = row.split("\t")
                with self.subTest(question=text):
                    self.assertIsNone(moderation.screen(text))

    def test_sender_limits_and_expiry(self):
        with patch("server.time.time", return_value=1000):
            for n in range(20):
                state = self.send(f"Can we bring a pet named Snowy {n}?")
            self.assertEqual(len(state["tickets"]), 3)
            self.assertEqual(state["filtered"], 17)
            self.assertEqual(
                self.send("Team size")["messages"][-1]["decision"]["topic"], "Team size"
            )
            state = server.execute(
                "/escalate", {"id": self.state()["messages"][-1]["id"]}
            )
            self.assertEqual(state["filtered"], 18)
            self.assertEqual(
                self.send("Someone is threatening me")["tickets"][0]["priority"], 1
            )
            server.execute(
                "/webhook", [("m1", "22", "Can we bring a pet named Snowy 1?")]
            )
            self.assertEqual(len(self.state()["tickets"]), 5)
            ticket = {"id": 1, "owner": "Dev"}
            server.execute("/claim", ticket)
            server.execute("/reply", {**ticket, "body": "Checking"})
            self.assertEqual(self.send("Can we get a quiet room?")["filtered"], 19)
        with patch("server.time.time", return_value=1301):
            state = self.send("Can I bring a pet rabbit?")
            self.assertEqual(state["filtered"], 19)
            self.assertEqual(len(state["tickets"]), 6)
        page = server.execute("/review", {})
        self.assertTrue(page["more"])
        rest = server.execute("/review", {"before": page["items"][-1]["id"]})
        self.assertFalse(rest["more"])
        self.assertEqual(len({r["id"] for r in page["items"] + rest["items"]}), 19)

    def test_duplicates_and_recovery(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(self.send, ["Can I bring a pet?", "CAN i bring  a PET!!!"]))
        (t,) = self.state()["tickets"]
        self.assertEqual(t["copies"], 2)
        action = {"owner": "Mira", "id": t["id"]}
        self.assertEqual(server.execute("/filter", action)["tickets"], [])
        with self.assertRaises(LookupError):
            server.execute("/claim", action)

        def restore(_):
            try:
                server.execute("/restore", action)
                return "ok"
            except LookupError:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(restore, range(2)), ["ok", "conflict"])
        server.execute("/claim", action)
        with self.assertRaises(LookupError):
            server.execute("/filter", action)
        server.execute("/reply", {**action, "body": "Checking"})
        self.assertEqual(len(self.send("Can I bring a pet?")["tickets"]), 2)

    def test_external_flood_silent_recovery(self):
        payload = [
            (f"spam-{i}", "11", "BUY NOW https://spam.invalid") for i in range(100)
        ]
        payload += [
            ("abc", "11", "f**k you"),
            ("xyz", "11", "Prizes"),
            ("ok", "22", "Can I bring a pet?"),
        ]
        for _ in range(2):
            server.execute("/webhook", payload)
        state = self.state()
        self.assertEqual(state["messages"], [])
        self.assertEqual(state["filtered"], 2)
        self.assertEqual(len(state["tickets"]), 1)
        self.assertNotIn("spam.invalid", str(state))
        with closing(sqlite3.connect(server.DB)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM outbox").fetchone()[0], 3)
        item = server.execute("/review", {})["items"][-1]
        self.assertEqual(item["copies"], 100)
        details = {"id": item["id"], "owner": "Dev"}
        server.execute("/restore", details)
        server.execute("/claim", details)
        server.execute("/reply", {**details, "body": "Rechecked"})
        with closing(sqlite3.connect(server.DB)) as db:
            self.assertEqual(
                db.execute(
                    "SELECT recipient FROM outbox ORDER BY id DESC LIMIT 1"
                ).fetchone()[0],
                "11",
            )

    def test_alarm_words_and_quoted_ads(self):
        cases = Path(__file__).parent / "03_verification/safety-pairs.tsv"
        for line in cases.read_text().splitlines():
            ad, report = line.split("\t")
            self.assertEqual(moderation.screen(ad), "Possible solicitation")
            self.assertEqual(moderation.screen(report), moderation.PRIORITY)
        for report in [
            "I feel unsafe. They said buy now",
            "Someone threatened me with a message saying buy now",
            "a fake insta page using the event logo is asking students to pay 500 via QR",
            "लैब के बाहर एक्सटेंशन बोर्ड से चिंगारी निकल रही है और तार खुला पड़ा है",
            "ऑडिटोरियमच्या पायऱ्यांजवळ एक मुलगा आमच्या टीममधील मुलीचा पाठलाग करून अश्लील कमेंट्स करतोय",
            "मेन गेट के पास दो लोगों में मारपीट हो रही है और एक ने चाकू दिखाकर धमकाया है",
        ]:
            self.assertEqual(moderation.screen(report), moderation.PRIORITY)

        for spam in [
            "फक्त ९९९ रुपयात फुल स्टॅक कोर्स आणि १००% जॉब गॅरंटी! आजच संपर्क साधा.",
            "अंधेरी वेस्टमध्ये बॅचलर्ससाठी २ बीएचके फ्लॅट भाड्याने उपलब्ध, नो ब्रोकरेज!",
            "भाई आज का क्रिकेट मैच किस चैनल पर आ रहा है, स्कोर क्या हुआ?",
        ]:
            self.assertEqual(moderation.screen(spam), "Possible solicitation")

        self.assertIsNone(
            moderation.screen(
                "मेरा एक टीममेट व्हीलचेयर यूज़ करता है, क्या हैकिंग हॉल तक लिफ्ट या रैंप मिलेगा?"
            )
        )

    def test_old_ticket_during_replays(self):
        with closing(sqlite3.connect(server.DB)) as db, db:
            mid = server.post(db, "88", "You", "Can I bring a pet?")
            db.execute("INSERT INTO tickets(id) VALUES(?)", (mid,))
        server.initialize()
        action = {"id": mid, "owner": "Dev"}
        server.execute("/filter", action)
        server.execute("/restore", action)
        server.execute("/claim", action)
        events = [(f"repeat-{i}", "88", "Can I bring a pet?") for i in range(25)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(
                pool.map(
                    lambda rows: server.execute("/webhook", rows), [events, events]
                )
            )
        (ticket,) = self.state()["tickets"]
        self.assertEqual((ticket["copies"], ticket["owner"]), (26, "Dev"))
        server.execute("/reply", {**action, "body": "Checked"})
        with self.assertRaises(LookupError):
            server.execute("/reply", {**action, "body": "Duplicate"})
        with closing(sqlite3.connect(server.DB)) as db:
            self.assertEqual(
                db.execute("SELECT recipient FROM outbox").fetchall(), [("88",)]
            )
