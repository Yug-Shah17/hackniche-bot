"""Zero-dependency Telegram adapter for Relay (participant DMs + real organizer group)."""

import json
import os
import re
import sqlite3
import sys
import time
from contextlib import closing
from urllib.error import URLError
from urllib.request import Request, urlopen

import group_flow
import server

SCHEMA = """
CREATE TABLE IF NOT EXISTS tg_group_posts(
 serial INTEGER PRIMARY KEY AUTOINCREMENT,
 ticket INTEGER UNIQUE NOT NULL REFERENCES tickets(id),
 tg_msg_id INTEGER UNIQUE NOT NULL,
 body TEXT NOT NULL);
"""

WELCOME = (
    "HackNiche 5.0 preview · 4.0 sample data\n"
    "Ask any HackNiche question (team size, prizes, schedule, venue, rules, sponsors, rounds). "
    "Unverified or personal questions are forwarded to the organizers."
)

TARGET = re.compile(r"^(?:@\w+\s+)?(?:q|#)([1-9][0-9]{0,8})(?:\s*:\s*|\s+)(.+)$", re.IGNORECASE | re.DOTALL)


def telegram_api(token, method, payload=None, transport=urlopen):
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload or {}).encode()
    req = Request(url, data=data, headers={"Content-Type": "application/json"})
    with transport(req, timeout=35) as resp:
        body = json.load(resp)
    if not body.get("ok"):
        raise RuntimeError(f"Telegram API error on {method}: {body}")
    return body["result"]


def ensure_schema():
    server.initialize(sample=False)
    with closing(sqlite3.connect(server.DB, timeout=8)) as db, db:
        db.executescript(SCHEMA)


class TelegramRelay:
    def __init__(self, token, group_id=None, api=None):
        self.token = token
        self.group_id = int(group_id) if group_id not in (None, "") else None
        self.api = api or (lambda method, payload=None: telegram_api(token, method, payload))
        ensure_schema()

    def send(self, chat_id, text, reply_to=None):
        payload = {"chat_id": int(chat_id), "text": text}
        if reply_to is not None:
            payload["reply_to_message_id"] = int(reply_to)
        return self.api("sendMessage", payload)

    def flush_tg_outbox(self):
        with closing(sqlite3.connect(server.DB, timeout=8)) as db:
            rows = db.execute(
                """SELECT id, recipient, body FROM outbox
                   WHERE recipient LIKE 'tg:%'
                   AND id NOT IN (SELECT id FROM outbox_sent)
                   ORDER BY id"""
            ).fetchall()
        delivered = []
        for oid, recipient, body in rows:
            chat_id = int(recipient.split(":", 1)[1])
            res = self.send(chat_id, body)
            with closing(sqlite3.connect(server.DB, timeout=8)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    "INSERT OR IGNORE INTO outbox_sent(id, remote) VALUES(?, ?)",
                    (oid, str(res.get("message_id", ""))),
                )
            delivered.append((oid, chat_id))
        return delivered

    def publish_open_tickets(self):
        if self.group_id is None:
            return []
        with closing(sqlite3.connect(server.DB, timeout=8)) as db:
            rows = db.execute(
                """SELECT t.id, m.body, i.priority
                   FROM tickets t
                   JOIN messages m ON m.id=t.id
                   JOIN intake i ON i.id=t.id
                   WHERE m.guest LIKE 'tg:%'
                   AND i.held IS NULL
                   AND t.owner IS NULL
                   AND t.reply IS NULL
                   AND t.id NOT IN (SELECT ticket FROM tg_group_posts)
                   ORDER BY i.priority DESC, t.id ASC"""
            ).fetchall()
        posted = []
        for ticket_id, raw_body, priority in rows:
            text = (
                "Priority · Safety report. Please respond carefully."
                if priority
                else group_flow.public_question(raw_body)
            )
            with closing(sqlite3.connect(server.DB, timeout=8)) as db:
                nxt = db.execute("SELECT coalesce(max(serial), 0) + 1 FROM tg_group_posts").fetchone()[0]
            prefix = "PRIORITY " if priority else ""
            msg = self.send(
                self.group_id,
                f"{prefix}Q{nxt} · {text}\n(Swipe-reply to this message or type Q{nxt} <answer>)",
            )
            tg_msg_id = int(msg["message_id"])
            with closing(sqlite3.connect(server.DB, timeout=8)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    "INSERT OR IGNORE INTO tg_group_posts(serial, ticket, tg_msg_id, body) VALUES(?, ?, ?, ?)",
                    (nxt, ticket_id, tg_msg_id, text),
                )
            posted.append((nxt, ticket_id, tg_msg_id))
        return posted

    def handle_group_message(self, message):
        text = (message.get("text") or "").strip()
        if not text:
            return
        msg_id = message.get("message_id")
        sender = message.get("from") or {}
        organizer = sender.get("first_name") or sender.get("username") or "Organizer"
        reply_to = (message.get("reply_to_message") or {}).get("message_id")

        serial = None
        answer_body = None
        m = TARGET.match(text)
        if m:
            serial = int(m.group(1))
            answer_body = m.group(2).strip()
        elif reply_to is not None:
            answer_body = text

        if not answer_body or (serial is None and reply_to is None):
            return
        if not 1 <= len(answer_body) <= 1000:
            self.send(self.group_id, "Answer must be between 1 and 1000 characters.", reply_to=msg_id)
            return

        with closing(sqlite3.connect(server.DB, timeout=8)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if reply_to is not None and serial is None:
                row = db.execute(
                    """SELECT g.serial, t.id, m.guest, t.owner, t.reply, i.held
                       FROM tg_group_posts g
                       JOIN tickets t ON t.id=g.ticket
                       JOIN messages m ON m.id=t.id
                       JOIN intake i ON i.id=t.id
                       WHERE g.tg_msg_id=?""",
                    (int(reply_to),),
                ).fetchone()
            else:
                row = db.execute(
                    """SELECT g.serial, t.id, m.guest, t.owner, t.reply, i.held
                       FROM tg_group_posts g
                       JOIN tickets t ON t.id=g.ticket
                       JOIN messages m ON m.id=t.id
                       JOIN intake i ON i.id=t.id
                       WHERE g.serial=?""",
                    (serial,),
                ).fetchone()
            if not row:
                if serial is not None:
                    self.send(self.group_id, f"Unknown question Q{serial}.", reply_to=msg_id)
                return
            num, ticket_id, guest, owner, reply, held = row
            if owner or reply or held:
                self.send(self.group_id, f"Q{num} is already answered. Nothing was forwarded.", reply_to=msg_id)
                return
            rid = server.post(db, guest, f"{organizer} · Q{num}", answer_body)
            db.execute("UPDATE tickets SET owner=?, reply=? WHERE id=?", (organizer, rid, ticket_id))

        self.flush_tg_outbox()
        self.send(self.group_id, f"Q{num} answered by {organizer} and delivered to participant.", reply_to=msg_id)

    def handle_update(self, update):
        message = update.get("message")
        if not message or "text" not in message:
            return
        chat = message.get("chat") or {}
        chat_type = chat.get("type")
        chat_id = chat.get("id")
        text = (message.get("text") or "").strip()
        if not text:
            return

        if self.group_id is not None and chat_id == self.group_id:
            self.handle_group_message(message)
            return

        if chat_type != "private":
            return

        if text.startswith(("/start", "/help")):
            self.send(chat_id, WELCOME)
            return

        guest = f"tg:{chat_id}"
        external = f"tg-{update['update_id']}"
        server.execute("/webhook", [(external, guest, text)])
        self.flush_tg_outbox()
        self.publish_open_tickets()

    def poll_forever(self):
        offset = None
        print("Telegram Relay polling started.", flush=True)
        while True:
            try:
                payload = {"timeout": 25, "allowed_updates": ["message"]}
                if offset is not None:
                    payload["offset"] = offset
                updates = self.api("getUpdates", payload)
                for upd in updates:
                    offset = upd["update_id"] + 1
                    try:
                        self.handle_update(upd)
                    except (OSError, ValueError, KeyError, TypeError, RuntimeError, sqlite3.Error) as exc:
                        print(f"Telegram update error: {exc}", file=sys.stderr, flush=True)
                self.flush_tg_outbox()
            except (URLError, TimeoutError, RuntimeError, OSError) as exc:
                print(f"Telegram poll error: {exc}", file=sys.stderr, flush=True)
                time.sleep(3)


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("TELEGRAM_BOT_TOKEN not set; Telegram adapter idle.", flush=True)
        return
    server.configure(os.getenv("RELAY_EDITION", "5.0"))
    relay = TelegramRelay(token, os.getenv("TELEGRAM_GROUP_ID"))
    relay.poll_forever()


if __name__ == "__main__":
    main()
