"""Match a single archived question only when its vocabulary is covered."""

import re

from matching import prepare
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


ENGLISH = (
    pattern("Venue", "city suburb location/hosted held located", "mumbai campus"),
    pattern(
        "Venue", "campus remote/person remote online offline", "came everyone mode"
    ),
    pattern("About", "national/college level", "back march thing"),
    pattern(
        "Team size",
        "team group squad/largest smallest maximum minimum",
        "big small valid possible",
    ),
    pattern("Team size", "1 one/person entry", "single possible right alone"),
    pattern("Team size", "size/team group squad", "list listed valid"),
    pattern(
        "Participation",
        "teams people/cut campus/number many",
        "offline made total march final",
    ),
    pattern(
        "Registration",
        "fee fees/registration reg signup",
        "charge cost march edition pls remember any",
    ),
    pattern("Rules", "policy conduct/devfolio", "code following applied"),
    pattern("Judging", "impact innovation feasibility/judging criteria factors", "one"),
    pattern(
        "Domains",
        "ai machine learning web/tracks category domains",
        "have offer available",
    ),
    pattern("Sponsors", "sponsor sponsors/title inference", "who got listed as main"),
    pattern("About", "hackniche/what", "heard about just exactly edition"),
    pattern("Participation", "campus/teams/many count", "made number total"),
    pattern(
        "Venue",
        "hospital landmark street suburb neighborhood/opposite nearby across venue",
        "located right college campus",
    ),
    pattern(
        "Venue",
        "held located situated/where part area address location",
        "mumbai city college campus venue",
    ),
    pattern(
        "Rules",
        "code/conduct rules owned ownership",
        "our submitted followed following did under who wrote project belongs",
    ),
    pattern(
        "Rules",
        "nda waiver paperwork",
        "sign required also too shortlisted must agreement disclosure",
    ),
    pattern(
        "Evaluation rounds",
        "judging evaluation mentoring/rounds sessions/count many number total",
        "campus venue site offline teams had have take place",
    ),
    pattern(
        "Team size",
        "size limit members/team teams group squad",
        "smallest largest maximum minimum max min was were ok or 1 2 3 4 5",
    ),
    pattern(
        "Team size",
        "team group squad/1 2 3 4 5 6 two three four five six",
        "as single have entered enter fit join allowed us members friends people students",
    ),
    pattern(
        "Registration",
        "applications registration registrations forms/open opened close closed deadline window",
        "first start when date dates time both need pls",
    ),
    pattern(
        "Registration",
        "register apply signup/site website portal platform",
        "looking had where link called again am",
    ),
    pattern(
        "Schedule",
        "date dates start started ended/happen happened when time day",
        "actual begin began end on first one at",
    ),
    pattern(
        "Selection",
        "stages phases steps/count many number",
        "had overall applying building till process",
    ),
    pattern(
        "Selection",
        "selected shortlisted selection/how",
        "campus teams get got come students",
    ),
    pattern(
        "Certificates",
        "certificates certificate certs/participants winners participation",
        "offered get receive non even provide remember if too",
    ),
    pattern(
        "Winners", "prizes prize/cheques places positions/many number", "winners cash"
    ),
    pattern("About", "national/level hackathon", "edition college"),
    pattern(
        "Organizers",
        "contacts queries/list listed",
        "devfolio website site official name as who contact",
    ),
    pattern(
        "Judging", "judging scoring/factors criteria basis", "final idea project time"
    ),
    pattern(
        "Domains",
        "web machine ai/tracks domains themes",
        "development dev learning apps app available",
    ),
    pattern(
        "Participation",
        "registrations signups signup/count total many",
        "roughly approximately number",
    ),
    pattern(
        "Venue",
        "mumbai venue college campus/part area suburb address location where",
        "held located city take place situated mumbai",
    ),
    pattern(
        "Eligibility",
        "undergrads undergraduate undergraduates/eligible open allowed join enter",
        "students all degree degrees course courses any outside engineering branch branches",
    ),
    pattern(
        "Rules",
        "sign signing/papers paperwork waiver agreement nda",
        "shortlisted selected students teams participants need have any must will required",
    ),
    pattern(
        "Evaluation rounds",
        "judges jury evaluators/many often/times visits rounds",
        "come around campus site venue visit evaluate projects",
    ),
    pattern(
        "Certificates",
        "cert certificates certificate swag/participants participating attendees everyone",
        "receive even without winning all participation winners",
    ),
)


CONTEXT_FIELDS = (
    pattern("Registration", "opening closing/date time", "about"),
    pattern("Registration", "platform website portal", "use used that"),
    pattern("Selection", "stage step process", "next came"),
    pattern(
        "Team size",
        "friends students/two three four five",
        "have entered together then",
    ),
    pattern("Evaluation rounds", "mentoring judging", "n about"),
    pattern(
        "Venue",
        "held landmark location campus hospital",
        "where then across right any nearby",
    ),
    pattern("Rules", "nda waiver paperwork", "too also need sign"),
    pattern("Team size", "solo alone", "just then so wouldn t work allowed permitted"),
    pattern("Registration", "when time hour", "night till until close closed then"),
    pattern("Certificates", "certificates swag", "too also"),
    pattern("Participation", "students participants/many count", "total number"),
    pattern("Schedule", "end finish finished ended", "time when day"),
)


def covered_topics(words, patterns):
    return {
        topic
        for topic, groups, allowed in patterns
        if words <= allowed and all(words & group for group in groups)
    }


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
    pattern(
        "Winners",
        "many/places positions spots/prize prizes",
        "winning receive get cash there",
    ),
    pattern("Team size", "single/person/entry team", "allowed permitted"),
    pattern(
        "Certificates",
        "certificates/participants attendees participation",
        "all swag receive too",
    ),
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
        "site onsite campus venue times happen honge are take place",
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
    if re.fullmatch(
        r"(?:who|which (?:student )?(?:clubs|societies|organi[sz]ations)) "
        r"(?:ran|hosted|organi[sz]ed) (?:the )?"
        r"(?:hack ?niche(?: 4\.0)?|hackathon|event|(?:previous|last) edition)",
        raw,
    ):
        return "Organizers"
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
    if "certificates" in cleaned:
        raw = re.sub(r"^do (?:u|you) remember if ", "", raw)
        raw = re.sub(
            r"\beven if (?:we|they|i) (?:don t|do not) (?:place|win)$",
            "participation",
            raw,
        )
    if "certificates" in cleaned and raw.endswith("only if we win"):
        raw = raw.removesuffix("only if we win")
        cleaned = cleaned.removesuffix("only if we win") + " only win"
    raw = re.sub(r"\bv4 0\b", "4.0", raw)
    if not re.search(r"\b(?:5\.0|20\d\d|next|upcoming|previous year|last year)\b", raw):
        edition = r"\b(?:previous|last) (?:hackathon|hack|edition|one|time)\b"
        if re.search(r"\b(?:did|was|were|had)\b", raw) and not re.search(
            r"\b(?:will|this year|future)\b", raw
        ):
            raw = re.sub(r"\bmarch (?:edition|hackathon|hack|one)\b", "hackniche", raw)
        raw = re.sub(edition, "hackniche", raw)
        cleaned = re.sub(edition, "hackniche", cleaned)
    if "4.0" in raw and not re.search(r"\b(?:5\.0|20\d\d|next|upcoming)\b", raw):
        raw = re.sub(r"\bv?4\.0\b", "hackniche", raw)
        raw = re.sub(r"\blast time\b", "", raw)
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
    if "many" in words and words & {"places", "spots", "positions"}:
        words = set(raw.split())
    if "not" in words and not re.search(r"\b(?:won|win) not\b", cleaned):
        return None
    literal = prepare(raw)
    literal = re.sub(r"\b(?:can|could|do) you (?:tell me|remember) ", "", literal)
    literal = re.sub(r"\b(?:just|actually|exactly|remember|also)\b", "", literal)
    literal = re.sub(r"\bhack ?niche ?4(?:\.0)?\b|\bv?4\.0\b", "hackniche", literal)
    literal = re.sub(r"\bgrp\b", "group", literal)
    literal = re.sub(r"\btem\b", "team", literal)
    literal = re.sub(r"\bsi{2,}ze\b", "size", literal)
    literal = re.sub(r"\bu\b", "you", literal)
    literal = re.sub(r"\bi m\b", "i", literal)
    matches = covered_topics(words, QUESTIONS) | covered_topics(
        set(literal.split()), ENGLISH
    )
    if not matches and last:
        matches = covered_topics(set(literal.split()), CONTEXT_FIELDS) & {last}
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
