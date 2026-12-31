"""On-site sessions from GDG's annual report, pp. 17 and 19."""

import re
from dataclasses import dataclass

from matching import prepare

TIMES = {
    ("Mentoring", 1): "25 March, 7:00 pm",
    ("Mentoring", 2): "26 March, 1:00 am",
    ("Judging", 1): "26 March, 10:30 am to noon",
    ("Results", 1): "26 March, 12:30 pm",
    ("Judging", 2): "26 March, 1:30 pm",
}


@dataclass(frozen=True)
class Session:
    kind: str = ""
    number: int = 0

    @property
    def label(self):
        title = self.kind or "On-site"
        which = f"round {self.number}" if self.number else "rounds"
        return f"GDG report · {title} {which}, pp. 17 & 19"

    def describe(self):
        lines = ["HackNiche 4.0 · March 2026 (IST)"]
        for (kind, number), slot in TIMES.items():
            if self.number and self.number != number:
                continue
            if (
                self.kind
                and self.kind != kind
                and not (self.kind == "Judging" and kind == "Results")
            ):
                continue
            name = (
                "Round 1 judging results"
                if kind == "Results"
                else f"{kind} round {number}"
            )
            lines.append(f"{name} — {slot}")
        return "\n".join(lines)


# The previous reply's human-readable citation identifies the last session.
CONTEXTS = {
    s.label: s
    for s in (
        Session(kind, n)
        for kind in ("", "Mentoring", "Judging", "Results")
        for n in (0, 1, 2)
    )
}
TYPES = {
    "Mentoring": {"mentor", "mentors", "mentoring", "mentorship", "mentorships"},
    "Judging": {
        "judging",
        "evaluation",
        "evaluations",
        "judgement",
        "judgment",
        "judges",
    },
    "Results": {"result", "results"},
}
NUMBERS = {1: {"1", "one", "first", "1st"}, 2: {"2", "two", "second", "2nd"}}
TIME_WORDS = "when date dates time times timings timing schedule timeline day start starts started begin begins happen happens happened hapen hapens commence announced take took held"
TIMING = set(TIME_WORDS.split())
CONNECTORS = """what which is was are were will would does did do be on at in of for from
the a an it its s this that those these they their there both each every all just only
and about how please can could you tell give me show share know have access to sure
dont don t really check again confirm place scheduled set going exact respective
hackniche event hackathon 4.0 2026 on site offline slot slots round rounds"""
FILLER = set(CONNECTORS.split())
ALLOWED = FILLER | TIMING | set.union(*TYPES.values()) | set.union(*NUMBERS.values())


def round_request(question, last_label=None):
    """Parse time requests only. Leave counts, exceptions and unknown dates to the caller."""
    q = prepare(re.sub(r"\b(?:r|rnd|round)\s*([12])\b", r"round \1", question))
    words = set(q.split())
    if not words or words - ALLOWED:
        return None
    previous = CONTEXTS.get(last_label)
    numbers = [n for n, terms in NUMBERS.items() if words & terms]
    kinds = [name for name, terms in TYPES.items() if words & terms]
    if len(kinds) > 1 and set(kinds) != {"Results", "Judging"}:
        return None
    numbered = bool(numbers)
    explicit = bool(words & {"round", "rounds"} or kinds)
    if not explicit and not previous:
        return None
    if not (numbered or words & TIMING or (previous and kinds)):
        return None
    # A new question specifically about the whole event supersedes round context.
    if not explicit and words & {"event", "hackathon", "hackniche"}:
        return None
    if not explicit and words <= {"1", "2"}:
        return None
    kind = kinds[-1] if kinds else ""
    number = numbers[0] if len(numbers) == 1 else 0
    if previous and not words & {"both", "every", "all", "each", "rounds"}:
        if not numbers and (not explicit or kinds or not words & TIMING):
            number = previous.number
        if not explicit:
            kind = previous.kind
    if kind == "Results" and number != 1:
        return None
    return Session(kind, number)
