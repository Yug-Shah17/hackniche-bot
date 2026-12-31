"""Conservative paraphrase retrieval for the reviewed HackNiche answers."""

import re
from functools import lru_cache

from directory import directory_answer

# A typo is safe to repair only if it identifies one long topic word.
_VOCABULARY = """registration registrations register deadline eligibility eligible participate
participants attendance participation schedule itinerary timing location
venue sponsors sponsor sponsored organizers organisers organized organised
winning winners rewards prizes certificates guidelines selection judging
evaluation round rounds stages domains hackniche hackathon linkedin members"""
VOCAB = frozenset(_VOCABULARY.split())


def variants(word):
    for i in range(len(word)):
        yield word[:i] + word[i + 1 :]
        if i:
            yield word[: i - 1] + word[i] + word[i - 1] + word[i + 1 :]


@lru_cache(maxsize=1024)
def repair(word):
    if not 5 <= len(word) <= 16 or not word.isalpha() or word in VOCAB:
        return word
    options = {
        target
        for target in VOCAB
        if len(target) >= 6
        and (
            word in variants(target)
            or target in variants(word)
            or (
                len(word) == len(target)
                and sum(a != b for a, b in zip(word, target)) == 1
            )
        )
    }
    # A trailing typo can be one edit from both singular and plural.
    roots = {w.removesuffix("s").removesuffix("ed") for w in options}
    return min(options, key=len) if len(roots) == 1 else word


SHORT = {
    "u": "you",
    "r": "are",
    "wat": "what",
    "wht": "what",
    "plz": "please",
    "pls": "please",
    "ur": "your",
    "ppl": "people",
    "grp": "group",
    "abt": "about",
    "hw": "how",
    "whn": "when",
    "reg": "registration",
    "max": "maximum",
    "min": "minimum",
}


# Limited translations only. Keep unrecognized constraints for escalation.
SHORT.update(
    {
        "kitne": "many",
        "kitna": "much",
        "kitni": "much",
        "log": "people",
        "kaun": "who",
        "kaunse": "which",
        "kaunsi": "which",
        "kisne": "who",
        "kab": "when",
        "paise": "money",
        "milega": "get",
        "milte": "get",
        "paata": "get",
        "chahiye": "needed",
        "sirf": "only",
        "ya": "or",
        "aur": "and",
        "bhi": "also",
        "kya": "what",
        "hai": "is",
        "hain": "are",
        "ek": "one",
        "hoga": "will",
        "hogi": "will",
        "ke": "of",
        "ka": "of",
        "ki": "of",
        "ko": "to",
        "pe": "at",
        "ye": "this",
        "kuch": "any",
        "wale": "of",
        "na": "please",
        "tak": "until",
        "kiya": "did",
        "ho": "be",
        "sakte": "can",
        "karna": "do",
        "padega": "must",
    }
)


def prepare(q):
    q = re.sub(r"\b(?:sign up|signing up|signed up|signups)\b", "signup", q)
    q = re.sub(r"\b(?:hack niche|hackniche)\b", "hackniche", q)
    q = re.sub(r"\b(?:i m|im)\b", "i am", q)
    q = re.sub(
        r"\b(?:can you|could you|would you|i want to|i would like to|how do i) know (?:if|whether)\b",
        " ",
        q,
    )
    q = re.sub(r"\b(?:so far|up for grabs)\b", " ", q)
    return " ".join(SHORT.get(w, repair(w)) for w in q.split())


def profile(q):
    # Try exact records before interpreting role aliases. Never repair a name.
    answer = directory_answer(q)
    if answer:
        return answer
    if q in {
        "show me everyone in the club",
        "who is in the gdg club",
        "who is on the gdg team",
    }:
        return directory_answer("gdg team")
    text = re.sub(
        r"\b(?:can|could|would|you|please|kindly|share|give|send|find|me|i|need|want|to|get|where|how|do|reach|out|person|who|is|the|at|of|for|on|from|s|via|profile|linkedin|connect|with|link|gdg|djsce|our|chapter|club|details|directory|info|show|in the directory|contact)\b",
        " ",
        q,
    )
    text = " ".join(text.split())
    if not text:
        return None
    if re.search(r"\b(?:heads?|leads?|leading|runs?|in charge of|handles)\b", q):
        role = re.sub(
            r"\b(?:heads?|leads?|leading|runs?|handles|department|team|in charge)\b",
            " ",
            text,
        )
        role = " ".join(role.split())
        role = {
            "tech": "technical",
            "dev": "development",
            "machine learning": "ml",
            "creative": "creatives",
            "event": "events",
        }.get(role, role)
        if role == "co":
            return directory_answer("co lead")
        if not role and set(q.split()) & {
            "gdg",
            "club",
            "profile",
            "linkedin",
            "directory",
        }:
            return directory_answer("lead")
        if role in {
            "development",
            "technical",
            "ml",
            "creatives",
            "marketing",
            "logistics",
            "events",
            "publicity",
        }:
            return directory_answer(role + " head")
        return None
    if set(q.split()) & {
        "linkedin",
        "profile",
        "gdg",
        "djsce",
        "connect",
        "reach",
        "who",
        "directory",
    }:
        return directory_answer(text)
    return None


# For each intent, at least one cue must be present and *every* remaining
# content word must be explained. Unknown qualifiers do not get discarded.
PATTERNS = {
    "Registration": (
        "fees fee cost costs pay paid free charges charge price payment registration register signup apply application applications deadline",
        "now still or till filling must enter participate join entry participating anything money amount rupees rs attending attend close closes closing closed open opens opened opening end ends last date day time when where link form complete submit starts start started began begin begins process deadline portal platform register registering window until before needed required need place take part",
    ),
    "Eligibility": (
        "eligible eligibility qualify qualifies undergraduate undergraduates undergrad undergrads",
        "if only aa student students year first second third fourth college apply enter signup register participate join take part participation criteria requirements needed allowed",
    ),
    "Team size": (
        "team teams group squad solo alone individually individual teammates duo pair",
        "permitted each single big small large sizes size capacity limit cap members member maximum minimum number count people friends friend participants students person persons players hackers teammates per own only go going possible participate join enter apply signup register form make consist include allowed take part without need must needed fit bring required compete together myself participation or teammate one two three four five six by just",
    ),
    "Schedule": (
        "when schedule timetable timing timings itinerary dates date duration long hours days start end timeline",
        "happening and time times run ran runs running begin began begins starts started finish finishes ended ends last lasted day happen happens happened held take place took taking kick off wrapped up go goes span exactly",
    ),
    "Venue": (
        "where venue location address city campus mode offline online virtual person held",
        "or happen happened taking take took place hosted located happening going go conducted organized organised exactly attend physical college which held",
    ),
    "Sponsors": (
        "sponsor sponsors sponsored sponsoring sponsorship backing backed fund funded funding supporting supported partners",
        "companies company brands brand businesses corporate organizations organisations names name key major list title behind this all involved financial financially supporting money put into partnership partnered",
    ),
    "Organizers": (
        "organizers organisers organizer organiser organized organised organizing organising hosts hosting hosted running ran behind contact put",
        "or help point main committee show people putting put together responsible clubs club team groups names name run conducting conducted reach connect get touch handling managed managing",
    ),
    "Prizes": (
        "prize prizes reward rewards money cash perks incentives award awards winnings credits prizepool",
        "out only and position runners total pool winning won winner winners team teams get got receive received take home much worth win amount top first second third 1st 2nd 3rd place runner up offered offers offer available breakdown value given away extra benefits goodies earn giving distributed",
    ),
    "Winners": (
        "win won winners winning",
        "teams team actually total as number count prizes places top declared selected crowned there",
    ),
    "Judging": (
        "judged judging scored scoring evaluated evaluation decide decided chosen criteria",
        "winner winners solutions solution submissions basis use work projects project teams judges based evaluate assess assessed used decide pick selecting select chosen winning selected",
    ),
    "Selection": (
        "rounds round stages stage phases screening selection shortlisted shortlisting",
        "number total count teams team go went through clear get process involved different resume required need pass happen happened has got",
    ),
    "Evaluation rounds": (
        "judging mentoring evaluation",
        "rounds round stages on site offline total number",
    ),
    "Participation": (
        "turnout attendance attended attending participated participants shortlisted selected registrations",
        "total actually number count people students teams hackers folks there selected got finally final made cut showed up came took part competition",
    ),
    "Certificates": (
        "certificate certificates merch merchandise swag goodies",
        "participation receive get got getting given give out participants everyone everyone any provide provided available",
    ),
    "Rules": (
        "rules rule keeps keep guidelines nda waiver ownership owns own regulations",
        "after build hack follow conduct code sign signing needed need must required compulsory project projects work rights solution submission submitted solutions submissions intellectual property non disclosure agreement",
    ),
    "Domains": (
        "domains tracks themes categories fields areas",
        "work available offered choose options problem statements technology tech different compete",
    ),
}

_FUNCTION_WORDS = """a an the hi hello hey please thanks thank kindly just wondering tell let know
give share show explain see looking details information info about for i d like want wanted
me us you your could would can should my our we it this that event hackathon hackniche
2026 4.0 was were there are is am do does did had have has been being be will
what whats s how who which much many any of in at on with by from to up per
actually really exactly all competition during back also mind bro their"""
GENERIC = frozenset(_FUNCTION_WORDS.split())


# Compile once. Cues identify the subject, context limits what it can answer.
RULES = {
    topic: (set(cues.split()), set((cues + " " + context).split()))
    for topic, (cues, context) in PATTERNS.items()
}


def intent(q):
    tokens = set(q.split())
    words = tokens - GENERIC
    count = bool(tokens & {"many", "count", "number", "total"})
    # A past personal action is a status check, not an FAQ about the fee.
    if re.search(
        r"\b(?:did|have) (?:i|we) (?:register|signup|apply|pay)\b", q
    ) and not tokens & {"how", "where"}:
        return None
    if words == {"when"} and not tokens & {"hackniche", "event", "hackathon"}:
        return None
    if "much" in tokens and words & RULES["Sponsors"][0]:
        return None
    if (
        words & {"sponsor", "sponsors", "sponsored"}
        and "number" in words
        and "phone" not in words
    ):
        return (
            "Sponsors"
            if words <= {"number", "sponsors", "total"} and "sponsors" in words
            else None
        )
    if (
        "who" in tokens
        and words & {"team", "teams"}
        and words & {"win", "won", "winning", "winners"}
    ):
        return None
    if words == {"running"} and "show" not in tokens:
        return None
    if not words or words in (
        {"put"},
        {"person"},
        {"behind"},
        {"own"},
        {"get"},
        {"criteria"},
    ):
        return None
    if "who" in tokens and words <= {
        "allowed",
        "eligible",
        "signup",
        "apply",
        "register",
        "enter",
        "participate",
        "join",
        "take",
        "part",
        "students",
    }:
        return "Eligibility"
    if (
        words
        <= {
            "students",
            "student",
            "allowed",
            "first",
            "year",
            "take",
            "part",
            "enter",
            "participate",
            "apply",
            "join",
            "signup",
            "register",
        }
        and "students" in words
    ):
        return "Eligibility"
    # Asking for sponsors differs from asking where to send a payment.
    if (
        words == {"paid"}
        and "who" in tokens
        and "for" in tokens
        and tokens & {"hackathon", "event", "hackniche"}
    ):
        return "Sponsors"
    if "who" in tokens and words & {
        "pay",
        "paid",
        "won",
        "winning",
        "winners",
        "winner",
    }:
        return None
    if (
        "who" in tokens
        and words & {"get", "got", "received"}
        and words & {"prize", "prizes", "cash", "money", "awards"}
    ):
        return None
    if (
        words & {"win", "won", "winner", "winners", "winning"}
        and words & {"get", "got", "receive", "received", "home"}
        and words
        <= {
            "winning",
            "team",
            "teams",
            "winners",
            "winner",
            "win",
            "won",
            "get",
            "got",
            "receive",
            "received",
            "take",
            "home",
        }
    ):
        return "Prizes"
    # Only numeric team sizes are removable. Never drop edition years.
    if words & {"team", "teams", "group", "squad"} and not words & {
        "winner",
        "winners",
        "won",
        "prize",
        "prizes",
    }:
        words = {w for w in words if not (w.isdigit() and len(w) <= 2)}
    if "3" in words and "top" in words and words & {"prize", "prizes", "cash", "money"}:
        words = words - {"3"}
    if count and words in (
        {"teams"},
        {"teams", "made", "cut"},
        {"people", "took", "part"},
        {"people", "registered"},
    ):
        return "Participation"
    if (
        words & {"judging", "evaluation", "mentoring", "offline"}
        and words & {"round", "rounds", "stages"}
        and words
        <= {
            "judging",
            "evaluation",
            "mentoring",
            "round",
            "rounds",
            "stages",
            "on",
            "site",
            "offline",
            "total",
        }
    ):
        return "Evaluation rounds"
    if words & {"selected", "shortlisted"} and words <= {
        "teams",
        "selected",
        "shortlisted",
        "participants",
        "people",
        "total",
        "number",
        "got",
    }:
        return "Participation" if count else None
    if words in ({"registrations"}, {"registrations", "got"}):
        return "Participation" if count else "Registration"
    if words == {"participants", "team"} and tokens & {"in", "per", "on", "each"}:
        return "Team size"
    if words == {"people", "attending"} and not count:
        return None
    if (
        words <= {"24", "one", "hour", "hours", "duration", "long"}
        and "24" in words
        and words & {"hour", "hours"}
    ):
        return "Schedule"

    matches = []
    for topic, (cues, allowed) in RULES.items():
        if not words & cues or not words <= allowed:
            continue
        if topic == "Winners" and not count:
            continue
        if topic == "Evaluation rounds" and not words & {"rounds", "round", "stages"}:
            continue
        if topic == "Prizes" and words <= {"cash", "money", "amount"}:
            continue
        if (
            topic == "Team size"
            and words & {"participants", "students"}
            and "teams" in words
        ):
            continue
        if topic == "Sponsors" and words & {"money", "amount"}:
            continue
        matches.append(topic)
    return matches[0] if len(matches) == 1 else None
