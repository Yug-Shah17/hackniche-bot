"""Replay synthetic moderation examples without sending messages or touching SQLite."""

from collections import Counter
from pathlib import Path

from moderation import PRIORITY, screen


def check(filename):
    counts = Counter()
    seen = set()
    for line in Path(__file__).with_name(filename).read_text().splitlines():
        proposed, expected, text = line.split("\t")
        assert proposed in {"priority", "pass", "filtered"}
        assert expected in {"priority", "pass", "filtered"}
        assert text and text not in seen
        seen.add(text)
        flag = screen(text)
        actual = "priority" if flag == PRIORITY else "filtered" if flag else "pass"
        counts[expected, actual] += 1
        if actual != expected:
            print(f"{expected} -> {actual} | {text}")
    print(
        f"{sum(n for (label, result), n in counts.items() if label == result)}/{len(seen)} matched"
    )
    print(dict(counts))


if __name__ == "__main__":
    for name in ("pi-inbox.tsv", "pi-pairs.tsv"):
        print(name)
        check(name)
