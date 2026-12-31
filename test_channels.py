"""Offline mock tests for opt-in WhatsApp outbox delivery and Telegram adapter."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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

    def test_whatsapp_outbox_flush_opt_in_and_idempotent(self):
        server.execute("/webhook", [("wamid-1", "919999999999", "Team size")])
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
        self.assertIn("HackNiche 5.0 preview", sent[-1][1])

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
