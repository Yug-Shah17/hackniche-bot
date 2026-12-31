"""Public GDG directory snapshot, independent of the demo's five inbox roles."""

import json
import re
from pathlib import Path

TEAM = "https://gdg-djsce.vercel.app/team"
JUNIOR = TEAM + "/cocom"
ROSTER = json.loads(Path(__file__).with_name("directory.json").read_text())
LEADS = ROSTER["leads"]
COMMITTEE = ROSTER["committee"]


def normalize(text):
    return " ".join(re.findall(r"\d+\.\d+|[^\W_]+", text.lower()))


def directory_answer(q):
    query = re.sub(
        r"\b(?:gdg(?: djsce)?|djsce|on linkedin|linkedin|profile|link|contact|connect with|how can i|who is|who are|the|at|of|for|from|show me|please|s)\b",
        " ",
        q,
    )
    query = " ".join(query.split())
    if (
        query
        in {
            "who all work in",
            "who all works in",
            "who works in",
            "who work in",
            "who all are in",
            "who all are",
            "who all work at",
            "who works",
            "who all work",
            "who",
            "team members",
        }
        and "gdg" in q
    ):
        query = "directory"
    if not query and ("linkedin" in q or "gdg" in q):
        query = "directory"
    if query in {
        "directory",
        "staff",
        "organizers",
        "organisers",
        "team",
        "members",
        "committee",
        "leadership",
        "core team",
        "who works in",
        "who all work in",
        "who all are in",
        "network professionally",
    } and (
        "gdg" in q
        or "linkedin" in q
        or query
        in {
            "directory",
            "staff",
            "leadership",
            "core team",
            "network professionally",
        }
    ):
        body = (
            "GDG DJSCE’s public team page lists these roles. Ask for a full name to get a published LinkedIn link.\n"
            + "\n".join(f"{name} · {role}" for name, role, _ in LEADS)
            + f"\nCo-committee by department — {JUNIOR}"
        )
        return ("Directory", "", body, TEAM, "GDG DJSCE · Team")
    if query in {"technical head", "development head"}:
        query = "technical head development"
    departments = {normalize(row[1]) for row in COMMITTEE}
    dept = re.sub(r"\b(?:co committee|cocom|team|department|members|and)\b", " ", query)
    dept = " ".join(dept.split())
    if query in {"co committee", "cocom", "junior squad"} or dept in departments:
        body = "GDG DJSCE co-committee\n" + "\n".join(
            role + " — " + ", ".join(name for name, r, _ in COMMITTEE if r == role)
            for role in dict.fromkeys(row[1] for row in COMMITTEE)
            if not dept or dept == "junior squad" or normalize(role) == dept
        )
        return ("Co-committee", "", body, JUNIOR, "GDG DJSCE · Co-committee")
    if not query:
        return None
    for rows, url, label in [
        (LEADS, TEAM, "Team"),
        (COMMITTEE, JUNIOR, "Co-committee"),
    ]:
        hits = [
            (name, role, link)
            for name, role, link in rows
            if query in {normalize(name), normalize(role)}
        ]
        if hits:
            lines = ["GDG DJSCE · " + label]
            for name, role, link in hits:
                lines.append(
                    f"{name} · {role}\n"
                    + (link or "No LinkedIn link listed on this page.")
                )
            return ("Profile", "", "\n".join(lines), url, "GDG DJSCE · " + label)
    return None
