"""Local simulation of one five-organizer group. Writes run inside server.execute."""

import os
import re
import uuid

GROUP = "demo-organizers"
MEMBERS = frozenset(f"org{number}" for number in range(1, 6))
HELP = "Reply to the question or type @bot Q2 followed by your answer. Nothing was forwarded."

SCHEMA = """
CREATE TABLE IF NOT EXISTS wa_telegram_route(
 ticket INTEGER PRIMARY KEY REFERENCES messages(id), group_id INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS group_posts(
 serial INTEGER PRIMARY KEY AUTOINCREMENT,
 ticket INTEGER UNIQUE NOT NULL REFERENCES tickets(id),
 post_id TEXT UNIQUE NOT NULL,
 body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS group_events(
 external TEXT PRIMARY KEY,
 notice TEXT);
CREATE TABLE IF NOT EXISTS group_answers(
 serial INTEGER PRIMARY KEY REFERENCES group_posts(serial),
 external TEXT UNIQUE REFERENCES group_events(external),
 organizer TEXT NOT NULL,
 reply INTEGER UNIQUE NOT NULL REFERENCES outbox(id),
 delivery TEXT NOT NULL DEFAULT 'queued'
 CHECK(delivery IN ('queued','failed','uncertain','sent')));
"""

MENTION = re.compile(r"^@\s*bot\b", re.IGNORECASE)
TARGET = re.compile(r"^(?:q|#)([1-9][0-9]{0,8})(?:\s*:\s*|\s+|$)", re.IGNORECASE)
REFERENCE = re.compile(r"\bq\s*\d|#|@\s*bot\b", re.IGNORECASE)


def enabled():
    return os.getenv("WA_GROUP_DEMO") == "1"


def telegram_bridge():
    if enabled() or os.getenv("TELEGRAM_WA_BRIDGE") != "1":
        return None, frozenset()
    group = os.getenv("TELEGRAM_GROUP_ID", "")
    members = [s.strip() for s in os.getenv("TELEGRAM_ORGANIZER_IDS", "").split(",")]
    single_test = (
        os.getenv("HACKLINE_PRIVATE_TEST") == "1"
        and os.getenv("HACKLINE_SINGLE_ORGANIZER_TEST") == "1"
    )
    expected = 1 if single_test else 5
    if (
        not re.fullmatch(r"-[1-9][0-9]{0,17}", group)
        or len(members) != expected
        or len(set(members)) != expected
        or not all(re.fullmatch(r"[1-9][0-9]{0,17}", m) for m in members)
        or (single_test and not re.fullmatch(r"[1-9][0-9]{6,14}", os.getenv("WA_TEST_RECIPIENT", "")))
    ):
        return None, frozenset()
    return int(group), frozenset(map(int, members))


def parse_answer(text, quoted):
    body = text.strip()
    mention = MENTION.match(body)
    if not (mention or quoted):
        return None
    if mention:
        body = body[mention.end() :].strip()
    target = TARGET.match(body)
    if target:
        body = body[target.end() :].strip()
    if not (quoted or target) or not 1 <= len(body) <= 1000 or REFERENCE.search(body):
        raise ValueError
    return int(target[1]) if target else None, body


PRIVATE = re.compile(
    r"@|://|www\.|\b\w+\.(?:com|org|net|in|io)\b|(?:\d[\s().+-]*){4}"
    r"|\b(?:password|pin|my name is|my number|registration id|team code)\b",
    re.IGNORECASE,
)


def public_question(text):
    if PRIVATE.search(text):
        return "Private question. Please ask for a redacted version."
    return " ".join(text.split())[:600]


def publish(db, ticket):
    row = db.execute(
        """SELECT m.body,i.priority FROM tickets t JOIN messages m USING(id)
           JOIN intake i USING(id) WHERE t.id=? AND i.held IS NULL
           AND m.external IS NOT NULL AND t.reply IS NULL AND t.owner IS NULL
           AND NOT EXISTS (SELECT 1 FROM group_posts WHERE ticket=t.id)""",
        (ticket,),
    ).fetchone()
    if row:
        body = (
            "Priority · Safety report. Please respond privately."
            if row[1]
            else public_question(row[0])
        )
        return db.execute(
            "INSERT INTO group_posts(ticket,post_id,body) VALUES(?,?,?)",
            (ticket, uuid.uuid4().hex, body),
        ).lastrowid
    return None


def receive(db, event, post):
    if event.group != GROUP or event.sender not in MEMBERS:
        return
    if not db.execute(
        "INSERT INTO group_events(external) VALUES(?) ON CONFLICT DO NOTHING",
        (event.external,),
    ).rowcount:
        return

    def clarify(text):
        db.execute(
            "UPDATE group_events SET notice=? WHERE external=?", (text, event.external)
        )

    try:
        answer = parse_answer(event.text, event.quote is not None)
    except ValueError:
        return clarify(HELP)
    if answer is None:
        return
    serial, body = answer
    row = db.execute(
        """SELECT g.serial,t.id,m.guest,t.owner,t.reply,i.held
           FROM group_posts g JOIN tickets t ON t.id=g.ticket
           JOIN messages m ON m.id=t.id JOIN intake i ON i.id=t.id
           WHERE CASE WHEN ? IS NULL THEN g.serial=? ELSE g.post_id=? END""",
        (event.quote, serial, event.quote),
    ).fetchone()
    if not row:
        if serial or MENTION.match(event.text.strip()):
            clarify("Unknown question. " + HELP)
        return
    number, ticket, recipient, owner, reply, held = row
    if serial and number != serial:
        return clarify("The quote and number disagree. " + HELP)
    if owner or reply or held:
        return clarify(f"Q{number} is no longer open. Nothing was forwarded.")
    mid = post(db, recipient, f"An organizer replied · Q{number}", body)
    db.execute(
        "UPDATE tickets SET owner=?,reply=? WHERE id=?",
        (event.sender, mid, ticket),
    )
    db.execute(
        "INSERT INTO group_answers(serial,external,organizer,reply) VALUES(?,?,?,?)",
        (number, event.external, event.sender, mid),
    )


def record_delivery(db, serial, outcome):
    if outcome not in {"failed", "uncertain", "sent"}:
        raise ValueError
    return bool(
        db.execute(
            "UPDATE group_answers SET delivery=? WHERE serial=? AND delivery='queued'",
            (outcome, serial),
        ).rowcount
    )


def retry_failed(db, serial):
    return bool(
        db.execute(
            "UPDATE group_answers SET delivery='queued' WHERE serial=? AND delivery='failed'",
            (serial,),
        ).rowcount
    )
