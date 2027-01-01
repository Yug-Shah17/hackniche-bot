"""Run an isolated single-participant phone demo on this Mac."""

import argparse
import html
import os
import re
import secrets
import sqlite3
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import server
import telegram_bot

BOT = "HacklineByYugBot"


def paired_test_owner(folder, db_path):
    db = Path(db_path).resolve()
    if (
        db.parent != Path(folder).resolve()
        or not re.fullmatch(r"telegram-[0-9a-f]{16}\.sqlite", db.name)
        or not db.is_file()
    ):
        raise ValueError("Invalid private test database")
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as conn:
        guests = conn.execute("SELECT DISTINCT guest FROM messages WHERE guest LIKE 'tg:%'").fetchall()
    if len(guests) != 1 or not re.fullmatch(r"tg:[1-9][0-9]*", guests[0][0]):
        raise ValueError("The private test database must have one paired participant")
    return int(guests[0][0].split(":", 1)[1])


class PrivateTelegram(telegram_bot.TelegramRelay):
    def __init__(self, token, api=None, group_id=None):
        self.owner = None
        self.code = secrets.token_urlsafe(24)
        self.expires = time.monotonic() + 600
        super().__init__(token, group_id=group_id, api=api)

    def handle_update(self, update):
        message = update.get("message") or {}
        chat = message.get("chat") or {}
        sender = message.get("from") or {}
        user = chat.get("id")
        if chat.get("type") in {"group", "supergroup"}:
            if (
                self.owner is not None
                and self.group_id is not None
                and user == self.group_id
                and sender.get("id") == self.owner
                and not sender.get("is_bot")
                and not message.get("sender_chat")
            ):
                super().handle_update(update)
            return
        if (
            chat.get("type") != "private"
            or type(user) is not int
            or user <= 0
            or user != sender.get("id")
            or sender.get("is_bot")
        ):
            return
        if self.owner is None:
            if time.monotonic() >= self.expires or not secrets.compare_digest(
                message.get("text", "").encode(), f"/start {self.code}".encode()
            ):
                return
            self.owner = user
            self.code = None
            print("Private Telegram chat paired.", flush=True)
        elif user != self.owner or message.get("text", "").startswith("/start "):
            return
        super().handle_update(update)

    def send(self, chat_id, text, reply_to=None):
        if self.owner is None or (
            chat_id != self.owner and (self.group_id is None or chat_id != self.group_id)
        ):
            raise PermissionError("Unpaired recipient")
        return super().send(chat_id, text, reply_to)


class PairingPage(BaseHTTPRequestHandler):
    timeout = 8

    def log_message(self, *args):
        pass

    def do_GET(self):
        relay = self.server.relay
        if self.path != "/" or self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return self.send_error(404)
        code = relay.code
        if not code or time.monotonic() >= relay.expires:
            return self.send_error(410)
        link = f"https://t.me/{BOT}?start={html.escape(code)}"
        body = (
            '<meta charset="utf-8"><title>Pair Hackline</title>'
            '<main style="margin:12vh auto;max-width:32rem;font:18px/1.6 system-ui;color:#123b36">'
            '<b>Hackline · Private phone test</b><h1>Connect your Telegram</h1>'
            '<p>Only the first chat to use this link can get replies. Keep the link private. '
            'It expires in 10 minutes. Choose Start in Telegram.</p>'
            f'<a href="{link}" rel="noreferrer">Pair @{BOT}</a></main>'
        ).encode()
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)


def make_telegram_relay(group_id=None, owner=None, *, relay_class=PrivateTelegram):
    result = subprocess.run(
        ["/usr/bin/security", "find-generic-password", "-a", BOT, "-s", "Hackline.Telegram", "-w",
         str(Path.home() / "Library/Keychains/login.keychain-db")],
        capture_output=True, check=True, timeout=30,
    )
    relay = relay_class(result.stdout.decode("ascii").strip(), group_id=group_id)
    if owner is not None:
        relay.owner = owner
        relay.code = None
    bot = relay.api("getMe")
    if not bot.get("is_bot") or bot.get("username", "").casefold() != BOT.casefold():
        raise SystemExit("Unexpected Telegram identity.")
    if relay.api("getWebhookInfo").get("url"):
        raise SystemExit("Existing webhook detected. No changes made.")
    return relay
def run_telegram(group_id=None, owner=None):
    relay = make_telegram_relay(group_id, owner)
    with ThreadingHTTPServer(("127.0.0.1", 0), PairingPage) as local:
        local.relay = relay
        if owner is None:
            print(f"Pair locally at http://127.0.0.1:{local.server_port}/", flush=True)
        else:
            print("Resumed the private Telegram test.", flush=True)
        Thread(target=local.serve_forever, daemon=True).start()
        try:
            deadline = time.monotonic() + 3600
            relay.poll_forever(active=lambda: time.monotonic() < (
                deadline if relay.owner is not None else relay.expires
            ))
        finally:
            local.shutdown()


def whatsapp_handler(recipient):
    if not re.fullmatch(r"[1-9][0-9]{6,14}", recipient):
        raise ValueError("Set a single test recipient with country code, digits only.")

    class WebhookOnly(server.Handler):
        recipient_filter = recipient
        timeout = 8

    return WebhookOnly


def run_whatsapp():
    missing = [name for name in ("WA_VERIFY_TOKEN", "WA_APP_SECRET", "WA_PHONE_ID", "WA_TEST_RECIPIENT")
               if not os.getenv(name)]
    if os.getenv("WA_SEND") == "1":
        missing.extend(name for name in ("WA_ACCESS_TOKEN", "WA_API_VERSION") if not os.getenv(name))
    if missing:
        raise SystemExit("Missing settings: " + ", ".join(missing))
    handler = whatsapp_handler(os.environ["WA_TEST_RECIPIENT"])
    os.environ["WA_RECEIVE"] = "1"
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as http:
        print(f"Private webhook on http://127.0.0.1:{http.server_port}/webhook", flush=True)
        http.timeout = 2
        deadline = time.monotonic() + 3600
        while time.monotonic() < deadline:
            http.handle_request()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channel", choices=["telegram", "whatsapp"])
    parser.add_argument("--group-id", type=int)
    parser.add_argument("--resume-db")
    args = parser.parse_args()
    os.umask(0o077)
    os.environ.update(HACKLINE_PRIVATE_TEST="1", TELEGRAM_WA_BRIDGE="0",
                      WA_GROUP_DEMO="0", RELAY_PUBLIC_DEMO="0")
    server.configure("5.0")
    folder = server.ROOT / ".ops" / "phone-demo"
    folder.mkdir(parents=True, exist_ok=True)
    server.DB = folder / f"{args.channel}-{secrets.token_hex(8)}.sqlite"
    if args.channel == "telegram":
        os.environ.update(WA_SEND="0", WA_RECEIVE="0")
        owner = None
        if args.group_id is not None or args.resume_db is not None:
            if not args.group_id or args.group_id >= 0 or not args.resume_db:
                raise SystemExit("A private group and paired test database are both required.")
            try:
                owner = paired_test_owner(folder, args.resume_db)
            except (ValueError, sqlite3.Error) as exc:
                raise SystemExit("Could not resume the paired private test.") from exc
            server.DB = Path(args.resume_db).resolve()
            os.environ["HACKLINE_PRIVATE_TG_GROUP"] = "1"
        run_telegram(group_id=args.group_id, owner=owner)
    else:
        if args.group_id is not None or args.resume_db is not None:
            raise SystemExit("Group options are only available for Telegram.")
        server.initialize()
        run_whatsapp()


if __name__ == "__main__":
    main()
