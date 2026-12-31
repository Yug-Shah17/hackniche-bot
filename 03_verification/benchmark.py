"""Compare both routers on a fixed, separate set of text questions."""

from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter

from routing import decide
from semantic import index


def run(filename):
    if index() is None:
        raise RuntimeError("Use the model environment to run this comparison.")
    durations = []
    counts = [Counter(), Counter()]
    for line in Path(__file__).with_name(filename).read_text().splitlines():
        expected, question = line.split("\t")
        start = perf_counter()
        _, info = decide(question)
        durations.append(1000 * (perf_counter() - start))
        for counter, actual in zip(
            counts, [info["baseline"], info["topic"]], strict=True
        ):
            if not actual:
                counter[
                    "abstained correctly" if expected == "UNKNOWN" else "missed"
                ] += 1
            else:
                counter[
                    "correct answers" if actual == expected else "wrong answers"
                ] += 1
        if (
            info["topic"] != info["baseline"]
            or (info["topic"] or "UNKNOWN") != expected
        ):
            print(
                question,
                expected,
                info["baseline"],
                info["topic"],
                [x["score"] for x in info.get("matches", [])],
            )
    print(filename, "Baseline", counts[0], "Hybrid", counts[1])
    print("Warm median, milliseconds", round(median(durations), 1))


if __name__ == "__main__":
    for name in ("independent.tsv", "holdout.tsv"):
        run(name)
