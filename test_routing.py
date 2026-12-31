"""Reviewed natural-language cases, including unsupported requests."""

import unittest
from pathlib import Path

from faq import lookup


class RoutingTests(unittest.TestCase):
    def test_reviewed_questions(self):
        cases = Path(__file__).with_name("03_verification") / "questions.tsv"
        for row in cases.read_text().splitlines():
            expected, question = row.split("\t")
            with self.subTest(question):
                answer = lookup(question)
                if expected == "UNKNOWN":
                    self.assertIsNone(answer)
                else:
                    self.assertIsNotNone(answer)
                    self.assertEqual(answer[0], expected)
                    self.assertTrue(answer[3].startswith("https://"))
                    self.assertTrue(answer[4])

    def test_profile_identity(self):
        for query, person in [
            ("Who heads development at GDG?", "Jainam Gala"),
            ("Who leads the GDG club?", "Vanshita Shah"),
            ("I need the co-lead's directory info.", "Chintan Dodia"),
            ("Who handles ML at the club?", "Pranay Khandagle"),
        ]:
            with self.subTest(query):
                self.assertIn(person, lookup(query)[2])
