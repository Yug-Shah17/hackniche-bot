"""Replay a fictional WhatsApp conversation locally, without contacting Meta."""

import hashlib
import hmac
import json
import os
import sqlite3
import tempfile
import uuid
from contextlib import closing
from pathlib import Path

import cloud
import group_flow
import server


def message(external, sender, text, group=None, quote=None):
    msg = {"id": external, "from": sender, "type": "text", "text": {"body": text}}
    if group is not None:
        msg["group_id"] = group
    if quote is not None:
        msg["context"] = {"id": quote}
    return msg


def signed(messages, phone="123"):
    value = {"metadata": {"phone_number_id": phone}, "messages": messages}
    payload = {"entry": [{"changes": [{"value": value}]}]}
    signature = hmac.new(b"fixture", json.dumps(payload).encode(), hashlib.sha256)
    return payload, "sha256=" + signature.hexdigest()


def simulate(sender, text, group=None, quote=None):
    payload, sig = signed([message(uuid.uuid4().hex, sender, text, group, quote)])
    events = cloud.incoming(json.dumps(payload).encode(), sig, "fixture", "123")
    server.execute("/webhook", list(events))


def main():
    with tempfile.TemporaryDirectory() as folder:
        server.PREVIEW = True
        server.DB = Path(folder) / "demo.sqlite"
        os.environ["WA_GROUP_DEMO"] = "1"
        server.initialize()
        print("HackNiche 5.0 · simulated WhatsApp · 4.0 examples only")
        simulate("A", "Team size")
        simulate("A", "Can teammates be from different colleges?")
        simulate("B", "Did my registration go through?")
        simulate("C", "Can we change a teammate after we submit?")
        with closing(sqlite3.connect(server.DB)) as db:
            for recipient, body in db.execute(
                "SELECT recipient,body FROM outbox ORDER BY id"
            ):
                print(f"\nPrivate · {recipient}\n{body}")
            print("\nOrganizers · 5 members")
            for serial, body in db.execute(
                "SELECT serial,body FROM group_posts ORDER BY serial"
            ):
                print(f"Q{serial} · {body}")
            print(
                "\nType @bot Q2 <answer>, or /reply Q2 <answer> to simulate a quote. Enter to quit."
            )
            while True:
                try:
                    text = input("Organizer > ").strip()
                except EOFError:
                    return
                if not text:
                    return
                quote = None
                if text.startswith("/reply "):
                    number, _, text = text[7:].partition(" ")
                    row = db.execute(
                        "SELECT post_id FROM group_posts WHERE 'Q'||serial=?",
                        (number.upper(),),
                    ).fetchone()
                    if not row or not text.strip():
                        print("Use /reply Q2 followed by your answer.")
                        continue
                    quote = row[0]
                last = db.execute("SELECT max(id) FROM outbox").fetchone()[0]
                simulate("org1", text, group_flow.GROUP, quote)
                sent = db.execute(
                    "SELECT recipient,body FROM outbox WHERE id>?", (last,)
                ).fetchone()
                if sent:
                    print(f"Private queue · {sent[0]}\n{sent[1]}")
                else:
                    notice = db.execute(
                        "SELECT notice FROM group_events ORDER BY rowid DESC LIMIT 1"
                    ).fetchone()
                    print(
                        "Organizers ·",
                        notice[0] if notice and notice[0] else "No answer forwarded.",
                    )


if __name__ == "__main__":
    main()
