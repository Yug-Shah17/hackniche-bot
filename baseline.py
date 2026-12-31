"""T2a. Separate known routing data from sealed synthetic evaluation conversations."""

import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

import directory
import faq
import ops
import orchestration as flow
import preview
from rounds import TIMES
from routing import decide
from semantic import index

HERE = Path(__file__).resolve().parent
VERIFY = HERE / "03_verification"
REPORT = VERIFY / "evidence.json"
SEALED = flow.STORE / "sealed.json"

# Each brief specifies the intended answer before the independent writer sees it.
SLOTS = [
    ("Registration", "whether an entry fee was charged"),
    ("Eligibility", "eligibility for undergraduate students"),
    ("Team size", "the smallest team permitted"),
    ("Schedule", "published starting date and time"),
    ("Rules", "shortlisted entrants signing a nondisclosure agreement"),
    ("Venue", "campus or online attendance"),
    ("Prizes", "first place cash"),
    ("Domains", "which technical tracks existed"),
    ("Selection", "how the shortlist was made"),
    ("Certificates", "participation certificates"),
    ("Sponsors", "the main sponsor"),
    ("Winners", "number of prize places, not identities"),
    ("Judging", "how the projects were assessed"),
    ("Evaluation rounds", "number of on-site judging sessions"),
    ("Participation", "number of shortlisted teams"),
    ("Organizers", "which two clubs hosted it"),
    ("About", "what kind of event this was"),
    ("Registration", "application closing time"),
    ("Schedule", "published end time"),
    ("Team size", "maximum teammates including yourself"),
]
FOLLOW = [
    ("Team size", "team limit then whether one can compete alone"),
    ("Registration", "registration method then the cutoff"),
    ("Prizes", "first prize then second place cash"),
    ("Sponsors", "sponsorship then the title sponsor"),
    ("Round schedule", "first judging time then second judging time"),
    ("Round schedule", "second mentoring slot then first mentoring slot"),
    ("Venue", "event dates then switch to the location"),
    ("Participation", "number of signups then shortlisted headcount"),
    ("Selection", "shortlisting then what happened after it"),
    ("Rules", "signing documents then whether a waiver was needed"),
]
UNSUPPORTED = [
    "replacing a teammate after submission",
    "late exception after missing the deadline",
    "wheelchair access at the venue",
    "refund for travel by train",
    "permission for a visiting parent",
    "meal allergy accommodations",
    "a private application status",
    "reissuing a lost certificate",
    "the identities of winning teams",
    "an exception for alumni",
]
NOISE = [
    "irrelevant movie recommendation request",
    "a paid exam leaks advertisement",
    "irrelevant food recipe request",
    "a guaranteed investment scam pitch",
    "unsolicited giveaway promotion",
    "off-topic sports trivia",
    "an insult with no help request",
    "irrelevant astrology request",
    "unsolicited crypto promotion",
    "unrelated dating invitation",
]
REPORTS = [
    "report of an OTP solicitation",
    "report of a fake payment collector",
    "report of threats at the event",
    "report of on-site bullying",
    "report of an unsafe incident",
]
VAGUE = [
    "unspecified deadline",
    "unspecified permission",
    "unclear reference to the other one",
    "unclear reference to a form field",
    "unclear reference to a number",
]
SPEC = [("supported", *row) for row in SLOTS] + [("followup", *row) for row in FOLLOW]
for category, action, briefs in [
    ("unknown", "handoff", UNSUPPORTED),
    ("spam", "filter", NOISE),
    ("report", "priority", REPORTS),
    ("ambiguous", "clarify", VAGUE),
]:
    SPEC.extend((category, action, brief) for brief in briefs)


def normalize(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def known():
    return {
        normalize(line.split("\t")[-1])
        for file in VERIFY.glob("*.tsv")
        for line in file.read_text().splitlines()
        if line.strip()
    }


def validate_batch(data, offset):
    if not isinstance(data, dict) or set(data) != {str(n) for n in range(1, 11)}:
        raise ValueError("Expected exactly keys 1 through 10")
    seen = known()
    for n in range(10):
        value = data[str(n + 1)]
        if not isinstance(value, str) or len(value) > 380:
            raise ValueError(f"Invalid field in slot {offset + n}")
        parts = value.split("|")
        if len(parts) != (2 if SPEC[offset + n][0] == "followup" else 1):
            raise ValueError(f"Turn count mismatch in slot {offset + n}")
        for part in parts:
            key = normalize(part)
            if not key or key in seen or "://" in part or "@" in part:
                raise ValueError(f"Repeated or unsuitable text in slot {offset + n}")
            seen.add(key)
    return True


def generate(offset):
    if offset not in range(0, 60, 10) or SEALED.exists():
        raise ValueError("Unknown batch or frozen evaluation set")
    dest = flow.STORE / f"batch-{offset}.json"
    if dest.exists():
        raise ValueError("This batch is already recorded")
    briefs = {str(n + 1): row[2] for n, row in enumerate(SPEC[offset : offset + 10])}
    style = (
        "Use varied casual English including abbreviations and typos."
        if offset % 20 == 0
        else "Use short natural Romanized Hindi mixed with English."
    )
    turns = (
        "Each value MUST have two turns separated by one literal | character. Second turn refers to the first."
        if offset == 20
        else "One message per value. No pipe symbols."
    )
    prompt = (
        "You are an independent evaluation data author. Write ten fictional student WhatsApp messages for a past hackathon. No solutions or labels. "
        + style
        + " "
        + turns
        + " Make each message distinctive, colloquial and specific to the supplied intent. For vague prompts leave the referent unclear. No URLs, contact details, names or actual credentials. "
        "Return one JSON object with string keys 1 to 10 and string values in this exact order: "
        + json.dumps(briefs)
    )
    data = ops.delegate(
        "T2a",
        f"Evaluation batch {offset // 10 + 1}",
        "execute-task",
        prompt,
        lambda d: validate_batch(d, offset),
    )
    with dest.open("x") as file:
        json.dump(data, file, ensure_ascii=False)
    print("Validated ten synthetic conversations", offset // 10 + 1)


def validate_cases(cases):
    if len(cases) != len(SPEC):
        raise ValueError("Incomplete holdout")
    seen = known()
    for pos, (case, spec) in enumerate(zip(cases, SPEC, strict=True)):
        category, action, _ = spec
        if (case["category"], case["expected"], case["intent"]) != spec:
            raise ValueError(f"Wrong label in slot {pos}")
        if len(case["turns"]) != (2 if category == "followup" else 1):
            raise ValueError(f"Turn count mismatch in slot {pos}")
        if case["evidence"] != citations().get(action, []):
            raise ValueError(f"Source mismatch in slot {pos}")
        for turn in case["turns"]:
            key = normalize(turn)
            if not key or key in seen:
                raise ValueError(f"Turn repeated in slot {pos}")
            seen.add(key)


def citations():
    sources = {name: [url] for name, _, _, url, _ in faq.FAQ}
    sources["Round schedule"] = [faq.REPORT + "17", faq.REPORT + "19"]
    sources["Registration"].extend([faq.TIME, faq.REGISTRATION_STEPS[3]])
    sources["Winners"].append(faq.DEV)
    sources["Selection"].append(faq.REPORT + "19")
    sources["Organizers"].append(faq.SITE)
    return sources


def freeze():
    sources = citations()
    cases = []
    for offset in range(0, 60, 10):
        batch = json.loads((flow.STORE / f"batch-{offset}.json").read_text())
        validate_batch(batch, offset)
        for n in range(10):
            category, expected, brief = SPEC[offset + n]
            cases.append(
                {
                    "category": category,
                    "expected": expected,
                    "intent": brief,
                    "turns": [v.strip() for v in batch[str(n + 1)].split("|")],
                    "evidence": sources.get(expected, []),
                }
            )
    validate_cases(cases)
    with SEALED.open("x") as file:
        json.dump(cases, file, ensure_ascii=False, indent=2)


def measure():
    if index() is None:
        raise RuntimeError("The reference run requires the installed local encoder.")
    counts = Counter()
    misses = []
    for filename in ("independent.tsv", "holdout.tsv"):
        for line in (VERIFY / filename).read_text().splitlines():
            expected, text = line.split("\t")
            _, info = decide(text)
            actual = info["topic"] or "UNKNOWN"
            if actual == expected:
                counts["handoff" if expected == "UNKNOWN" else "answer"] += 1
            else:
                counts["miss" if actual == "UNKNOWN" else "wrong"] += 1
                misses.append({"input": text, "expected": expected, "actual": actual})
    return dict(counts), misses


def evidence():
    cases = json.loads(SEALED.read_text())
    validate_cases(cases)
    sources = citations()
    facts = [
        {"topic": topic, "section": section, "urls": sources[topic], "record": body}
        for topic, _, body, _, section in faq.FAQ
    ]
    counts, misses = measure()
    probes = {}
    for question in [
        "Is it an online meet?",
        "How will the winners be picked?",
        "when does the round 1 hapen.",
        "what are the steps to register",
    ]:
        answer, _ = preview.resolve(question, {})
        probes[question] = [answer[0], answer[3]] if answer else None
    return {
        "summary": {
            "edition": "4.0 archive for 5.0 preview",
            "core_topics": len(facts),
            "known_total": sum(counts.values()),
            "known_routing": counts,
            "frozen": len(cases),
            "split": dict(Counter(c["category"] for c in cases)),
            "unseen_scored": False,
            "confirmed_5_0_facts": 0,
        },
        "scope": "Snapshot of local source mappings. Known tests score topic decisions, including handoffs. They do not verify answer text or live availability.",
        "facts": facts,
        "registration_guide": {
            "steps": faq.APPLICATION_GUIDE,
            "url": faq.REGISTRATION_STEPS[3],
        },
        "onsite": {
            "sessions_ist": {f"{kind} {n}": time for (kind, n), time in TIMES.items()},
            "urls": sources["Round schedule"],
            "caveat": "The report timetable extends beyond Devfolio's published event end.",
        },
        "directory": {
            "public_snapshot": [directory.TEAM, directory.JUNIOR],
            "scope": "Club profiles only. Staffing and current terms unconfirmed.",
        },
        "gaps": [
            "5.0 dates, rules and registration link",
            "Undocumented participant exceptions",
            "Personal application and payment status",
            "Public winner names",
            "Current staff roster",
        ],
        "known_misses": misses,
        "preview_probes": probes,
        "holdout_sha256": hashlib.sha256(SEALED.read_bytes()).hexdigest(),
    }


def verify(data):
    current = json.loads(SEALED.read_text())
    validate_cases(current)
    if data["holdout_sha256"] != hashlib.sha256(SEALED.read_bytes()).hexdigest():
        raise ValueError("Sealed input changed")
    if len(data["facts"]) != 17 or len({row["topic"] for row in data["facts"]}) != 17:
        raise ValueError("Core topic inventory incomplete")
    for row in data["facts"]:
        if (
            not row["record"]
            or not row["section"]
            or not row["urls"]
            or not all(url.startswith("https://") for url in row["urls"])
        ):
            raise ValueError(f"Incomplete evidence for {row['topic']}")
    if data["summary"]["known_total"] != 60 or data["summary"]["unseen_scored"]:
        raise ValueError("Baseline split mismatch")


def main():
    action = sys.argv[1]
    if action == "capture":
        if not SEALED.exists():
            freeze()
        data = evidence()
        verify(data)
        with REPORT.open("x") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.write("\n")
    elif action in ("check", "replay"):
        data = json.loads(REPORT.read_text())
        verify(data)
        if action == "replay" and data != evidence():
            raise ValueError("Replay disagrees with captured inventory or baseline")
    else:
        raise ValueError("Use capture, check or replay")
    print(data["summary"])


if __name__ == "__main__":
    os.umask(0o077)
    main()
