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

    def test_typo_in_team_size_and_nearby_questions(self):
        for question in ("max and min team siize.", "max and min team size."):
            with self.subTest(question=question):
                answer, info = server.resolve(question, {})
                self.assertEqual(info["topic"], "Team size")
                self.assertIsNotNone(answer)
                self.assertIn("2–4", answer[2])
                self.assertIn("4.0", answer[2])
                self.assertTrue(answer[3].startswith("https://"))
        self.assertIsNone(server.resolve("What is the upload siize limit?", {})[0])

    def test_priority_and_product_descriptions(self):
        for message in [
            "Smoke pouring out of the charging board by the stage",
            "Someone keeps touching me after I asked him to stop",
            "We need a medic my friend is struggling to breathe",
        ]:
            with self.subTest(message):
                self.assertEqual(self.ask(message)["decision"]["route"], "Priority")
        for message in [
            "Our hack detects smoke near sockets",
            "Our app monitors breathing",
        ]:
            self.assertNotEqual(self.ask(message)["decision"]["route"], "Priority")

    def test_archive_boundary_and_followup(self):
        for q in ["What about the opening date?", "When was the closing date?"]:
            answer, info = server.resolve(q, {})
            self.assertEqual(info["route"], "Clarify")
            self.assertIn("registration", answer[2])
        registration = server.compare(
            {
                "turns": [
                    "When did registations close for the March one?",
                    "What about the opening date?",
                ]
            }
        )
        self.assertEqual(registration["current"].get("topic"), "Registration")
        self.assertIn("24 February", registration["current"]["body"])
        for q in [
            "When will registrations open for the upcoming March edition?",
            "When did registrations close for the March workshop?",
            "What is the weighting for each judging criterion?",
            "When will u guys declare the shortlst for the upcoming edition?",
            "How much weight was innovation given in the judging rubric?",
            "What percent is allocated to feasibility in scoring?",
            "Can we get a hotel near the venue for the previous hack?",
        ]:
            with self.subTest(q):
                self.assertIsNone(server.resolve(q, {})[0])
        for q, topic in [
            ("Which city hosted the previous hack?", "Venue"),
            (
                "How many teams made the cut for the offline hack in March?",
                "Participation",
            ),
            ("How big was the largest squad at the previous edition?", "Team size"),
        ]:
            with self.subTest(q):
                self.assertEqual(self.ask(q)["current"].get("topic"), topic)
        result = server.compare(
            {"turns": ["Registration deadline", "What about the opening date?"]}
        )
        self.assertEqual(result["current"]["topic"], "Registration")
        self.assertIn("24 February", result["current"]["body"])

    def test_edition_and_qualification_boundaries(self):
        for question, topic in [
            (
                "How many judging rounds did the teams have on campus at HackNiche 4.0?",
                "Evaluation rounds",
            ),
            ("At HackNiche 4 did shortlisted teams sign an NDA?", "Rules"),
            ("Could 5 of us have entered as a single grp at HackNiche 4?", "Team size"),
        ]:
            with self.subTest(question):
                result = self.ask(question)["current"]
                self.assertEqual(result.get("topic"), topic)
                self.assertEqual(result["url"], routing.FACTS[topic][3])
        for question in [
            "Is the HackNiche 5.0 venue finalised yet? Which campus?",
            "Is this year's team size confirmed yet?",
            "Which wifi provider did the 4.0 venue use?",
            "Is HackNiche 5.0 officially scheduled for April?",
        ]:
            with self.subTest(question):
                self.assertIsNone(server.resolve(question, {})[0])
        self.assertEqual(
            self.ask("Can I still do it now?")["decision"]["route"], "Clarify"
        )

    def test_distinguish_solicitation_and_reports(self):
        for q, route in [
            ("Buy followers for Instagram, DM for rates", "Filtered"),
            ("Someone sent me a link to buy followers, DM for rates", "Priority"),
            ("Is promoting my hackathon project on Instagram allowed?", "Organizer"),
        ]:
            with self.subTest(q):
                self.assertEqual(self.ask(q)["decision"]["route"], route)

    def test_conversational_english(self):
        cases = [
            (
                "Is this open to undergrads outside engineering?",
                "Eligibility",
                "undergraduate",
            ),
            ("Which part of Mumbai was the hack held in?", "Venue", "Vile Parle"),
            (
                "Does everyone get a cert even if they don't place?",
                "Certificates",
                "participants",
            ),
            (
                "How many times do the judges come around on campus?",
                "Evaluation rounds",
                "two judging",
            ),
            ("Will shortlisted students need to sign any papers?", "Rules", "NDA"),
            ("How big is the first prize in rupees?", "Prizes", "50,000"),
        ]
        for question, topic, detail in cases:
            with self.subTest(question):
                result = self.ask(question)["current"]
                self.assertEqual(result.get("topic"), topic)
                self.assertIn(detail, result["body"])
                self.assertIn("4.0", result["body"])
                self.assertEqual(result["url"], routing.FACTS[topic][3])
        turns = [
            "What is the max size of a team?",
            "Could we squeeze in a fifth person?",
        ]
        answer = server.compare({"turns": turns})["current"]
        self.assertIn("outside", answer["body"])
        self.assertEqual(
            self.ask("Is that the cut off?")["decision"]["route"], "Clarify"
        )

    def test_uncovered_conditions_stay_unanswered(self):
        for question in [
            "Can postgrads outside engineering enter?",
            "Will shortlisted students need their parents to sign papers?",
            "Can we get a replacement printed cert?",
            "Can our fifth person be a faculty mentor?",
            "Is the first prize after taxes?",
        ]:
            with self.subTest(question):
                self.assertIsNone(server.resolve(question, {})[0])

    def test_english_archive_details(self):
        for text, topic, detail in [
            ("How many cash prize positions were there?", "Winners", "three"),
            ("How many winning places receive cash prizes?", "Winners", "three"),
            (
                "Do all attendees get participation certificates and swag?",
                "Certificates",
                "participants",
            ),
            (
                "How many judging rounds take place on site at the venue?",
                "Evaluation rounds",
                "two judging",
            ),
            ("Is a single-person entry permitted?", "Team size", "Solo"),
            ("Which student clubs organized HackNiche?", "Organizers", "DJSCE Synapse"),
            ("Which clubs organised the hackathon?", "Organizers", "GDG DJSCE"),
            ("Who ran the previous edition?", "Organizers", "GDG DJSCE"),
            (
                "What is the prize for second place?",
                "Prizes",
                "Second place was listed at ₹30,000",
            ),
            (
                "How much does 3rd place get?",
                "Prizes",
                "Third place was listed at ₹20,000",
            ),
        ]:
            with self.subTest(text):
                fact, _ = server.resolve(text, {})
                self.assertEqual(fact and fact[0], topic)
                self.assertIn(detail, fact[2])
                self.assertIn("4.0", fact[2])
                self.assertEqual(fact[3:], routing.FACTS[topic][3:])

    def test_deadlines_and_unsupported_details(self):
        for text in ("Is there a deadline?", "When is the deadline?", "Deadline?"):
            with self.subTest(text):
                fact, info = server.resolve(text, {})
                self.assertEqual(info["route"], "Clarify")
                self.assertIn("submission", fact[2])
        for text in ("Who won second prize?", "What is the second prize after taxes?"):
            self.assertIsNone(server.resolve(text, {})[0])
        result = server.compare(
            {"turns": ["How do I register?", "When is the deadline?"]}
        )
        self.assertEqual(result["current"]["topic"], "Registration")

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
