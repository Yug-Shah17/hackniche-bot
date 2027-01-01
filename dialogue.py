"""Conversation layer for the 5.0 preview. All factual answers come from reviewed records."""

import re
from functools import lru_cache

import preview
from directory import normalize
from evidence_match import supported_topic
from matching import GENERIC, RULES, prepare, variants
from routing import FACTS, LIMITS, context_answer

ALIASES = {
    "": "bhai yaar yar pls plz bro hey hi ji ab toh tohh batao btao bata bta batana zara mujhe mere ko wala wali wale hai hain h tha thi hua hui hue hoti hota hotey rhe rahe rha tha kar kr kare kro karte krte karna krna karni hoga hogi hoga hote hogi gaya gaya gya gye hu hoon hun",
    "when": "wen whn kb kab",
    "where": "whr wher kahan kaha kidhar kidhr khaa",
    "why": "kyu kyun",
    "who": "kon kaun kisne koun",
    "how": "kaise kese kaise kse kaisa",
    "what": "kya kyaaa ky wot whats",
    "which": "kaunsa konsa konsi kaunsi kaunse konse",
    "many": "kitne kitni kitney kitna kitnaaa ktne kitte",
    "this": "ye yeh dis",
    "it": "iska iski uska uski iss",
    "in": "mein mai mey",
    "and": "n aur",
    "only": "bas sirf",
    "can": "sakta sakte skte skta sakti skti",
    "friend": "frnd frnds dost dosto buddy buddies mate",
    "people": "log bande banda bnde ppl memberss membrs",
    "solo": "akela akeli akele singlehandedly",
    "first": "pehla pehli pehle pahla pahle 1st",
    "second": "doosra doosri doosre dusra dusri dusre 2nd",
    "third": "teesra teesri teesre 3rd",
    "two": "dono",
    "three": "teen",
    "four": "chaar char",
    "five": "paanch paanchon panch",
    "allowed": "allow chalega chalegi permission",
    "time": "samay waqt baje timings",
    "date": "tareekh tarikh taarikh din",
    "last": "aakhri akhri",
    "fee": "fees paisa paise charges paisey",
    "free": "muft",
    "get": "milta milega milegi milenge mili mila mile",
    "registration": "regn registn enrolment enrollment",
    "register": "enrol enroll",
    "venue": "jagah jagha loc",
    "happen": "hpn happn hapen hapn",
    "meet": "meetup",
    "online": "virtual virtually remote remotely",
    "prize": "inaam inam reward awards",
    "picked": "chuna chune chunte chunenge choose chose",
    "winner": "vijeta jeetne",
    "won": "jeeta jeeti jeete",
    "name": "naam",
    "result": "natija",
    "start": "shuru shuruat shuruaat",
    "end": "khatam khatam khatm finish",
    "round": "daur rnd",
    "criteria": "basis adhar aadhaar aadhar",
    "organizers": "organisers",
    "sponsor": "sponsers sponser sponsors",
    "needed": "chahiye chahie jaruri zaruri padega",
    "after": "baad",
    "before": "pehlehi",
    "until": "tak",
    "different": "alag",
    "not": "nahi nhi nahin nai",
}
WORDS = {w: key for key, forms in ALIASES.items() for w in forms.split()}
TOPIC_WORDS = frozenset(
    w for cues, _ in RULES.values() for w in cues if len(w) >= 5
) | {
    "happen",
    "hackathon",
    "hackniche",
    "shortlist",
    "mentoring",
    "number",
    "people",
    "size",
    "maximum",
    "minimum",
    "waiver",
    "first",
    "second",
    "students",
    "online",
    "offline",
    "register",
    "registration",
    "friends",
    "application",
    "deadline",
    "member",
    "members",
    "submit",
}


@lru_cache(maxsize=2048)
def repair(word):
    if word in WORDS:
        return WORDS[word]
    if word in TOPIC_WORDS or not word.isalpha() or not 4 <= len(word) <= 17:
        return word
    compact = re.sub(r"(.)\1{2,}", r"\1", word)
    if compact in WORDS:
        return WORDS[compact]
    if compact in TOPIC_WORDS:
        return compact
    candidates = {
        k
        for k in TOPIC_WORDS
        if abs(len(k) - len(compact)) <= 1
        and (
            compact in variants(k)
            or k in variants(compact)
            or (
                len(k) == len(compact)
                and sum(a != b for a, b in zip(k, compact, strict=True)) == 1
            )
        )
    }
    if len(candidates) == 1:
        return candidates.pop()
    return word


def clean(text):
    raw = normalize(text)
    raw = re.sub(r"\b(?:hack ?niche|edition)\s*(?:4|5)(?:\.0)?\b", "hackniche", raw)
    raw = re.sub(r"\b(?:4|5)\.0\b", "", raw)
    raw = re.sub(r"\b(?:r|rnd|round)\s*([12])\b", r"round \1", raw)
    raw = re.sub(
        r"\b(?:by myself|on my own|without (?:a |any )?(?:teammates?|partners?))\b",
        "solo",
        raw,
    )
    raw = re.sub(r"\b(?:non ?disclosure|confidentiality agreement)\b", "nda", raw)
    return prepare(" ".join(filter(None, (repair(w) for w in raw.split()))))


PREAMBLE_BLOCK = re.compile(
    r"\b(?:if|unless|except|without|but|however|though|although|after|before|"
    r"other|another|different|wheelchair|allerg\w*|insulin|swap|drop\w*|bounced|typo|"
    r"timeout|pending|exam|practical|hardware|soldering|monitor|stamp|noc|"
    r"letter|attendance|resume|printed|hard copy|fasting|suitcase|resting|"
    r"overnight|already|missed|lost|forgot|paid|tax|gst|tds|"
    r"20(?!26\b)\d\d|5\.0|next year|this year|this time)\b"
)
QUESTION_CUE = re.compile(
    r"\b(?:what|whats|when|where|who|which|how|is|are|can|do|does|will|"
    r"kitne|kitni|kitna|kab|kaha|kahan|kaun|kya)\b"
)


def preamble_fallback(text, previous, _split, info):
    if _split or "," not in text:
        return None, info
    head, tail = text.rsplit(",", 1)
    head_norm = normalize(head)
    tail_norm = normalize(tail)
    if (
        head_norm
        and len(head.strip()) <= 90
        and len(tail.strip()) >= 12
        and QUESTION_CUE.search(tail_norm)
        and not LIMITS.search(head_norm)
        and not PREAMBLE_BLOCK.search(head_norm)
    ):
        sub_fact, sub_info = resolve(tail.strip(), previous, _split=True)
        if sub_fact and sub_fact[0]:
            return sub_fact, sub_info
    return None, info


def resolve(text, previous, _split=False):
    q = clean(text)
    words = set(q.split())
    last = previous.get("topic")
    raw = normalize(text)
    raw_words = set(raw.split())

    def unknown():
        return None, {
            "route": "Organizer",
            "topic": None,
            "reason": "The archived facts do not cover this condition.",
        }

    if re.search(
        r"\b(?:weight(?:s|ing|age)?|percentage|percent|allocated|points? per)\b", raw
    ) and re.search(
        r"\b(?:judg\w*|scor\w*|evaluat\w*|innovation|feasibility|impact|criteria)\b",
        raw,
    ):
        return unknown()
    if preview.EDITION.search(raw) and re.search(
        r"\b(?:confirm\w*|finali[sz]\w*|officially|actual|declare\w*|shortl\w*|definite\w*|guaranteed|announced)\b",
        raw,
    ):
        return unknown()
    if not last and (
        re.fullmatch(r"(?:how many|how much)(?: do (?:we|i) need)?(?: exactly)?", raw)
        or (
            raw_words & {"it", "that", "this", "those", "they", "one", "two"}
            and raw_words
            <= UNSPECIFIED
            | {
                "fix",
                "both",
                "part",
                "bring",
                "friend",
                "my",
                "too",
                "which",
                "two",
                "choose",
                "close",
                "exactly",
                "s",
                "limit",
                "what",
                "still",
                "now",
                "again",
                "give",
                "everyone",
                "us",
                "just",
                "put",
                "where",
                "fine",
                "change",
                "need",
                "have",
                "second",
                "explain",
                "hey",
                "or",
                "they",
                "them",
                "could",
                "you",
                "one",
            }
        )
    ):
        if previous.get("body") in PROMPTS:
            return unknown()
        return clarify(PROMPT)
    if re.search(
        r"\b(?:printed cert\w*|hard copy|ppt round|tax(?:es|able|ation)?|tds|gst|deductions?|after (?:the )?deadline|online link|link to attend|zoom|exception|payment status|application status|winner names|who won|reissue\w*|replacement|wheelchair|allerg\w*|parents?|alag college\w*)\b",
        raw,
    ):
        return unknown()
    if (
        re.search(
            r"\b(?:did|have) (?:i|we) (?:already )?(?:sign(?:ed)? up|register(?:ed)?|appl(?:y|ied))\b",
            raw,
        )
        or re.search(r"\b(?:most|least) active members?\b", raw)
        or (
            preview.EDITION.search(raw)
            and re.search(r"\b(?:how many|number of) winners?\b", raw)
        )
        or (
            not last
            and re.fullmatch(
                r"how much (?:will|do|would) (?:i|we) (?:get|receive)", raw
            )
        )
    ):
        return unknown()
    if (
        not last
        and words & {"it", "those", "that"}
        and words <= UNSPECIFIED
        and ("event" not in words or "those" in words)
    ):
        if previous.get("body") in PROMPTS:
            return unknown()
        return clarify(PROMPT)
    if len(raw) <= 100:
        tokens = set(re.sub(r"\bcut ?off\b", "deadline", raw).split()) - FILLERS
        if (
            last != "Registration"
            and "deadline" in tokens
            and tokens
            <= {"deadline", "when", "what", "there", "any", "was", "that", "it"}
        ):
            if previous.get("body") in PROMPTS:
                return unknown()
            return clarify(DEADLINE_PROMPT)
        for cue, allowed, prompt in CLARIFICATIONS:
            if last in {"Schedule", "Registration"} and tokens & {"opening", "closing"}:
                continue
            if last and tokens & {"time", "timing", "timings", "limit"}:
                continue
            if tokens <= allowed and cue.search(raw):
                if previous.get("body") in PROMPTS:
                    return unknown()
                return clarify(prompt)
        if (
            not last
            and re.search(r"\b(?:mandatory|compulsory|required)\b", raw)
            and re.search(r"\b(?:that|this|it)\b", raw)
            and not re.search(
                r"\b(?:nda|waiver|registration|register|apply|offline|online|fee|fees|"
                r"check in|checkin|attendance|id|certificate|certificates|ppt|devfolio|discord)\b",
                raw,
            )
        ):
            if previous.get("body") in PROMPTS:
                return unknown()
            return clarify(
                "Which requirement do you mean? Please name the step or document."
            )
    position = re.sub(r"\b(?:hack ?niche ?4(?:\.0)?|4\.0)\b", "", raw).strip()
    if last == "Prizes" and re.fullmatch(
        r"(?:(?:what|and|n|for|about|the) )*(?:first|second|third|1st|2nd|3rd)",
        position,
    ):
        position = re.sub(r"^n ", "and ", position) + " place"
    if re.search(r"\b(?:prize|place|position|runner up)\b", position) and re.search(
        r"\b(?:first|second|third|1st|2nd|3rd|runner up)\b", position
    ):
        prize = context_answer(position, {"topic": "Prizes"})
        if prize:
            return preview.describe(prize), {
                "route": "Language match",
                "topic": "Prizes",
                "reason": "Matched one prize position in the archived breakdown.",
            }
    topic = supported_topic(raw, q, last)
    if topic:
        return preview.describe(FACTS[topic]), {
            "route": "Language match",
            "topic": topic,
            "reason": "The question matches a single archived FAQ and its supported details.",
        }
    original, info = preview.resolve(text, previous)
    if (
        info.get("route") == "Semantic match"
        and info.get("topic") == "Selection"
        and words & {"many", "total", "number"}
        and words & {"venue", "campus", "site", "onsite"}
        and words & {"judging", "evaluation", "mentoring"}
        and words & {"round", "rounds", "session", "sessions"}
        and not words & {"screening", "shortlist", "shortlisting", "stage", "stages"}
    ):
        return preview.describe(FACTS["Evaluation rounds"]), {
            "route": "Language match",
            "topic": "Evaluation rounds",
            "reason": "Matched on-site judging/evaluation round count to the archived schedule.",
        }

    if original and info["route"] != "Semantic match":
        return original, info
    if (
        not q
        or LIMITS.search(raw)
        or LIMITS.search(q)
        or re.search(
            r"\b(?:20(?!26\b)\d\d|hack ?niche\s*(?![45]\b)\d|status|replace|change|different|payment|already|after|before|unless|other college|who won|winners names|winner name|personal|special|not|miss|result|results)\b",
            q,
        )
    ):
        return original, info

    def chosen(fact, route="Language match"):
        return preview.describe(fact), {
            "route": route,
            "topic": fact[0],
            "reason": "Matched the normalized wording to a published fact.",
        }

    if last == "Team size":
        follow = context_answer(q, previous)
        if follow:
            return chosen(follow, "Follow-up")
    if (
        last == "Registration"
        and words & {"when", "until", "cutoff", "deadline"}
        and len(words) <= 4
        and not words & {"event", "round", "hackathon"}
    ):
        return chosen(FACTS[last], "Follow-up")
    if (
        last in {"Prizes", "Winners"}
        and words & {"first", "second", "third"}
        and words
        <= {
            "first",
            "second",
            "third",
            "and",
            "what",
            "about",
            "get",
            "place",
            "for",
            "to",
            "the",
            "prize",
        }
    ):
        follow = context_answer(q + " place", previous)
        if follow:
            return chosen(follow, "Follow-up")
    vague = words <= {
        "it",
        "this",
        "is",
        "that",
        "allowed",
        "can",
        "i",
        "do",
        "what",
        "about",
        "other",
        "one",
        "the",
        "and",
        "when",
        "deadline",
        "which",
        "number",
        "field",
        "ok",
        "possible",
        "okay",
        "form",
        "there",
        "date",
        "last",
        "how",
        "much",
    }
    if vague and not original:
        if previous.get("body") in PROMPTS:
            return unknown()
        return clarify(PROMPT)

    if q != raw:
        fact, trace = preview.resolve(q, previous)
        if fact and trace["route"] != "Semantic match":
            return fact, trace
    else:
        fact, trace = None, None

    if words & {
        "project",
        "submission",
        "submit",
        "link",
        "name",
        "names",
        "who",
        "number",
        "certificate",
        "certificates",
        "fee",
        "registration",
        "sponsor",
        "form",
        "register",
        "apply",
        "college",
        "colleges",
        "deadline",
        "if",
        "without",
    }:
        if original:
            return original, info
        if fact:
            return fact, trace
        return preamble_fallback(text, previous, _split, info)

    team = words & {
        "team",
        "group",
        "squad",
        "solo",
        "alone",
        "friend",
        "friends",
        "teammates",
    }
    sizes = words & {
        "1",
        "2",
        "3",
        "4",
        "5",
        "6",
        "two",
        "three",
        "four",
        "five",
        "solo",
        "alone",
        "many",
        "maximum",
        "minimum",
        "size",
        "limit",
    }
    if (
        team
        and sizes
        and words
        <= RULES["Team size"][1]
        | GENERIC
        | sizes
        | {
            "and",
            "of",
            "show",
            "allowed",
            "can",
            "aa",
            "come",
            "enter",
            "friend",
            "me",
            "fit",
            "n",
            "solo",
            "members",
            "just",
            "only",
            "join",
        }
    ):
        return chosen(FACTS["Team size"])
    if words & {"online", "offline", "venue", "where"} and words <= RULES["Venue"][
        1
    ] | GENERIC | {"meet", "happen", "happening", "will", "meeting", "where", "event"}:
        return chosen(FACTS["Venue"])
    if (
        words & {"winner", "winners", "winning"}
        and words
        & {"picked", "chosen", "decided", "judged", "selected", "select", "assessed"}
        and "how" in words
    ):
        return chosen(FACTS["Judging"])
    if original:
        return original, info
    if fact:
        return fact, trace
    return preamble_fallback(text, previous, _split, info)


PROMPT = "Which part of HackNiche do you mean? For example, registration, team size or a round?"

FILLERS = frozenset(
    {
        "hai",
        "hain",
        "kya",
        "kyaaa",
        "please",
        "pls",
        "mujhe",
        "bhai",
        "the",
        "a",
        "i",
        "is",
        "ho",
        "gayi",
        "karna",
        "ka",
        "ke",
        "liye",
        "ya",
        "par",
        "do",
        "should",
    }
)


UNSPECIFIED = FILLERS | {
    "when",
    "where",
    "how",
    "many",
    "much",
    "deadline",
    "what",
    "will",
    "can",
    "does",
    "are",
    "be",
    "last",
    "time",
    "for",
    "of",
    "to",
    "given",
    "everyone",
    "or",
    "just",
    "selected",
    "ones",
    "happening",
    "during",
    "event",
    "available",
    "allowed",
    "happen",
    "at",
    "on",
    "we",
    "check",
    "this",
    "that",
    "it",
    "those",
}


def clarification(cue, words, prompt):
    return re.compile(cue), frozenset(words.split()), prompt


DEADLINE_PROMPT = (
    "Do you mean the registration deadline or the project submission deadline?"
)


CLARIFICATIONS = (
    clarification(
        r"\b(?:opening|closing) date\b",
        "when was what about opening closing date",
        "Do you mean the registration dates or the event dates?",
    ),
    clarification(
        r"\b(?:timings?|time)\b",
        "bro exact iska ye yeh it its timing timings time what when rahega",
        "Which timing do you need — registration, the event, or a specific round?",
    ),
    clarification(
        r"\b(?:mandatory|compulsory|required)\b",
        "h is it this ye yeh sabhi sab all team members compulsory mandatory required for everyone",
        "Which requirement do you mean? Please name the step or document.",
    ),
    clarification(
        r"\bedit\b",
        "can we edit it this once submit submitted after submitting",
        "What do you need to edit — your registration, team, or project submission?",
    ),
    clarification(
        r"\blink\b",
        "the link this ye yeh kaam nahi kar raha rha naya bhejo na not working broken resend",
        "Which link failed — registration, submission, or another page? Please omit private links.",
    ),
    clarification(
        r"\blimit\b",
        "ye yeh limit kitni kitna rakhi usme isme what this",
        "Which limit do you mean — team size, upload size, or something else?",
    ),
    clarification(
        r"\bsubmission\b",
        "submission submit deadline for kab tak miss toh nahi when due date last",
        DEADLINE_PROMPT,
    ),
    clarification(
        r"\b(?:allow|ja sakta|ja sakti)\b",
        "allow kiya jayega wahan jaane ja sakta sakti hu andar",
        "Are you asking who can participate or who can enter the venue?",
    ),
    clarification(
        r"\b(?:dusre|doosre|dusra|doosra)\b",
        "woh wo wala wale theek dusre doosre dusra doosra scene aur",
        "Which other option do you mean? Please name the two choices.",
    ),
    clarification(
        r"\b(?:bharna|likhna|dalna|fill|enter here|enter this)\b",
        "isme ismein yaha yahan bharna likhna dalna samajh nahi aa raha what fill enter here this field",
        "Which form and field do you mean? Send the field name only, without personal details.",
    ),
    clarification(
        r"\bnumber\b",
        "ye yeh wala number sahi galat this right correct",
        "Which number do you mean? Describe what it is for without sharing a phone number or code.",
    ),
)
PROMPTS = frozenset([PROMPT, *(prompt for _, _, prompt in CLARIFICATIONS)])


def clarify(prompt):
    return (None, "", prompt, None, None), {
        "topic": None,
        "route": "Clarify",
        "reason": "Missing subject.",
    }
