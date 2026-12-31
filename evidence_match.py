"""Match a single archived question only when its vocabulary is covered."""

import re

from routing import LIMITS

FRAME = frozenset(
    [
        "a",
        "an",
        "the",
        "for",
        "to",
        "of",
        "in",
        "on",
        "at",
        "by",
        "from",
        "and",
        "or",
        "this",
        "it",
        "that",
        "those",
        "here",
        "there",
        "hack",
        "hackathon",
        "hackniche",
        "event",
        "please",
        "tell",
        "what",
        "which",
        "how",
        "is",
        "was",
        "are",
        "were",
        "did",
        "do",
        "does",
        "can",
        "could",
        "should",
        "be",
        "they",
        "we",
        "i",
        "you",
        "me",
        "get",
        "also",
        "actually",
        "really",
        "exactly",
        "kis",
        "se",
        "liye",
        "bhi",
        "na",
        "sa",
        "si",
        "one",
    ]
)


def pattern(topic, cues, details):
    groups = tuple(frozenset(group.split()) for group in cues.split("/"))
    allowed = FRAME.union(*groups, details.split())
    return topic, groups, allowed


QUESTIONS = (
    pattern(
        "Registration", "form application registration/last/dates date", "time bharne"
    ),
    pattern(
        "Eligibility",
        "undergrad undergraduate/degree btech",
        "only apply any can works btech degree",
    ),
    pattern("Schedule", "dates date/rakha", "kis"),
    pattern("Schedule", "start end/time", "many so book return train exact"),
    pattern("Venue", "offline campus/ghar home", "pura participate online"),
    pattern("Domains", "themes tracks domains", "tech times k m"),
    pattern("Winners", "top/teams/prizes", "many"),
    pattern("About", "hackathon/contest build", "wait coding 24hr contest"),
    pattern(
        "Registration",
        "enter join participate/pay cost",
        "have must anything money fee fees",
    ),
    pattern(
        "Rules",
        "sign signed/nda waiver papers paperwork documents",
        "some need required have must shortlisted",
    ),
    pattern(
        "Domains",
        "tracks domains themes/available ai",
        "actual where like include included web development learning machine",
    ),
    pattern(
        "Certificates",
        "certificates/participating participants participation",
        "just only win winners haar gaye",
    ),
    pattern(
        "Winners", "prizes prize/spots places positions", "many total only top 3 three"
    ),
    pattern(
        "Judging",
        "judging judges/criteria assess evaluate",
        "projects project evaluated assessed",
    ),
    pattern(
        "Evaluation rounds",
        "judging evaluation/sessions rounds/many total",
        "site onsite campus venue times happen honge are",
    ),
    pattern(
        "Participation",
        "shortlist shortlisted selected/many total/teams people participants",
        "finally",
    ),
    pattern("About", "competition/hackathon", "just"),
    pattern(
        "Venue",
        "college campus/come reach pahunchna aana",
        "doing where needed name bol actual",
    ),
    pattern(
        "Registration",
        "signup registration entry/rupaye rupees paisa",
        "many much dene lagenge",
    ),
    pattern("Venue", "location venue", "where exact plss"),
    pattern("Venue", "held conducted/where", "exactly"),
    pattern(
        "Registration",
        "apply application applications registration entry/fee money cost free",
        "giving compulsory zero per head much many jeb lagenge karne lagte",
    ),
    pattern(
        "Registration",
        "applications registration/deadline accepted",
        "when wats da where",
    ),
    pattern(
        "Team size",
        "group teams team squad/people friends friend students members",
        "my plus much many ok hum bana allowed maximum minimum size 2 3 4 5 two three four five",
    ),
    pattern(
        "Eligibility",
        "eligible/degree undergrad undergrads undergraduate",
        "first year years saal bacche participate whch",
    ),
    pattern(
        "Schedule",
        "day date dates/start starting startng begin end ending endng",
        "when need leave until time exact",
    ),
    pattern("Sponsors", "sponsor", "who main title titlle wr brand companies name us"),
    pattern("Organizers", "clubs/organize organized karwa", "who milke rahi"),
    pattern(
        "Prizes",
        "first second third/cash prizes prize money",
        "place teams much many aane amount ammount rupees take home overall",
    ),
    pattern(
        "Certificates",
        "certificates/participate participants win won winners",
        "but no not too",
    ),
    pattern("Selection", "resume/screening coding", "first dekhenge seedha"),
    pattern("Selection", "stages/many", "overall where"),
    pattern("Domains", "areas/tech", "build giving"),
    pattern("Rules", "waiver/nda ndaa", "need sign signed signd shortlisted people"),
    pattern("Judging", "judge judged/picking", "see things best work"),
)

FOLLOWUPS = (
    pattern("Registration", "last/date dates", "when until"),
    pattern("Prizes", "runner/up", ""),
    pattern("Certificates", "dont/win", "about"),
    pattern("Registration", "shut close closed/when", ""),
    pattern("Team size", "just only/me", "then"),
    pattern("Sponsors", "drinks drink beverages", "who provided supplied energy"),
    pattern("Schedule", "end/time", ""),
    pattern("Venue", "bedroom home", "so my"),
    pattern("Selection", "first/check checked", ""),
    pattern("Certificates", "lost", "ones who"),
)


def supported_topic(raw, cleaned, last):
    if (
        last == "Selection"
        and not LIMITS.search(raw)
        and re.fullmatch(
            r"(?:uske |iske )?after next (?:round|stage)(?: me| in)? what", cleaned
        )
    ):
        return "Selection"
    cleaned = re.sub(r"\b(?:yo|kinda|sorta|lol|bhaiya|batado)\b", "", cleaned)
    cleaned = re.sub(r"\b(?:gotta|have to)\b", "must", cleaned)
    cleaned = re.sub(r"\bcerts?\b", "certificates", cleaned)
    cleaned = re.sub(r"\b(?:kiye gaye|huye|yaad not aa raha)\b", "", cleaned)
    cleaned = re.sub(r"\bbaar\b", "times", cleaned)
    if raw.startswith("change of topic "):
        raw = raw.removeprefix("change of topic ")
        cleaned = cleaned.removeprefix("charge of topic ").removeprefix(
            "change of topic "
        )
        last = None
    if re.search(r"\bif we make the cut$", raw):
        raw = raw.removesuffix("if we make the cut")
        cleaned = cleaned.removesuffix("if we make the cut") + " shortlisted"
    if "certificates" in cleaned and raw.endswith("only if we win"):
        raw = raw.removesuffix("only if we win")
        cleaned = cleaned.removesuffix("only if we win") + " only win"
    if (
        len(raw) > 180
        or LIMITS.search(raw)
        or LIMITS.search(cleaned)
        or re.search(
            r"\b(?:if|unless|without|after|before|except|change|different|other|only if|"
            r"confirmed|new|next|upcoming|honge|20\d\d|\d+\.\d+)\b",
            raw,
        )
    ):
        return None
    words = set(cleaned.split())
    if "not" in words and not re.search(r"\b(?:won|win) not\b", cleaned):
        return None
    matches = {
        topic
        for topic, groups, allowed in QUESTIONS
        if words <= allowed and all(words & group for group in groups)
    }
    if matches:
        return next(iter(matches)) if len(matches) == 1 else None
    for topic, groups, allowed in FOLLOWUPS:
        if (
            topic == last
            and words <= allowed
            and all(words & group for group in groups)
        ):
            return topic
    return None
