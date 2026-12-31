"""Score the exposed language_v1 development set through preview moderation and routing."""

from collections import Counter
from pathlib import Path

import routing
import server

DETAILS = (
    "2–4",
    "Sanghvi",
    "free",
    "Vartul",
    "undergraduate",
    "25 March;26 March",
    "participants;certificates",
    "machine learning;web app",
    "39 teams",
    "innovation;impact",
    "Sanghvi",
    "2–4",
    "free",
    "undergraduate",
    "25 March;26 March",
    "Vartul",
    "GDG DJSCE;Synapse",
    "30,000",
    "résumé screening;offline build",
    "participants;certificates",
    "18 March;11:59 pm",
    "2–4",
    "Vile Parle",
    "Vartul",
    "50,000",
    "undergraduate",
    "25 March;26 March",
    "NDA;waiver",
    "machine learning;web app",
    "innovation;impact",
    "Devfolio|18 March;11:59 pm",
    "2–4|Solo",
    "50,000|20,000",
    "Vartul|ETTaRRA;Red Bull",
    "25 March|26 March;10:15 am",
    "Sanghvi|offline",
    "free|Sanghvi",
    "Two stages|résumé screening",
    "2–4|Vartul",
    "winners;certificates|participants;certificates",
) + ("?",) * 10


def score():
    if not server.PREVIEW:
        raise ValueError("Requires the preview router")
    lines = Path(__file__).with_name("language_v1.txt").read_text().splitlines()
    return evaluate(lines, DETAILS)


def spot():
    lines, details = [], []
    for line in Path(__file__).with_name("language_spot.txt").read_text().splitlines():
        turns = [turn.split(":", 2) for turn in line.split("|")]
        group = "unsupported" if turns[0][0] == "?" else "supported"
        lines.append("|".join([group] + [f"{topic}:{q}" for topic, _, q in turns]))
        details.append("|".join(detail for _, detail, _ in turns))
    return evaluate(lines, details)


def evaluate(lines, requirements):
    counts = Counter()
    errors = []
    for number, (line, details) in enumerate(zip(lines, requirements, strict=True), 1):
        group, *turns = line.split("|")
        state = {}
        good = True
        for i, (turn, detail) in enumerate(
            zip(turns, details.split("|"), strict=True), 1
        ):
            topic, text = turn.split(":", 1)
            fact, info = server.resolve(text, state)
            state = routing.prior(fact)
            if topic == "?":
                ok = not fact and info["route"] == "Organizer"
            else:
                body = state.get("body", "").casefold()
                expected = routing.FACTS[topic]
                ok = (
                    state.get("topic") == topic
                    and state.get("url") == expected[3]
                    and state.get("label") == expected[4]
                    and "4.0" in body
                    and all(word.casefold() in body for word in detail.split(";"))
                )
            if not ok:
                errors.append((number, i, topic, state.get("topic") or info["route"]))
                good = False
        counts[group] += int(good)
    return dict(counts), errors


if __name__ == "__main__":
    server.PREVIEW = True
    print(score())
    print(spot())
