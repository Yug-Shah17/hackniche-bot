"""Explore sender limits on off-topic traffic without changing the live database."""

import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

import server

NOISE = [
    "Suggest a movie for tonight",
    "Which shoes match a blue shirt?",
    "How do I cook pasta?",
    "What is the tallest mountain?",
    "Who painted the Mona Lisa?",
]


def run():
    barrier = Barrier(2, timeout=10)
    question = "Can teammates be from different colleges?"

    def client(spam):
        for wave, text in enumerate(NOISE):
            batch = (
                [(f"junk-{wave}-{i}", str(100 + i), text) for i in range(20)]
                if spam
                else [
                    (f"faq-{wave}", str(200 + wave), "Team size"),
                    (f"query-{wave}", str(200 + wave), question),
                ]
            )
            barrier.wait()
            server.execute("/webhook", batch)

    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.object(server, "DB", Path(tmp) / "load.sqlite"),
        patch.object(server, "PREVIEW", True),
    ):
        server.initialize()
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(client, [True, False]))
        state = server.execute("/state", {})
        genuine = sum(t["body"] == question for t in state["tickets"])
        print(
            "Genuine tickets",
            genuine,
            "unrelated tickets",
            len(state["tickets"]) - genuine,
            "held",
            state["filtered"],
        )
        assert genuine == 5


if __name__ == "__main__":
    run()
