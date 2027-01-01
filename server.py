import json
import os
import re
import secrets
import sqlite3
import sys
import time
from collections import OrderedDict
from contextlib import closing, nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlsplit

import approvals
import cloud
import dialogue
import group_flow
import moderation
import orchestration
import preview
from faq import FAQ, lookup
from routing import decide, prior
from semantic import index

ROOT = Path(__file__).parent
PREVIEW = False
DB = ROOT / "inbox.sqlite"


def configure(edition):
    """Choose the edition once at startup, never from a participant request."""
    global PREVIEW, DB
    if edition not in {"4.0", "5.0"}:
        raise ValueError("Choose RELAY_EDITION=4.0 or 5.0")
    PREVIEW = edition == "5.0"
    DB = ROOT / ("preview.sqlite" if PREVIEW else "inbox.sqlite")


def resolve(question, previous, db=None):
    flag = moderation.screen(question)
    if flag:
        return None, {
            "route": "Priority" if flag == moderation.PRIORITY else "Filtered",
            "reason": flag,
            "topic": None,
            "flag": flag,
        }
    answer, info = (
        dialogue.resolve(question, previous) if PREVIEW else decide(question, previous)
    )
    if not answer and db is not None:
        answer = approvals.lookup(db, question)
        if answer:
            info.update(topic=answer[0], route="Approved FAQ", reason=answer[4])
    return answer, info


PEOPLE = ["Mira", "Kabir", "Aanya", "Dev", "Riya"]
GUEST = "local"
WA_WINDOW_SECONDS = 24 * 60 * 60
WAIT = "I couldn’t verify that for HackNiche 4.0. I’ve passed your question to the organizers."
FILES = {
    "/ops": ("ops.html", "text/html"),
    "/ops.css": ("ops.css", "text/css"),
    "/ops.js": ("ops.js", "text/javascript"),
    "/directory.json": ("directory.json", "application/json"),
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/desert.svg": ("desert.svg", "image/svg+xml"),
}


def connection(existing):
    if existing is not None:
        return nullcontext(existing)
    return closing(sqlite3.connect(DB, timeout=8))


def initialize(sample=False, *, session=None):
    with connection(session) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS messages(
          id INTEGER PRIMARY KEY, guest TEXT, sender TEXT, body TEXT, stamp INTEGER,
          url TEXT, label TEXT, external TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS decisions(
          id INTEGER PRIMARY KEY REFERENCES messages(id), details TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS tickets(
          id INTEGER PRIMARY KEY REFERENCES messages(id), owner TEXT, reply INTEGER);
        CREATE TABLE IF NOT EXISTS outbox(
          id INTEGER PRIMARY KEY REFERENCES messages(id), recipient TEXT, body TEXT);
        CREATE TABLE IF NOT EXISTS wa_windows(
          recipient TEXT PRIMARY KEY, last_inbound INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS wa_attempts(
          id INTEGER PRIMARY KEY REFERENCES outbox(id), started INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS outbox_sent(
          id INTEGER PRIMARY KEY REFERENCES outbox(id), remote TEXT);
        """)
        db.executescript(moderation.SCHEMA)
        db.executescript(approvals.SCHEMA)
        db.executescript(group_flow.SCHEMA)
        if sample and not db.execute("SELECT 1 FROM messages LIMIT 1").fetchone():
            with db:
                ask(db, "How many people per team?")
                ask(db, "Can teammates be from different colleges?")


def post(db, guest, sender, body, url=None, label=None, external=None):
    mid = db.execute(
        "INSERT INTO messages VALUES(NULL,?,?,?,?,?,?,?)",
        (guest, sender, body, int(time.time()), url, label, external),
    ).lastrowid
    if guest != GUEST and sender != "You":
        edition = (
            "HackNiche 5.0 preview · 4.0 sample data"
            if PREVIEW
            else "HackNiche 4.0 archive"
        )
        name = (
            "Hackline"
            if PREVIEW and sender == "HackNiche"
            else sender
        )
        text = f"{edition} · {name}\n{body}"
        if url or label:
            text += f"\n{label} — {url}" if url else f"\n{label}"
            if os.getenv("HACKLINE_PRIVATE_TEST") != "1":
                text += "\nReply HUMAN within 15 minutes for organizer review."
        db.execute("INSERT INTO outbox VALUES(?,?,?)", (mid, guest, text))
    return mid


def handoff(db, guest, mid, info, challenge=False):
    reason, notify = moderation.admit(db, mid, info.get("flag"))
    number = None
    if guest != GUEST and PREVIEW and group_flow.enabled():
        number = group_flow.publish(db, mid)
    if reason == moderation.PRIORITY:
        body = "I’ve flagged your report for the organizers. Please leave out passwords and verification codes."
    elif reason == moderation.UPDATE:
        body = "I’ve added this update to your open report."
    elif reason == moderation.REPEAT:
        body = "That question is already in the organizers’ queue."
    elif reason == moderation.OVERFLOW:
        body = "You have several recent questions. I’ve saved this one for review. You can still ask FAQs."
    elif reason:
        body = "This message was filtered. Ask a specific HackNiche question or describe what happened if you’re reporting a problem."
    elif challenge:
        body = "I’ve queued your question for the organizers to review."
    else:
        body = preview.WAIT if PREVIEW else WAIT
    if reason:
        info["route"] = {
            moderation.PRIORITY: "Priority",
            moderation.UPDATE: "Grouped",
            moderation.REPEAT: "Grouped",
        }.get(reason, "Filtered")
        info["reason"] = reason
    # A flood should not produce a flood of outgoing WhatsApp acknowledgements.
    if guest != GUEST and not notify:
        return None
    if guest != GUEST and os.getenv("HACKLINE_PRIVATE_TEST") == "1" and (
        not reason or reason in {moderation.PRIORITY, moderation.OVERFLOW}
    ):
        body = (
            "I saved this question locally for the private test group."
            if (
                guest.startswith("tg:") and os.getenv("HACKLINE_PRIVATE_TG_GROUP") == "1"
            ) or (
                guest == os.getenv("WA_TEST_RECIPIENT")
                and os.getenv("HACKLINE_SINGLE_ORGANIZER_TEST") == "1"
                and group_flow.telegram_bridge()[0] is not None
            )
            else "I saved this question locally for the demo. No organizer was notified."
        )
        if reason == moderation.PRIORITY:
            body += " For urgent help, contact someone on site directly."
    return post(db, guest, "HackNiche", f"Q{number} · {body}" if number else body)


def ask(db, question, guest=GUEST, external=None, inbound_at=None):
    if (
        external
        and db.execute(
            "SELECT 1 FROM messages WHERE external=?", (external,)
        ).fetchone()
    ):
        return
    # Scope the follow-up to this conversation. Any intervening answer resets it.
    last = db.execute(
        """SELECT m.label,m.url,m.body,d.details FROM messages m
           LEFT JOIN decisions d USING(id) WHERE m.guest=? AND m.stamp>=?
           ORDER BY m.id DESC LIMIT 1""",
        (guest, int(time.time()) - 15 * 60),
    ).fetchone()
    previous = {}
    if last and (last[0] or last[2] in dialogue.PROMPTS):
        previous = {
            "label": last[0],
            "url": last[1],
            "body": last[2],
            "topic": json.loads(last[3] or "{}").get("topic"),
        }
    mid = post(db, guest, "You", question, external=external)
    if (
        guest.isdigit()
        and inbound_at is not None
        and 0 <= time.time() - inbound_at < WA_WINDOW_SECONDS
    ):
        db.execute(
            """INSERT INTO wa_windows VALUES(?,?)
               ON CONFLICT(recipient) DO UPDATE SET
               last_inbound=max(last_inbound,excluded.last_inbound)""",
            (guest, inbound_at),
        )
        group_id, _ = group_flow.telegram_bridge()
        private_single = (
            os.getenv("HACKLINE_PRIVATE_TEST") == "1"
            and os.getenv("HACKLINE_SINGLE_ORGANIZER_TEST") == "1"
        )
        if PREVIEW and group_id is not None and (
            not private_single or guest == os.getenv("WA_TEST_RECIPIENT")
        ):
            db.execute("INSERT INTO wa_telegram_route VALUES(?,?)", (mid, group_id))
    if (
        PREVIEW
        and (guest.isdigit() or guest.startswith("tg:"))
        and moderation.fingerprint(question) in {"hi", "hello", "hey"}
    ):
        _, notify = moderation.admit(db, mid, "Chatter")
        if notify:
            post(
                db,
                guest,
                "Hackline",
                "Hi! I’m Hackline, an independent student demo by Yug Shah. "
                "Ask me about team size, eligibility or registration. "
                "I use HackNiche 4.0 examples. HackNiche 5.0 details are unconfirmed.",
            )
        return
    if guest != GUEST and re.fullmatch(
        r"(?:(?:ask|talk to|speak to|connect me to) (?:an? )?)?(?:human|organizer|organiser)(?: please)?",
        moderation.fingerprint(question),
    ):
        # Resolve only the latest sourced reply from this sender. A second
        # command or expired reference must not open a ticket for "Human".
        details = json.loads(last[3] or "{}") if previous else {}
        if details.get("questionId") and details.get("topic"):
            handoff(db, guest, details["questionId"], {}, challenge=True)
        else:
            post(
                db,
                guest,
                "HackNiche",
                "No recent answer to forward. Please send the full question if you still need help.",
            )
        return
    answer, info = resolve(question, previous, db)
    if answer:
        response = post(db, guest, "HackNiche", *answer[2:])
    else:
        response = handoff(db, guest, mid, info)
        if response is None:
            return
    info["questionId"] = mid
    db.execute("INSERT INTO decisions VALUES(?,?)", (response, json.dumps(info)))


def compare(data, *, session=None):
    """Stateless sandbox. Never write a test chat or enqueue a message."""
    turns = data.get("turns")
    if not isinstance(turns, list) or not 1 <= len(turns) <= 6:
        raise ValueError
    previous = {}
    old_label = None
    for text in turns:
        question = clean({"body": text})
        old = lookup(question, old_label)
        old_label = old[4] if old else None
        with connection(session) as db:
            current, info = resolve(question, previous, db)
        previous = prior(current)
    return {"old": prior(old), "current": previous, "decision": info}


def clean(data):
    body = data.get("body")
    if not isinstance(body, str) or not 1 <= len(body.strip()) <= 1000:
        raise ValueError
    return body.strip()


def whatsapp_error_reason(exc):
    if not isinstance(exc, HTTPError) or type(exc.code) is not int:
        return type(exc).__name__
    reason = f"HTTP {exc.code}"
    try:
        data = json.loads(exc.read(8192))
        error = data.get("error", {}) if isinstance(data, dict) else {}
        if isinstance(error, dict):
            for label, key in (("code", "code"), ("subcode", "error_subcode")):
                value = error.get(key)
                if type(value) is int and 0 <= value <= 999999999:
                    reason += f" {label} {value}"
    except (OSError, ValueError, TypeError, AttributeError):
        return reason
    return reason


def flush_outbox(transport=cloud.urlopen, *, recipient_filter=None):
    """Reserve each eligible send before network I/O. Unconfirmed attempts need review."""
    if os.getenv("WA_SEND") != "1":
        return []
    phone = os.getenv("WA_PHONE_ID", "")
    token = os.getenv("WA_ACCESS_TOKEN", "")
    version = os.getenv("WA_API_VERSION", "v22.0")
    if not (phone and token):
        return []
    sent = []
    with closing(sqlite3.connect(DB, timeout=8)) as db:
        rows = db.execute(
            """SELECT o.id, o.recipient, o.body FROM outbox o
               JOIN wa_windows w ON w.recipient=o.recipient
               WHERE o.id NOT IN (SELECT id FROM outbox_sent)
               AND o.id NOT IN (SELECT id FROM wa_attempts)
               AND w.last_inbound > ? ORDER BY o.id""",
            (int(time.time()) - WA_WINDOW_SECONDS,),
        ).fetchall()
        for oid, recipient, body in rows:
            if not recipient.isdigit() or (
                recipient_filter is not None and recipient != recipient_filter
            ):
                continue
            with db:
                db.execute("BEGIN IMMEDIATE")
                now = int(time.time())
                reserved = db.execute(
                    """INSERT OR IGNORE INTO wa_attempts
                       SELECT ?, ? FROM wa_windows WHERE recipient=?
                       AND last_inbound > ? AND last_inbound <= ?""",
                    (oid, now, recipient, now - WA_WINDOW_SECONDS, now),
                ).rowcount
            if not reserved:
                continue
            try:
                remote = cloud.send(
                    phone, recipient, body, version, token, transport=transport
                )
            except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
                reason = whatsapp_error_reason(exc)
                print(
                    f"Review WhatsApp outbox {oid} before retry ({reason})",
                    file=sys.stderr,
                    flush=True,
                )
                continue
            with db:
                db.execute("INSERT INTO outbox_sent VALUES(?, ?)", (oid, str(remote)))
            sent.append((oid, remote))
    return sent


def execute(route, data, *, session=None):
    if route == "/compare":
        return compare(data, session=session)
    with connection(session) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN" if route in ("/state", "/review") else "BEGIN IMMEDIATE")
        if route == "/review":
            return moderation.review(db, data)
        if route in ("/approve", "/withdraw"):
            if data.get("owner") not in PEOPLE or type(data.get("id")) is not int:
                raise ValueError
            approvals.change(
                db,
                data["id"],
                data["owner"],
                clean(data) if route == "/approve" else None,
            )
        elif route in ("/filter", "/restore"):
            if data.get("owner") not in PEOPLE or type(data.get("id")) is not int:
                raise ValueError
            moderation.change(db, data["id"], route == "/restore")
            if route == "/restore" and PREVIEW and group_flow.enabled():
                group_flow.publish(db, data["id"])
        elif route == "/ask":
            ask(db, clean(data))
        elif route == "/escalate":
            # Only the latest local bot answer can be challenged. The guest
            # and source question come from server records, never client text.
            row = db.execute(
                """SELECT m.id, d.details FROM messages m LEFT JOIN decisions d USING(id)
                              WHERE guest=? ORDER BY m.id DESC LIMIT 1""",
                (GUEST,),
            ).fetchone()
            if (
                not row
                or not row["details"]
                or type(data.get("id")) is not int
                or data["id"] != row["id"]
            ):
                raise LookupError
            info = json.loads(row["details"])
            if not info.get("topic") or not info.get("questionId"):
                raise LookupError
            handoff(db, GUEST, info["questionId"], {}, challenge=True)
        elif route == "/webhook":
            for event in data:
                if isinstance(event, cloud.GroupEvent):
                    if PREVIEW and group_flow.enabled():
                        group_flow.receive(db, event, post)
                elif isinstance(event, cloud.DirectEvent):
                    ask(db, event.text, event.sender, event.external, event.timestamp)
                else:
                    external, guest, body = event
                    ask(db, body, guest, external)
            return {}
        elif route in ("/claim", "/reply"):
            owner, mid = data.get("owner"), data.get("id")
            if owner not in PEOPLE or type(mid) is not int:
                raise ValueError
            if route == "/claim":
                if not db.execute(
                    """UPDATE tickets SET owner=? WHERE id=? AND owner IS NULL
                       AND id NOT IN (SELECT id FROM intake WHERE held IS NOT NULL)""",
                    (owner, mid),
                ).rowcount:
                    raise LookupError
            else:
                row = db.execute(
                    """SELECT guest FROM messages JOIN tickets USING(id)
                                    WHERE id=? AND owner=? AND reply IS NULL""",
                    (mid, owner),
                ).fetchone()
                if not row:
                    raise LookupError
                rid = post(db, row["guest"], owner, clean(data))
                db.execute("UPDATE tickets SET reply=? WHERE id=?", (rid, mid))
        elif route != "/state":
            raise ValueError
        return {
            "filtered": db.execute(
                "SELECT count(*) FROM intake WHERE held IS NOT NULL"
            ).fetchone()[0],
            "people": PEOPLE,
            "preview": PREVIEW,
            "publicDemo": session is not None,
            "semantic": index() is not None,
            "topics": [x[0] for x in FAQ[:6]],
            "messages": [
                {**m, "decision": json.loads(m["decision"] or "null")}
                for m in db.execute(
                    """SELECT m.id,sender,body,stamp,url,label,d.details AS decision
                       FROM (SELECT * FROM messages WHERE guest=? ORDER BY id DESC LIMIT 100) m
                       LEFT JOIN decisions d USING(id) ORDER BY m.id""",
                    (GUEST,),
                )
            ],
            "tickets": [
                {
                    **t,
                    "candidate": approvals.topic(t["body"])
                    if t["reply"] and not t["priority"]
                    else None,
                }
                for t in db.execute("""
                        SELECT t.id, t.owner, q.body, q.stamp, a.body AS reply, f.answer AS approved,
                               coalesce(i.priority,0) AS priority,
                               coalesce(i.copies,1) AS copies,
                               (SELECT count(*) FROM intake k WHERE k.parent=t.id) AS updates,
                               CASE WHEN q.guest='local' THEN 'Demo participant' ELSE 'WhatsApp' END AS channel
                        FROM tickets t JOIN messages q ON q.id=t.id
                        LEFT JOIN approvals f ON f.id=t.id AND f.active=1
                        LEFT JOIN messages a ON a.id=t.reply LEFT JOIN intake i ON i.id=t.id
                        WHERE i.held IS NULL ORDER BY priority DESC,t.id DESC""")
            ],
        }


DEMO_COOKIE = "__Host-hackline"
DEMO_SESSIONS = OrderedDict()
DEMO_LOCK = Lock()


class Handler(BaseHTTPRequestHandler):
    session_cookie = None
    recipient_filter = None

    def browser_request(self, route, data):
        if os.getenv("RELAY_PUBLIC_DEMO") != "1":
            return execute(route, data)
        token = next(
            (
                part.strip().partition("=")[2]
                for part in self.headers.get("Cookie", "").split(";")
                if part.strip().startswith(DEMO_COOKIE + "=")
            ),
            "",
        )
        with DEMO_LOCK:
            now = time.monotonic()
            while DEMO_SESSIONS and next(iter(DEMO_SESSIONS.values()))[0] <= now:
                DEMO_SESSIONS.popitem(last=False)[1][1].close()
            if token in DEMO_SESSIONS:
                _, db = DEMO_SESSIONS.pop(token)
            else:
                if len(DEMO_SESSIONS) >= 32:
                    DEMO_SESSIONS.popitem(last=False)[1][1].close()
                token = secrets.token_urlsafe(32)
                self.session_cookie = token
                db = sqlite3.connect(":memory:", check_same_thread=False)
                db.execute("PRAGMA max_page_count=512")
                initialize(sample=True, session=db)
            DEMO_SESSIONS[token] = (now + 1800, db)
            return execute(route, data, session=db)

    def log_message(self, *args):
        pass  # Webhook verification URLs can contain tokens.

    def respond(self, value, code=200, mime="application/json"):
        if mime == "application/json" and not isinstance(value, bytes):
            value = json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        if self.session_cookie:
            self.send_header(
                "Set-Cookie",
                f"{DEMO_COOKIE}={self.session_cookie}; Path=/; Secure; HttpOnly; SameSite=Lax",
            )
        self.send_header("Content-Length", str(len(value)))
        ancestors = (
            "'self' https://huggingface.co https://*.hf.space"
            if os.getenv("RELAY_PUBLIC_DEMO") == "1"
            else "'none'"
        )
        self.send_header(
            "Content-Security-Policy",
            f"default-src 'self'; frame-ancestors {ancestors}",
        )
        self.end_headers()
        self.wfile.write(value)

    def local(self):
        if self.recipient_filter is not None:
            return False
        if os.getenv("RELAY_PUBLIC_DEMO") == "1":
            return not urlsplit(self.path).path.startswith("/ops")
        if self.server.server_address[0] != "127.0.0.1":
            return False
        return self.headers.get("Host") in [
            f"{host}:{self.server.server_port}" for host in ("127.0.0.1", "localhost")
        ]

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/webhook":
            result = cloud.challenge(
                dict(parse_qsl(url.query)), os.getenv("WA_VERIFY_TOKEN")
            )
            if result and os.getenv("WA_RECEIVE") == "1":
                return self.respond(result.encode(), 200, "text/plain")
            return self.respond({}, 403)
        if not self.local():
            return self.respond({}, 403)
        if url.path == "/state":
            return self.respond(self.browser_request("/state", {}))
        if url.path == "/ops.json":
            return self.respond(orchestration.dashboard())
        if url.path in FILES:
            name, mime = FILES[url.path]
            return self.respond((ROOT / name).read_bytes(), 200, mime)
        self.respond({}, 404)

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 262144:
                raise ValueError
            raw = self.rfile.read(size)
            if self.path == "/webhook":
                if os.getenv("WA_RECEIVE") != "1" or not os.getenv("WA_PHONE_ID"):
                    raise PermissionError
                data = list(
                    cloud.incoming(
                        raw,
                        self.headers.get("X-Hub-Signature-256", ""),
                        os.getenv("WA_APP_SECRET", ""),
                        os.environ["WA_PHONE_ID"],
                    )
                )
                if self.recipient_filter is not None:
                    data = [
                        event for event in data
                        if isinstance(event, cloud.DirectEvent)
                        and event.sender == self.recipient_filter
                        and event.timestamp is not None
                        and 0 <= time.time() - event.timestamp < WA_WINDOW_SECONDS
                    ]
                    if not data:
                        return self.respond({})
            else:
                if (
                    not self.local()
                    or self.headers.get("Content-Type") != "application/json"
                ):
                    raise PermissionError
                data = json.loads(raw)
                if not isinstance(data, dict) or self.path not in (
                    "/compare",
                    "/escalate",
                    "/review",
                    "/filter",
                    "/restore",
                    "/approve",
                    "/withdraw",
                    "/ask",
                    "/claim",
                    "/reply",
                ):
                    raise ValueError
            if self.path == "/webhook":
                result = execute(self.path, data)
            else:
                result = self.browser_request(self.path, data)
            if self.path == "/webhook" or (
                self.path == "/reply" and os.getenv("RELAY_PUBLIC_DEMO") != "1"
            ):
                if self.recipient_filter is None:
                    flush_outbox()
                else:
                    flush_outbox(recipient_filter=self.recipient_filter)
            self.respond(result)
        except PermissionError:
            self.respond({}, 403)
        except (ValueError, KeyError, TypeError, AttributeError):
            self.respond({"error": "Check the message and try again."}, 400)
        except LookupError:
            self.respond(
                {"error": "Already claimed or answered. Check the inbox."}, 409
            )


if __name__ == "__main__":
    configure(os.getenv("RELAY_EDITION", "5.0"))
    initialize(sample=os.getenv("RELAY_PUBLIC_DEMO") != "1")
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8765"))
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"HackNiche demo · http://{host}:{port}", flush=True)
    httpd.serve_forever()
