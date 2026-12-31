import re

import moderation

SCHEMA = """
CREATE TABLE IF NOT EXISTS approvals(
 id INTEGER PRIMARY KEY REFERENCES tickets(id),
 topic TEXT NOT NULL, answer TEXT NOT NULL, active INTEGER NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_answer ON approvals(topic) WHERE active=1;
"""
SHARED = {
    "a",
    "an",
    "the",
    "for",
    "to",
    "of",
    "we",
    "us",
    "our",
    "can",
    "could",
    "i",
    "are",
    "is",
    "be",
    "do",
    "does",
    "may",
    "will",
    "there",
    "at",
    "in",
    "it",
    "allowed",
    "available",
    "please",
    "hackniche",
    "event",
    "hackathon",
    "participants",
    "students",
    "from",
}
MIXED = {
    "teams",
    "team",
    "teammates",
    "members",
    "together",
    "join",
    "form",
    "make",
    "participate",
    "compete",
    "apply",
    "enter",
    "different",
    "colleges",
    "college",
    "universities",
    "university",
    "inter",
    "cross",
    "mixed",
    "same",
    "on",
    "as",
    "have",
    "include",
    "with",
    "people",
}
MEALS = {
    "food",
    "meals",
    "meal",
    "lunch",
    "dinner",
    "provided",
    "provide",
    "get",
    "served",
    "serve",
    "included",
    "include",
    "organizers",
    "organisers",
}
TRAVEL = {
    "travel",
    "expenses",
    "costs",
    "cost",
    "cover",
    "covered",
    "reimbursed",
    "reimburse",
    "reimbursement",
    "fare",
    "fares",
    "refunded",
}


def topic(text):
    words = set(moderation.fingerprint(text).split()) - SHARED
    if (
        words <= MIXED
        and words & {"different", "cross", "mixed", "inter"}
        and "same" not in words
        and words & {"college", "colleges", "university", "universities"}
        and words & {"team", "teams", "teammates", "together", "members"}
    ):
        return "Mixed-college teams"
    if (
        words <= MEALS
        and words & {"food", "meals", "meal"}
        and words
        & {"provided", "provide", "served", "serve", "included", "include", "get"}
    ):
        return "Meal availability"
    if (
        words <= TRAVEL
        and "travel" in words
        and words
        & {"covered", "cover", "reimbursement", "reimbursed", "reimburse", "refunded"}
    ):
        return "Travel reimbursement"
    return None


def change(db, mid, owner, answer):
    row = db.execute(
        """SELECT q.body FROM tickets t JOIN messages q USING(id)
        LEFT JOIN intake i USING(id) WHERE t.id=? AND t.owner=? AND t.reply IS NOT NULL
        AND coalesce(i.priority,0)=0 AND i.held IS NULL""",
        (mid, owner),
    ).fetchone()
    key = topic(row[0]) if row else None
    if not key:
        raise LookupError
    if answer is None:
        if not db.execute(
            "UPDATE approvals SET active=0 WHERE id=? AND active=1", (mid,)
        ).rowcount:
            raise LookupError
        return
    if (
        len(answer) > 300
        or re.search(
            r"@|://|www\.|\b(?:otp|password|pin)\b|(?:\d\D*){6}", answer, re.IGNORECASE
        )
        or moderation.screen(answer)
    ):
        raise ValueError
    if db.execute(
        "SELECT 1 FROM approvals WHERE topic=? AND active=1", (key,)
    ).fetchone():
        raise LookupError
    db.execute(
        """INSERT INTO approvals VALUES(?,?,?,1)
        ON CONFLICT(id) DO UPDATE SET answer=excluded.answer, active=1""",
        (mid, key, answer),
    )


def lookup(db, text):
    key = topic(text)
    if not key:
        return None
    row = db.execute(
        """SELECT a.answer,t.owner,a.id FROM approvals a JOIN tickets t USING(id)
        WHERE a.topic=? AND a.active=1""",
        (key,),
    ).fetchone()
    if row:
        return key, "", row[0], None, f"Demo FAQ · Approved by {row[1]} · #{row[2]}"
    return None
