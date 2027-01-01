"""Project archived facts into the proposal without asserting live 5.0 details."""

import re

from directory import normalize
from faq import APPLICATION_GUIDE, DEV, REGISTRATION_STEPS
from routing import decide

EDITION = re.compile(
    r"\b(?:hack ?niche\s*5(?:\.0)?|5\.0|(?:the )?(?:upcoming|next) edition)\b"
)
INTRO = "This 5.0 preview uses 4.0 examples. I have no confirmed 5.0 details."
PORTAL = "The 5.0 demo uses Devfolio. I don’t have a verified 5.0 registration link."
DATES = "5.0 dates are unconfirmed here. These are 4.0 examples."
WAIT = "I can’t confirm that for HackNiche 5.0. I’ve saved your question for the demo organizers to review."


def describe(fact):
    topic, pattern, body, url, label = fact
    if topic == "Registration":
        if url == REGISTRATION_STEPS[3]:
            body = PORTAL + "\n" + APPLICATION_GUIDE + "\n4.0 example · " + DEV
        else:
            body = PORTAL + "\n4.0 example · " + body
    elif topic in {"Schedule", "Round schedule", "Selection", "Evaluation rounds"}:
        body = DATES + "\n" + body
    elif topic == "About":
        body = INTRO + "\n" + body
    elif topic in {"Organizers", "Contact", "Sponsors", "Participation", "Winners"}:
        body = "4.0 record only · " + body
    elif topic not in {"Directory", "Profile", "Co-committee"}:
        body = "4.0 example · " + body
    return topic, pattern, body, url, label


def resolve(question, previous):
    q = normalize(re.sub(r"(?i)\b(hack ?niche)(?=\d)", r"\1 ", question))
    # The edition selector applies to the demo only. Never replace dates or
    # arbitrary version numbers with archived values.
    if re.search(
        r"\b(?:sample data|placeholders|demo data|which edition|4\.0 data|4\.0 sample)\b",
        q,
    ):
        q = "about hackniche"
    else:
        q = EDITION.sub("hackniche", q)
        q = re.sub(r"\b(?:upcoming|next) (hackniche|hackathon|event)\b", r"\1", q)
        q = re.sub(r"\b(?:using|via|on) (?:the )?4\.0 portal\b", "via the portal", q)
        q = re.sub(r"\bregistrations (open|closed|closing)\b", r"registration \1", q)
    answer, info = decide(q, previous)
    return (describe(answer) if answer else None), info
