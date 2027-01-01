"""Transport boundary. No credentials are loaded by the simulator."""

import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from urllib.request import Request, urlopen


def challenge(query, token):
    if (
        token
        and query.get("hub.mode") == "subscribe"
        and hmac.compare_digest(
            query.get("hub.verify_token", "").encode(), token.encode()
        )
    ):
        return query.get("hub.challenge")


@dataclass(frozen=True)
class DirectEvent:
    external: str
    sender: str
    text: str
    timestamp: int | None


@dataclass(frozen=True)
class GroupEvent:
    external: str
    sender: str
    group: str
    text: str
    quote: str | None


def incoming(raw, signature, secret, phone):
    expected = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    if not secret or not hmac.compare_digest(expected.encode(), signature.encode()):
        raise PermissionError
    for entry in json.loads(raw).get("entry", []):
        for change in entry.get("changes", []):
            value = change["value"]
            if value.get("metadata", {}).get("phone_number_id") != phone:
                continue
            for msg in value.get("messages", []):
                if msg.get("type") != "text":
                    continue
                external, sender, body = msg["id"], msg["from"], msg["text"]["body"]
                if not all(
                    isinstance(x, str) and x.strip() for x in (external, sender, body)
                ):
                    raise ValueError
                if "group_id" in msg or "group_id" in value:
                    group = msg.get("group_id", value.get("group_id"))
                    if not isinstance(group, str) or group != value.get(
                        "group_id", group
                    ):
                        continue
                    quote = None
                    if "context" in msg:
                        quote = msg["context"].get("id")
                        if not isinstance(quote, str) or not quote.strip():
                            continue
                    yield GroupEvent(external, sender, group, body, quote)
                else:
                    stamp = str(msg.get("timestamp", ""))
                    timestamp = (
                        int(stamp) if re.fullmatch(r"[0-9]{1,11}", stamp) else None
                    )
                    yield DirectEvent(external, sender, body, timestamp)


def send(phone, recipient, body, version, token, transport=urlopen):
    if not (
        re.fullmatch(r"v\d+\.\d+", version)
        and phone.isdigit()
        and recipient.isdigit()
        and token
    ):
        raise ValueError("Invalid Cloud API configuration")
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient,
        "type": "text",
        "text": {"body": body},
    }
    request = Request(
        f"https://graph.facebook.com/{version}/{phone}/messages",
        json.dumps(payload).encode(),
        {"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
    )
    with transport(request, timeout=10) as response:
        return json.load(response)["messages"][0]["id"]
