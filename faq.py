"""Only answer complete, recognized requests for the archived edition."""

import re

from directory import normalize
from matching import intent, prepare, profile
from rounds import Session, round_request

SITE = "https://hackniche4.vercel.app/"
DEV = "https://hackniche4-0.devfolio.co/"
TIME = DEV + "schedule"
REPORT = "https://www.djsce.ac.in/images/IT%202026-27/GDG%20Annual%20Report%2025-26.pdf#page="
CASH = "The three listed places were ₹50,000, ₹30,000 and ₹20,000 respectively (₹1 lakh total)."
PERKS = "Devfolio also advertised $300, $150 and $75 in winner credits, Featherless AI inference for participants and one month of n8n Cloud Pro per team."

APPLICATION_GUIDE = (
    "Devfolio’s usual steps for offline events"
    "\n1. Open the event on Devfolio and sign in."
    "\n2. Review profile sharing and complete the application form."
    "\n3. Create a team or join with an invite code. The 4.0 team size was 2–4."
    "\n4. Once everyone joins, the team admin submits the application for review."
)
REGISTRATION_STEPS = (
    "Registration",
    "",
    "HackNiche 4.0 applications closed on 18 March 2026. Entry was free on Devfolio. "
    + DEV
    + "\n"
    + APPLICATION_GUIDE,
    "https://guide.devfolio.co/docs/guide/participating-in-hackathons/offline-hackathons",
    "Devfolio · Offline application guide",
)

# Label, recognized phrases, answer, evidence, location
FAQ = [
    (
        "Registration",
        r"how (?:do|can|did) i register|when (?:is|was) (?:the )?registration deadline|when (?:do|did) registrations? (?:close|open)|registration(?:s| fees?| cost| deadline| dates?)?|register|apply|sign up|registration open|application(?:s| deadline)?|deadline|fees?|cost|free",
        "Applications closed. Registration was free on Devfolio from 24 February to 18 March 2026 at 11:59 pm IST. "
        + TIME,
        DEV,
        "Devfolio · Overview",
    ),
    (
        "Eligibility",
        r"who can participate|eligible to join|enter|eligibility|eligible|participate|join|apply as an undergraduate|undergraduates?|first year students?",
        "All undergraduate students were eligible for HackNiche 4.0.",
        SITE,
        "Event FAQ · Am I eligible?",
    ),
    (
        "Team size",
        r"team of [0-9]+|(?:people|members?|students) (?:per |in (?:a |one )?)team|(?:maximum |minimum )?team(?:s| size| members?| limit)?|members?|people|solo|alone|individually|individual|participate (?:solo|alone|as an individual)|join solo",
        "Teams had 2–4 students. Solo entries were outside the listed team size.",
        DEV,
        "Devfolio · Team size",
    ),
    (
        "Schedule",
        r"when does the event start|when does it start|timetable|schedule|timings?|dates?|timeline|duration|start|end|when|how long",
        "Devfolio listed 25 March 2026 at 11 am to 26 March at 10:15 am IST. The organizers described this as a 24-hour hackathon. "
        + SITE,
        TIME,
        "Devfolio · Schedule",
    ),
    (
        "Rules",
        r"competition rules|see the guidelines|guidelines|rules?|nda|waiver|ownership|owns (?:the )?(?:code|solutions?|submissions?)|code of conduct",
        "Devfolio’s code of conduct applied. Shortlisted participants had to sign a waiver and NDA. The listing assigned ownership of all submitted solutions to DJSCE Synapse and GDG DJSCE.",
        DEV,
        "Devfolio · Note and Rules",
    ),
    (
        "Venue",
        r"where is the event held|where is the location|where is hackniche held|where|location|venue|address|online|offline|mode|held",
        "The event was offline at DJ Sanghvi College of Engineering, Vile Parle, Mumbai, opposite Cooper Hospital.",
        SITE,
        "Event site · About and Contact",
    ),
    (
        "Prizes",
        r"prizes and rewards|prize (?:money|pool)|prizes?|rewards?|perks?|partner perks|winner credits|cash prizes|prize breakdown",
        CASH
        + " "
        + PERKS
        + "\nGDG also reports goodies and certificates of excellence for top teams. "
        + REPORT
        + "18",
        DEV,
        "Devfolio · Prizes",
    ),
    (
        "Domains",
        r"tracks?|domains?|themes?",
        "The listed domains were AI, machine learning and web app development.",
        DEV,
        "Devfolio · Domains",
    ),
    (
        "Selection",
        r"selection(?: process)?|rounds?|screening|shortlisting|format|stages?",
        "Two stages overall — résumé screening and an offline build. The on-site schedule shows two mentoring rounds and two evaluation rounds.\n"
        + Session().describe()
        + "\n"
        + REPORT
        + "19",
        SITE,
        "Event site · About",
    ),
    (
        "Certificates",
        r"certificates?|swag|goodies",
        "The event FAQ promised certificates and swag for participants and winners.",
        SITE,
        "Event FAQ · Swag and prizes",
    ),
    (
        "Sponsors",
        r"title sponsor|sponsor list|sponsors?|sponsored|sponsorship partners|partners",
        "GDG listed 10 sponsors. Vartul was the title sponsor. n8n, v0 and Google Cloud provided in-kind support. KLAW supplied snacks, ETTaRRA beverages, Red Bull energy drinks, Supply6 supplements and Urban Platter gifts. Featherless.ai supported inference.",
        REPORT + "18",
        "GDG annual report · pp. 18–19",
    ),
    (
        "Winners",
        r"winning teams?|winners?|teams won|prize winners|prize places",
        CASH
        + " "
        + DEV
        + "\nThe report shows three prize cheques. I couldn’t verify the individual headcount or team names.",
        REPORT + "23",
        "GDG annual report · Winners, p. 23",
    ),
    (
        "Judging",
        r"judging(?: criteria)?|evaluation criteria|winners (?:decided|chosen|selected)|judged",
        "The judges considered innovation, feasibility and impact. GDG reports over 4,000 registrations and 39 shortlisted teams with 143 participants.",
        REPORT + "18",
        "GDG annual report · Outcomes, p. 18",
    ),
    (
        "Evaluation rounds",
        r"(?:evaluation|judging|mentoring|offline|on site) rounds?",
        "There were two mentoring rounds and two judging rounds on campus.\n"
        + Session().describe(),
        REPORT + "19",
        "GDG annual report · Event schedule, p. 19",
    ),
    (
        "Participation",
        r"participants|teams (?:participated|shortlisted|selected)|people participated|participation|registration count",
        "GDG recorded over 4,000 registrations. It selected 39 teams comprising 143 participants.",
        REPORT + "18",
        "GDG annual report · p. 18",
    ),
    (
        "Organizers",
        r"organi[sz]ers?|organi[sz]ed|hosts?|hosted|event contacts?|contact(?: the)? organi[sz]ers?|contact|connect with (?:the )?organi[sz]ers?",
        "GDG DJSCE and DJSCE Synapse organized HackNiche 4.0. Devfolio named Sanmesh Desai and Vanshita Shah for queries. The event site listed Sanmesh Desai and Chintan Dodia. "
        + SITE
        + "\nFor GDG roles and LinkedIn links, ask for the GDG team.",
        DEV,
        "Devfolio · Event contacts",
    ),
    (
        "About",
        r"about hackniche",
        "HackNiche 4.0 was a national hackathon hosted by DJSCE Synapse and GDG DJSCE on 25–26 March 2026.",
        DEV,
        "Devfolio · Overview",
    ),
]


def lookup(question, last_label=None):
    q = normalize(question)
    # Edition numbers must not be mistaken for a proposed team size.
    if re.search(r"\b(?:hack ?niche|edition) (?!4\.0\b|2026\b)\d", q):
        return None
    if q in {
        "what do the organizers do",
        "what do the organisers do",
        "who are the gdg djsce staff",
        "gdg djsce staff",
        "gdg djsce team members",
    }:
        q = "gdg team"
    if q in {
        "sanmesh desai",
        "who is sanmesh desai",
        "sanmesh desai linkedin",
        "linkedin for sanmesh desai",
    }:
        return (
            "Contact",
            "",
            "Devfolio named Sanmesh Desai as an event contact. I couldn’t verify a LinkedIn link from the GDG directory.",
            DEV,
            "Devfolio · Event contacts",
        )
    if q in ("hackniche", "hackniche 4.0", "hackathon", "about") or re.fullmatch(
        r"(what is|what was|tell me about) (the )?(hackniche|hackathon)( 4.0)?", q
    ):
        return FAQ[-1]
    session = round_request(q, last_label)
    if session:
        return ("Round schedule", "", session.describe(), REPORT + "19", session.label)
    person = profile(q)
    if person:
        return person
    cleaned = prepare(q)
    topic = intent(cleaned)
    if topic:
        return next(entry for entry in FAQ if entry[0] == topic)
    # Only a complete short alias can match here. Never discard qualifiers.
    return next((entry for entry in FAQ if re.fullmatch(entry[1], cleaned)), None)
