"""Offline mock tests for opt-in WhatsApp outbox delivery and Telegram adapter."""

import hmac
import io
import json
import os
import sqlite3
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from threading import Event, Thread
from unittest.mock import patch
from urllib.error import HTTPError

import group_flow
import phone_demo
import server
import telegram_bot


class FakeResponse:
    def __init__(self, payload):
        self.raw = io.BytesIO(json.dumps(payload).encode())

    def read(self, *args):
        return self.raw.read(*args)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class ChannelsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig_db = server.DB
        self.orig_preview = server.PREVIEW
        server.DB = Path(self.tmp.name) / "channels.sqlite"
        server.PREVIEW = True
        server.initialize(sample=False)

    def tearDown(self):
        server.DB = self.orig_db
        server.PREVIEW = self.orig_preview
        self.tmp.cleanup()

    def signed_dm(self, mid, sender, text, stamp):
        message = {"type": "text", "id": mid, "from": sender, "text": {"body": text}}
        if stamp is not None:
            message["timestamp"] = str(stamp)
        value = {"metadata": {"phone_number_id": "987"}, "messages": [message]}
        raw = json.dumps({"entry": [{"changes": [{"value": value}]}]}).encode()
        signature = "sha256=" + hmac.digest(b"fixture", raw, "sha256").hex()
        return list(server.cloud.incoming(raw, signature, "fixture", "987"))

    def enable_test_sender(self):
        self.enterContext(
            patch.dict(
                os.environ, WA_SEND="1", WA_PHONE_ID="987", WA_ACCESS_TOKEN="fixture"
            )
        )

    def test_overlapping_whatsapp_flushes(self):
        self.enable_test_sender()
        server.execute("/webhook", self.signed_dm("1", "123", "Hi", int(time.time())))
        started, release = Event(), Event()
        calls = []

        def transport(req, timeout):
            calls.append(json.loads(req.data)["to"])
            if len(calls) == 1:
                started.set()
                release.wait(3)
            return FakeResponse({"messages": [{"id": "sent"}]})

        with ThreadPoolExecutor(1) as pool:
            first = pool.submit(server.flush_outbox, transport)
            try:
                self.assertTrue(started.wait(2))
                second = server.flush_outbox(transport)
            finally:
                release.set()
            self.assertEqual(len(first.result()), 1)
        self.assertEqual(calls, ["123"])
        self.assertEqual(second, [])

    def test_uncertain_delivery_not_retried(self):
        self.enable_test_sender()
        server.execute("/webhook", self.signed_dm("1", "123", "Hi", int(time.time())))
        with patch.object(
            server.cloud, "send", side_effect=TimeoutError("private")
        ) as send:
            with patch("sys.stderr", new_callable=io.StringIO) as log:
                for _ in range(2):
                    self.assertEqual(server.flush_outbox(), [])
            self.assertEqual(send.call_count, 1)
            self.assertNotIn("private", log.getvalue())

    def test_http_failure_reports_only_numeric_meta_codes(self):
        self.enable_test_sender()
        server.execute('/webhook', self.signed_dm('1', '123', 'Hi', int(time.time())))
        payload = json.dumps({'error': {'code': 131047, 'error_subcode': 123, 'message': 'private-secret'}}).encode()
        failure = HTTPError('https://example.invalid/private-secret', 400, 'private-secret', {}, io.BytesIO(payload))
        with patch.object(server.cloud, 'send', side_effect=failure):
            with patch('sys.stderr', new_callable=io.StringIO) as log:
                server.flush_outbox()
        self.assertIn('131047', log.getvalue())
        self.assertIn('123', log.getvalue())
        self.assertNotIn('private-secret', log.getvalue())

    def test_http_failure_reports_status_without_secrets_or_retry(self):
        self.enable_test_sender()
        server.execute("/webhook", self.signed_dm("1", "123", "Hi", int(time.time())))
        failure = HTTPError("https://example.invalid/private-secret", 401, "private-secret", {}, None)
        with patch.object(server.cloud, "send", side_effect=failure) as send:
            with patch("sys.stderr", new_callable=io.StringIO) as log:
                self.assertEqual(server.flush_outbox(), [])
                self.assertEqual(server.flush_outbox(), [])
            self.assertEqual(send.call_count, 1)
            self.assertIn("HTTP 401", log.getvalue())
            self.assertNotIn("private-secret", log.getvalue())

    def test_window_uses_sender_timestamp_and_reopens_only_for_that_sender(self):
        self.enable_test_sender()
        now = int(time.time())
        for n, stamp in enumerate([now - 86400, None, "bad", now + 3600, now - 30]):
            server.execute(
                "/webhook", self.signed_dm(str(n), str(100 + n), "Hi", stamp)
            )
        server.execute("/webhook", self.signed_dm("0", "100", "Hi", now))
        with patch.object(server.cloud, "send", return_value="sent") as send:
            server.flush_outbox()
            self.assertEqual([c.args[1] for c in send.call_args_list], ["104"])
            server.execute("/webhook", self.signed_dm("new", "100", "Team size", now))
            server.flush_outbox()
            self.assertEqual(
                [c.args[1] for c in send.call_args_list], ["104", "100", "100"]
            )

    def test_signed_whatsapp_greeting(self):
        events = self.signed_dm("wamid-hi", "12345", "Hi", int(time.time()))
        for _ in range(2):
            server.execute("/webhook", events)
        self.assertFalse(server.execute("/state", {})["tickets"])
        calls = []

        def transport(req, timeout):
            calls.append(json.loads(req.data))
            return FakeResponse({"messages": [{"id": "sent"}]})

        with patch.dict(
            os.environ, WA_SEND="1", WA_PHONE_ID="987", WA_ACCESS_TOKEN="fixture"
        ):
            server.flush_outbox(transport)
        self.assertEqual([call["to"] for call in calls], ["12345"])
        greeting = calls[0]["text"]["body"]
        self.assertIn("Hackline, an independent student project by Yug Shah", greeting)
        self.assertIn("HackNiche 4.0 examples", greeting)
        self.assertIn("5.0 details are unconfirmed", greeting)

    def test_whatsapp_outbox_flush_opt_in_and_idempotent(self):
        server.execute(
            "/webhook",
            self.signed_dm("wamid-1", "919999999999", "Team size", int(time.time())),
        )
        server.execute("/webhook", [("tg-1", "tg:12345", "Team size")])

        calls = []

        def mock_transport(req, timeout=10):
            calls.append((req.full_url, json.loads(req.data.decode())))
            return FakeResponse({"messages": [{"id": f"sent-{len(calls)}"}]})

        with patch.dict(os.environ, {"WA_SEND": "0"}, clear=False):
            self.assertEqual(server.flush_outbox(transport=mock_transport), [])
            self.assertEqual(calls, [])

        env = {
            "WA_SEND": "1",
            "WA_PHONE_ID": "123456789",
            "WA_ACCESS_TOKEN": "test-token",
            "WA_API_VERSION": "v22.0",
        }
        with patch.dict(os.environ, env, clear=False):
            first = server.flush_outbox(transport=mock_transport)
            self.assertEqual(len(first), 1)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][1]["to"], "919999999999")
            self.assertIn("2–4", calls[0][1]["text"]["body"])

            # Second flush must not re-send already delivered outbox rows.
            second = server.flush_outbox(transport=mock_transport)
            self.assertEqual(second, [])
            self.assertEqual(len(calls), 1)

    def test_private_whatsapp_to_five_telegram_organizers(self):
        self.enable_test_sender()
        self.enterContext(
            patch.dict(
                os.environ,
                TELEGRAM_WA_BRIDGE="0",
                TELEGRAM_GROUP_ID="-700",
                TELEGRAM_ORGANIZER_IDS="11,12,13,14,15",
                WA_GROUP_DEMO="0",
            )
        )
        posts = []

        def api(method, payload):
            self.assertEqual(method, "sendMessage")
            self.assertEqual(payload["chat_id"], -700)
            posts.append(payload["text"])
            return {"message_id": 20 + len(posts)}

        def ask(mid, guest, text):
            server.execute(
                "/webhook", self.signed_dm(mid, guest, text, int(time.time()))
            )

        def reply(who, text, quote=None):
            msg = {
                "chat": {"id": -700, "type": "supergroup"},
                "message_id": 101,
                "from": {"id": who, "first_name": "Alex"},
                "text": text,
            }
            if quote:
                msg["reply_to_message"] = {"message_id": quote}
            relay.handle_update({"message": msg})

        relay = telegram_bot.TelegramRelay("fixture", -700, api)
        ask("old", "901", "Can we bring a pet?")
        os.environ["TELEGRAM_WA_BRIDGE"] = "1"
        ask("a", "902", "Can teammates be from another college?")
        ask("b", "903", "Can I bring my parrot?")
        ask("spam", "904", "Buy now free cash")
        self.assertEqual(len(relay.publish_open_tickets()), 2)
        self.assertEqual(relay.publish_open_tickets(), [])
        self.assertIn("Q1", posts[0])
        self.assertIn("Q2", posts[1])
        self.assertNotIn("902", str(posts))
        with patch.object(server.cloud, "send", return_value="accepted") as send:
            server.flush_outbox()
            send.reset_mock()
            reply(99, "@bot Q1 outsider")
            reply(11, "@bot Q2 conflicting", 21)
            reply(11, "@bot Q1 and Q2 ambiguous")
            reply(11, "unrelated", 88)
            reply(11, "Q1 missing mention")
            send.assert_not_called()
            reply(12, "@bot Q2 Answer B")
            reply(13, "Answer A", 21)
            reply(14, "@bot Q1 duplicate")
            self.assertEqual([c.args[1] for c in send.call_args_list], ["903", "902"])
            self.assertIn("Answer B", send.call_args_list[0].args[2])
            self.assertIn("Answer A", send.call_args_list[1].args[2])
            self.assertNotIn("delivered", str(posts))

    def test_single_organizer_is_allowed_only_for_private_test(self):
        with patch.dict(os.environ, {
            "TELEGRAM_WA_BRIDGE": "1", "TELEGRAM_GROUP_ID": "-700",
            "TELEGRAM_ORGANIZER_IDS": "11", "WA_GROUP_DEMO": "0",
            "HACKLINE_PRIVATE_TEST": "1", "HACKLINE_SINGLE_ORGANIZER_TEST": "1",
            "WA_TEST_RECIPIENT": "919999999999",
        }, clear=True):
            self.assertEqual(group_flow.telegram_bridge(), (-700, frozenset({11})))
            os.environ["WA_TEST_RECIPIENT"] = ""
            self.assertEqual(group_flow.telegram_bridge(), (None, frozenset()))

    def test_private_single_organizer_whatsapp_bridge_is_isolated(self):
        self.enable_test_sender()
        self.enterContext(patch.dict(os.environ, {
            "TELEGRAM_WA_BRIDGE": "1", "TELEGRAM_GROUP_ID": "-700",
            "TELEGRAM_ORGANIZER_IDS": "11", "WA_GROUP_DEMO": "0",
            "HACKLINE_PRIVATE_TEST": "1", "HACKLINE_SINGLE_ORGANIZER_TEST": "1",
            "WA_TEST_RECIPIENT": "919999999999",
        }))
        posts = []
        def api(method, payload):
            posts.append(payload)
            return {"message_id": 100 + len(posts)}
        relay = telegram_bot.TelegramRelay("fixture", -700, api)
        for mid, sender in (("a", "919999999999"), ("b", "918888888888")):
            server.execute("/webhook", self.signed_dm(mid, sender, "Can I bring my pet?", int(time.time())))
        self.assertEqual(len(relay.publish_open_tickets()), 1)
        self.assertEqual(len(relay.publish_open_tickets()), 0)
        with patch.object(server.cloud, "send", return_value="accepted") as send:
            relay.handle_update({"message": {
                "message_id": 500, "chat": {"id": -700, "type": "group"},
                "from": {"id": 99, "first_name": "Unknown"}, "text": "@bot Q1 wrong",
            }})
            send.assert_not_called()
            relay.handle_update({"message": {
                "message_id": 501, "chat": {"id": -700, "type": "group"},
                "from": {"id": 11, "first_name": "Owner"}, "text": "@bot Q1 Test answer",
            }})
            self.assertEqual([c.args[1] for c in send.call_args_list], ["919999999999", "919999999999"])
            self.assertIn("Test answer", send.call_args_list[-1].args[2])
            relay.handle_update({"message": {
                "message_id": 502, "chat": {"id": -700, "type": "group"},
                "from": {"id": 11, "first_name": "Owner"}, "text": "@bot Q1 Duplicate",
            }})
            self.assertEqual(send.call_count, 2)
            os.environ["WA_TEST_RECIPIENT"] = "919999999999"
            os.environ["HACKLINE_PRIVATE_TEST"] = "0"
            self.assertEqual(group_flow.telegram_bridge(), (None, frozenset()))

    def test_telegram_answer_is_concise_and_sourced(self):
        sent = []
        relay = telegram_bot.TelegramRelay(
            "dummy", api=lambda method, data: sent.append(data["text"]) or {"message_id": 1}
        )
        relay.handle_update({
            "update_id": 1,
            "message": {"chat": {"type": "private", "id": 302}, "text": "Team size"},
        })
        self.assertEqual(len(sent), 1)
        self.assertIn("4.0", sent[0])
        self.assertIn("2–4", sent[0])
        self.assertIn("https://", sent[0])
        self.assertNotIn("demo", sent[0].lower())
        self.assertNotIn("HackNiche 5.0 preview · 4.0 sample data ·", sent[0])

    def test_telegram_private_greeting(self):
        sent = []
        relay = telegram_bot.TelegramRelay(
            "dummy", api=lambda method, data: sent.append(data["text"]) or {"message_id": 1}
        )
        for index, text in enumerate(["/start", "Hi", "Team size"]):
            relay.handle_update({
                "update_id": index,
                "message": {"chat": {"type": "private", "id": 302}, "text": text},
            })
        self.assertNotIn("are forwarded", sent[0])
        self.assertIn("Hackline", sent[1])
        self.assertNotIn("filtered", sent[1])
        self.assertIn("2–4", sent[2])
        self.assertIn("https://", sent[2])

    def test_telegram_pairing_and_chat_isolation(self):
        self.enterContext(patch.dict(os.environ, HACKLINE_PRIVATE_TEST="1"))
        sent = []
        relay = phone_demo.PrivateTelegram(
            "fixture", api=lambda method, data: sent.append(data) or {"message_id": len(sent)}
        )
        code = relay.code

        def dm(index, who, text, kind="private"):
            relay.handle_update({"update_id": index, "message": {
                "chat": {"id": who, "type": kind}, "from": {"id": who}, "text": text,
            }})

        dm(1, 222, "/start")
        dm(2, 222, f"/start {code}", "group")
        dm(3, 222, "Hi")
        self.assertEqual(sent, [])
        dm(4, 111, f"/start {code}")
        self.assertIsNone(relay.code)
        dm(5, 222, f"/start {code}")
        dm(6, 111, "Team size")
        dm(7, 222, "What about five?")
        dm(8, 111, "What about five?")
        dm(8, 111, "What about five?")
        dm(9, 111, "Can we arrange an interpreter?")
        self.assertEqual([item["chat_id"] for item in sent], [111] * 4)
        self.assertIn("https://", sent[1]["text"])
        self.assertIn("4.0", sent[2]["text"])
        self.assertIn("outside", sent[2]["text"])
        self.assertIn("No organizer was notified", sent[3]["text"])
        with self.assertRaises(PermissionError):
            relay.send(222, "wrong person")
        with closing(sqlite3.connect(server.DB)) as db:
            self.assertEqual(db.execute("SELECT DISTINCT guest FROM messages").fetchall(), [("tg:111",)])
            self.assertFalse(db.execute("SELECT 1 FROM messages WHERE body LIKE '%/start%'").fetchone())

    def test_private_telegram_group_accepts_only_paired_owner(self):
        self.enterContext(patch.dict(os.environ, HACKLINE_PRIVATE_TEST="1", HACKLINE_PRIVATE_TG_GROUP="1"))
        sent = []
        relay = phone_demo.PrivateTelegram(
            "fixture", group_id=-700,
            api=lambda method, data: sent.append(data) or {"message_id": len(sent)},
        )
        code = relay.code
        relay.handle_update({"update_id": 1, "message": {
            "chat": {"id": 111, "type": "private"}, "from": {"id": 111}, "text": f"/start {code}",
        }})
        relay.handle_update({"update_id": 2, "message": {
            "chat": {"id": 111, "type": "private"}, "from": {"id": 111},
            "text": "Can I bring my pet to the venue?",
        }})
        group_posts = [p for p in sent if p["chat_id"] == -700]
        self.assertEqual(len(group_posts), 1)
        self.assertIn("Q1", group_posts[0]["text"])
        before = len(sent)
        def group_reply(update_id, user, group, answer):
            relay.handle_update({"update_id": update_id, "message": {
                "message_id": update_id, "chat": {"id": group, "type": "group"},
                "from": {"id": user, "first_name": "Organizer"}, "text": answer,
            }})
        group_reply(3, 222, -700, "@HacklineByYugBot Q1 Unapproved answer")
        group_reply(4, 111, -701, "@HacklineByYugBot Q1 Wrong group")
        self.assertEqual(len(sent), before)
        group_reply(5, 111, -700, "@HacklineByYugBot Q1 Please check with organizers.")
        replies = [p for p in sent if p["chat_id"] == 111 and "Please check with organizers." in p["text"]]
        self.assertEqual(len(replies), 1)
        group_reply(6, 111, -700, "@HacklineByYugBot Q1 Second answer")
        self.assertFalse(any(p["chat_id"] == 111 and "Second answer" in p["text"] for p in sent))

    def test_private_whatsapp_http_boundary(self):
        with self.assertRaises(ValueError):
            phone_demo.whatsapp_handler("")
        self.enable_test_sender()
        self.enterContext(patch.dict(os.environ, WA_RECEIVE="1", WA_VERIFY_TOKEN="verify",
                                     WA_APP_SECRET="fixture", RELAY_PUBLIC_DEMO="1"))
        owner = "919999999999"
        calls = []
        self.enterContext(patch.object(server.cloud, "send", side_effect=lambda *a, **kw: calls.append(a[1:3]) or "sent"))
        http = self.enterContext(server.ThreadingHTTPServer(
            ("127.0.0.1", 0), phone_demo.whatsapp_handler(owner)))
        Thread(target=http.serve_forever, daemon=True).start()
        self.addCleanup(http.shutdown)

        def request(path, raw=None, signature=""):
            with closing(HTTPConnection("127.0.0.1", http.server_port, timeout=5)) as conn:
                conn.request("GET" if raw is None else "POST", path, raw,
                             {"Content-Type":"application/json", "X-Hub-Signature-256":signature})
                response = conn.getresponse()
                return response.status, response.read()

        for path in ("/", "/ops", "/state", "/ops.json"):
            self.assertEqual(request(path)[0], 403)
        self.assertEqual(request("/ask", b"{}")[0], 403)
        self.assertEqual(request("/webhook?hub.mode=subscribe&hub.verify_token=verify&hub.challenge=12"), (200,b"12"))
        self.assertEqual(request("/webhook", b"{}")[0], 403)
        def deliver(text, mid):
            value = {"metadata":{"phone_number_id":"987"}, "messages":[
                {"type":"text","from":who,"text":{"body":text},"id":mid+who,"timestamp":str(int(time.time()))}
                for who in ("918888888888",owner)]}
            raw=json.dumps({"entry":[{"changes":[{"value":value}]}]}).encode()
            sig="sha256="+hmac.digest(b"fixture",raw,"sha256").hex()
            self.assertEqual(request("/webhook",raw,sig)[0],200)
        deliver("Hi","m1")
        deliver("Hi","m1")
        deliver("Which student clubs organized HackNiche?", "m2")
        self.assertEqual([x[0] for x in calls],[owner,owner])
        self.assertIn("Hackline",calls[0][1])
        for detail in ("4.0","GDG DJSCE","DJSCE Synapse","https://"):
            self.assertIn(detail,calls[1][1])
        with closing(sqlite3.connect(server.DB)) as db:
            self.assertEqual(db.execute("SELECT DISTINCT guest FROM messages").fetchall(), [(owner,)])

    def test_telegram_dm_group_handoff_and_duplicate_block(self):
        sent = []
        seq = [100]

        def fake_api(method, payload=None):
            if method == "sendMessage":
                seq[0] += 1
                sent.append((payload["chat_id"], payload["text"], payload.get("reply_to_message_id")))
                return {"message_id": seq[0]}
            return []

        relay = telegram_bot.TelegramRelay("dummy-token", group_id=-100999, api=fake_api)

        # 1. /start welcome
        relay.handle_update(
            {"update_id": 1, "message": {"chat": {"id": 501, "type": "private"}, "text": "/start"}}
        )
        self.assertEqual(sent[-1][0], 501)
        self.assertIn("5.0 details are unconfirmed", sent[-1][1])

        # 2. FAQ DM -> answered directly, no group post
        sent.clear()
        relay.handle_update(
            {"update_id": 2, "message": {"chat": {"id": 501, "type": "private"}, "text": "Team size"}}
        )
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0][0], 501)
        self.assertIn("2–4", sent[0][1])

        # 3. Spam DM -> silently filtered, no group post
        sent.clear()
        relay.handle_update(
            {
                "update_id": 3,
                "message": {"chat": {"id": 501, "type": "private"}, "text": "Buy now free cash"},
            }
        )
        self.assertFalse(any(cid == -100999 for cid, _, _ in sent))

        # 4. Unsupported DM -> participant ack + Q1 posted to Organizer Group
        sent.clear()
        relay.handle_update(
            {
                "update_id": 4,
                "message": {
                    "chat": {"id": 501, "type": "private"},
                    "text": "Can teammates be from another college?",
                },
            }
        )
        group_msgs = [(cid, txt) for cid, txt, _ in sent if cid == -100999]
        self.assertEqual(len(group_msgs), 1)
        self.assertIn("Q1 ·", group_msgs[0][1])
        q1_tg_msg_id = seq[0]

        # 5. Organizer swipe-replies in group -> delivered to participant DM + confirmed in group
        sent.clear()
        relay.handle_update(
            {
                "update_id": 5,
                "message": {
                    "message_id": 777,
                    "chat": {"id": -100999, "type": "supergroup"},
                    "from": {"first_name": "Yug"},
                    "reply_to_message": {"message_id": q1_tg_msg_id},
                    "text": "Yes, inter-college teams are allowed.",
                },
            }
        )
        dm_msgs = [txt for cid, txt, _ in sent if cid == 501]
        self.assertEqual(len(dm_msgs), 1)
        self.assertIn("inter-college teams are allowed", dm_msgs[0])
        self.assertIn("Yug · Q1", dm_msgs[0])

        # 6. Second organizer tries to answer Q1 -> blocked, no second DM
        sent.clear()
        relay.handle_update(
            {
                "update_id": 6,
                "message": {
                    "message_id": 778,
                    "chat": {"id": -100999, "type": "supergroup"},
                    "from": {"first_name": "Mira"},
                    "text": "Q1 Duplicate reply",
                },
            }
        )
        self.assertFalse(any(cid == 501 for cid, _, _ in sent))
        self.assertTrue(any("already answered" in txt for cid, txt, _ in sent if cid == -100999))

    def test_bare_deadline_pronoun_clarifies(self):
        fact, info = server.resolve("When is the deadline for it?", {})
        self.assertEqual(info["route"], "Clarify")
        self.assertIsNone(info["topic"])
        self.assertIsNone(fact[0])


if __name__ == "__main__":
    unittest.main()
