"""Evidence-bound decisions shared by the simulator, comparison tool and webhook."""

import re

from directory import normalize
from faq import FAQ, REGISTRATION_STEPS, lookup
from matching import GENERIC, prepare
from rounds import CONTEXTS
from semantic import APPLICATION_PROCESS, FACETS, index

FACTS = {row[0]: row for row in FAQ}
MIN_SCORE = 0.49
MIN_GAP = 0.06

# Scope checks apply to new semantic matches. A similar question can contain
# a constraint for which the cited fact provides no evidence.
LIMITS = re.compile(
    r"\b(?:next|upcoming|previous|last year|last edition|this (?:time|year)|tomorrow|today|future|"
    r"exception|unless|late|refund\w*|reimburs\w*|change|switch|replace|cancel\w*|drop\w*|"
    r"food|meal\w*|hotel\w*|accommodation|overnight|travel|transport|internship\w*|"
    r"personal|phone|email|whatsapp|password|github|linkedin|status|confirmed|"
    r"postgrad\w*|masters|phd|alumni|international|professional|working|school|"
    r"other college\w*|another college\w*|different college\w*|mixed|cross college|inter college|"
    r"bias\w*|rubric|wildcard|plagiarism|copyrighted|pre existing|relax\w*|"
    r"letters?|special category|designer|best [a-z]+|penalties|grace period|next time|shortlisting before|before finals|after submitting|submitted already|"
    r"reschedul\w*|extend\w*|delayed|contribut\w*|paid|payouts?|disburs\w*|credited|transferred|breaks|free swag kits)\b"
)


def outside_scope(q):
    if re.search(r"\b(?:when|time|dates?|deadline|results?)\b", q) and re.search(
        r"\b(?:screening|shortlist\w*|interview|elimination|mentoring|judging|rounds?)\b",
        q,
    ):
        return True
    if len(q) > 400 or LIMITS.search(q):
        return True
    if re.search(
        r"\b(?:20(?!26\b)\d\d|hack ?niche (?!4\.0\b|2026\b)\d|edition \d|(?!4\.0\b)\d+\.\d+)\b",
        q,
    ):
        return True
    if re.search(r"\bif\b", q) and not re.search(
        r"\bif (?:we win|i win|i don t have (?:any |a )?(?:team|teammates|partner))$", q
    ):
        return True
    if re.search(r"\b(?:and|plus|also)\b", q) and not re.search(
        r"\b(?:time and date|date and time|rules and regulations|prizes and rewards)\b",
        q,
    ):
        return True
    return bool(
        re.search(
            r"\b(?:who (?:won|got|received|are the winners|do i pay)|winning team name|"
            r"(?:my|our) (?:registration|application|payment)|did (?:i|we) (?:register|sign up|win)|"
            r"(?:team|teams) registered|(?:screening|rounds?|judging) (?:results|dates?)|"
            r"\d+(?:st|nd|rd|th)? round|round [a-z0-9]+|sponsor\w* (?:pay|give|offer\w*)|"
            r"project deadline|submi\w* (?:my|the|our) (?:project|work)|registration at the venue)\b",
            q,
        )
    )


APPLICATION_WORDS = {
    "register",
    "registering",
    "registration",
    "signup",
    "apply",
    "applying",
    "application",
}
PROCEDURE_WORDS = {
    "steps",
    "step",
    "process",
    "procedure",
    "instructions",
    "guide",
    "walk",
    "walkthrough",
    "through",
}
PLATFORMS = {"devfolio", "unstop"}


def registration_detail(q, previous):
    """Recognize a request for the process or portal without ignoring qualifiers."""
    words = set(q.split())
    content = words - GENERIC
    explicit = bool(words & APPLICATION_WORDS)
    contextual = not explicit and previous.get("topic") == "Registration"
    if not (explicit or contextual or words & PLATFORMS):
        return None
    if contextual:
        content.discard("and")
        deadline = {"deadline", "cutoff", "close", "closing", "open", "end", "last"}
        if content & deadline and content <= deadline | {
            "when",
            "date",
            "time",
            "day",
            "still",
        }:
            return FACTS["Registration"]
    if not content <= APPLICATION_WORDS | PROCEDURE_WORDS | PLATFORMS | {
        "via",
        "as",
        "team",
        "link",
        "site",
        "website",
        "portal",
        "platform",
        "or",
        "where",
        "why",
        "not",
        "form",
        "fill",
        "out",
        "complete",
        "get",
        "started",
    }:
        return None
    if re.search(r"\b(?:did|have) (?:i|we) (?:register|signup|apply)\b", q):
        return None
    if "who" in words or ("why" in words and not words & PLATFORMS):
        return None
    if "unstop" in words:
        fact = FACTS["Registration"]
        return (
            *fact[:2],
            "I couldn’t verify Unstop for HackNiche 4.0. " + fact[2],
            *fact[3:],
        )
    if (explicit or contextual) and (
        words & PROCEDURE_WORDS or ("how" in words and "much" not in words)
    ):
        return REGISTRATION_STEPS
    if (
        words & PLATFORMS
        or contextual
        and content & {"link", "platform", "where", "portal"}
    ):
        return FACTS["Registration"]
    return None


def context_answer(q, previous):
    """Resolve compact slot references only when their antecedent is known."""
    if not previous or len(q) > 110:
        return None
    topic = previous.get("topic")
    if topic in ("Prizes", "Winners"):
        ranks = {
            "first": 1,
            "second": 2,
            "third": 3,
            "1st": 1,
            "2nd": 2,
            "3rd": 3,
            "1": 1,
            "2": 2,
            "3": 3,
        }
        tokens = (
            q.replace("second runner up", "third")
            .replace("first runner up", "second")
            .replace("runner up", "second")
            .split()
        )
        places = [ranks[w] for w in tokens if w in ranks]
        framing_words = "so then and what how about for the one in place position gets does much did would they get take home if i we finish came prize money is it instead winner win receive earn big rupees cash worth amount team coming"
        framing = set(framing_words.split())
        # A bare ordinal can refer back to a round even after a topic switch.
        rank_detail = re.search(
            r"\b(?:place|position|runner up|finish|came|prize|money|much|earn|receive|take home)\b",
            q,
        )
        if (
            rank_detail
            and len(places) == 1
            and all(w in ranks or w in framing for w in tokens)
        ):
            n = places[0]
            fact = FACTS["Prizes"]
            amount = re.findall(r"₹[\d,]+", fact[2])[n - 1]
            return (
                *fact[:2],
                f"{['First', 'Second', 'Third'][n - 1]} place was listed at {amount}.",
                *fact[3:],
            )
    if topic == "Team size":
        ordinals = {
            "second": "2",
            "third": "3",
            "fourth": "4",
            "fifth": "5",
            "sixth": "6",
        }
        q = re.sub(
            r"\b(second|third|fourth|fifth|sixth) (?:person|member|teammate)\b",
            lambda match: ordinals[match[1]],
            q,
        )
        parts = q.split()
        counts = {
            "one": 1,
            "two": 2,
            "three": 3,
            "four": 4,
            "five": 5,
            "six": 6,
            "solo": 1,
            "alone": 1,
        }
        numbers = [
            counts.get(w, int(w) if w.isdigit() else 0)
            for w in parts
            if w in counts or w.isdigit()
        ]
        permitted_words = "and what how about if there are were we re just only of us instead could can that work would be allowed fit join as together people members friends a team guys then with is okay ok enough too many a squeeze in accommodate include add"
        permitted = set(permitted_words.split())
        if (
            len(numbers) == 1
            and numbers[0] <= 99
            and all(w in counts or w.isdigit() or w in permitted for w in parts)
        ):
            n = numbers[0]
            fact = FACTS[topic]
            summary = "Yes" if 2 <= n <= 4 else "No"
            return (
                *fact[:2],
                f"{summary}. A group of {n} was {'within' if summary == 'Yes' else 'outside'} the 2–4 student team size.",
                *fact[3:],
            )
    if topic == "Profile" and re.fullmatch(
        r"(?:(?:what|about|and|their|his|her|the|share|give|me|please|on|can|i|get|you|send) )*(?:linkedin|profile)(?: link)?",
        q,
    ):
        return ("Profile", "", previous["body"], previous["url"], previous["label"])
    return None


def facet_answer(topic, key):
    if key == "venue":
        return FACTS["Venue"]
    fact = FACTS[topic]
    excerpts = {
        "cost": "There was no entry fee for HackNiche 4.0.",
        "minimum": "You needed at least two students. Solo participation was outside the listed team size.",
        "maximum": "The upper limit was four students per team.",
        "total": "The three cash prizes added up to ₹1 lakh.",
    }
    if key in excerpts:
        return (*fact[:2], excerpts[key], *fact[3:])
    return fact


def decide(question, previous=None):
    previous = previous or {}
    q = normalize(question)
    baseline = lookup(question, previous.get("label"))
    info = {
        "baseline": baseline[0] if baseline else None,
        "topic": None,
        "route": "Organizer",
        "reason": "No supported answer matched.",
    }

    def chosen(fact, route, reason):
        info.update(topic=fact[0], route=route, reason=reason)
        return fact, info

    cleaned = prepare(q)
    words = set(cleaned.split())
    if words & APPLICATION_WORDS and (
        words
        & {
            "mentor",
            "mentors",
            "startup",
            "workshop",
            "volunteer",
            "judge",
            "sponsor",
            "another",
            "withdraw",
            "confirmation",
        }
        or re.search(r"\b(?:on the day|same day|early bird)\b", cleaned)
    ):
        info["reason"] = "The application guide does not cover that request."
        return None, info
    detail = registration_detail(cleaned, previous)
    if detail:
        contextual = previous.get("topic") == "Registration" and not (
            words & APPLICATION_WORDS
        )
        return chosen(
            detail,
            "Follow-up" if contextual else "Direct match",
            "Used the archived event listing and Devfolio’s offline application guide."
            if detail is REGISTRATION_STEPS
            else "Used the registration platform listed for HackNiche 4.0.",
        )
    follow = context_answer(q, previous)
    if follow:
        return chosen(
            follow, "Follow-up", f"Used the last verified topic, {previous['topic']}."
        )
    # A generic date after a registration question refers to its deadline.
    if (
        previous.get("topic") == "Registration"
        and baseline
        and baseline[0] == "Schedule"
        and not re.search(
            r"\b(?:event|hackathon|hackniche|schedule|day|duration|itinerary)\b", q
        )
    ):
        return chosen(
            FACTS["Registration"],
            "Follow-up",
            "Used the registration window from the previous topic.",
        )
    if baseline:
        if (
            baseline[0] == "Round schedule"
            and previous.get("label") in CONTEXTS
            and not lookup(question)
        ):
            return chosen(
                baseline,
                "Follow-up",
                "Used the earlier round and the published timetable.",
            )
        return chosen(
            baseline,
            "Direct match",
            "Matched a reviewed FAQ, schedule or directory entry.",
        )
    # An application is distinct from project submission or personal status.
    unsupported_application = words & APPLICATION_WORDS and words & {
        "project",
        "venue",
        "onsite",
        "solo",
        "approved",
        "rejected",
        "accepted",
        "approval",
        "whether",
        "check",
        "verified",
        "documents",
        "proof",
    }
    vague_process = words & PROCEDURE_WORDS and not (words - GENERIC - PROCEDURE_WORDS)
    if not q or vague_process or unsupported_application or outside_scope(q):
        info["reason"] = (
            "The archive cannot verify this request or all of its conditions."
        )
        return None, info
    model = index()
    if model is None:
        info["reason"] = "Local encoder unavailable. No direct match."
        return None, info
    previous_topic = previous.get("topic")
    if (
        previous_topic in FACETS
        and len(q.split()) <= 10
        and not re.search(
            r"\b(?:travel|paid|round|money for|per person|sponsors?|project|personal|apply for|track|winner name|accommodation)\b",
            q,
        )
    ):
        similarity, key = model.facet(previous_topic, question)
        if similarity >= 0.56:
            info["contextScore"] = round(similarity, 4)
            return chosen(
                facet_answer(previous_topic, key),
                "Follow-up",
                f"MiniLM linked this detail to {previous_topic}.",
            )
    ranked = model.rank(question)
    top, second = ranked[:2]
    info["matches"] = ranked[:2]
    topic = top["topic"]
    if (
        topic == "Unsupported"
        or top["score"] < MIN_SCORE
        or top["score"] - second["score"] < MIN_GAP
    ):
        info["reason"] = "No clear match to a single verified fact."
        return None, info
    if (
        topic == "Prizes"
        and re.search(
            r"\b(?:who|track|tracks|sponsor\w*|picked|selected|chosen|decided|judges?)\b",
            q,
        )
        or topic == "Sponsors"
        and re.search(r"\b(?:much|money|price|amount|funds|give|value|pay)\b", q)
        or topic == "Registration"
        and re.search(r"\b(?:project|venue|submit my work|onsite|on site)\b", q)
        or topic == "Team size"
        and re.search(
            r"\b(?:per college|gender|girls|boys|different|faculty|mentor)\b", q
        )
    ):
        info["reason"] = "The closest fact does not cover that detail."
        return None, info
    return chosen(
        REGISTRATION_STEPS if top["concept"] == APPLICATION_PROCESS else FACTS[topic],
        "Semantic match",
        "MiniLM found a clear match to a reviewed topic on this device.",
    )


def prior(fact):
    if not fact:
        return {}
    return dict(
        zip(("topic", "body", "url", "label"), (fact[0], *fact[2:]), strict=True)
    )
