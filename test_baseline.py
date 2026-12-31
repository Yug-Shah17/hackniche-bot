import unittest
from unittest.mock import patch

import baseline


class EvidenceTests(unittest.TestCase):
    def fixture(self):
        sources = baseline.citations()
        return [
            {
                "category": category,
                "expected": expected,
                "intent": intent,
                "evidence": sources.get(expected, []),
                "turns": [
                    f"fixture {i} step {n}"
                    for n in range(2 if category == "followup" else 1)
                ],
            }
            for i, (category, expected, intent) in enumerate(baseline.SPEC)
        ]

    def test_coverage(self):
        cases = self.fixture()
        baseline.validate_cases(cases)
        self.assertEqual(len(cases), 60)
        self.assertEqual(sum(len(row["turns"]) for row in cases), 70)
        self.assertEqual(len({row["expected"] for row in cases[:20]}), 17)
        self.assertTrue(all(row["evidence"] for row in cases[:30]))

    def test_invalid_evidence(self):
        for pos, field, value in [
            (0, "expected", "priority"),
            (20, "turns", ["unfinished"]),
            (3, "evidence", []),
            (45, "turns", ["fixture 0 step 0"]),
        ]:
            cases = self.fixture()
            cases[pos][field] = value
            with self.assertRaises(ValueError):
                baseline.validate_cases(cases)

    def test_known_cannot_be_blind(self):
        cases = self.fixture()
        cases[7]["turns"] = ["Already Seen!"]
        with (
            patch.object(baseline, "known", return_value={"already seen"}),
            self.assertRaisesRegex(ValueError, "repeated"),
        ):
            baseline.validate_cases(cases)

    def test_invalid_batch(self):
        with self.assertRaises(ValueError):
            baseline.validate_batch({}, 0)
        with self.assertRaisesRegex(ValueError, "Turn count"):
            baseline.validate_batch(
                {str(i): f"synthetic case {i}" for i in range(1, 11)}, 20
            )

    def test_holdout_is_never_submitted_to_router(self):
        with patch.object(baseline, "decide", wraps=baseline.decide) as router:
            totals, _ = baseline.measure()
        self.assertEqual(sum(totals.values()), 60)
        self.assertEqual(router.call_count, 60)
        existing = baseline.known()
        self.assertTrue(
            all(
                baseline.normalize(call.args[0]) in existing
                for call in router.call_args_list
            )
        )
