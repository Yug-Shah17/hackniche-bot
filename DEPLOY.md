# Hackline demo operations

Hackline is a student demo. Use fictional questions and disable billing. Historical 4.0 records are examples, not confirmed 5.0 facts.

## Web simulator

For a public simulator use `RELAY_EDITION=5.0`, `RELAY_PUBLIC_DEMO=1`, `WA_RECEIVE=0` and `WA_SEND=0`, without Telegram credentials. The simulator and its organizer controls are separate from live Telegram chats. Never expose the local `/ops` dashboard publicly.

The existing Render deployment may run a different revision. Its free filesystem is not durable across restarts or spin-down; do not use it for a real event queue. A GitHub update does not by itself verify or deploy this branch.

## Private Telegram test

The local Mac-only test helper `phone_demo.py` supports a private paired chat and an optional private organizer group. The operator needs a bot credential stored in the Mac login Keychain using the existing `Hackline.Telegram` service; the program uses it without printing it. Run only one polling worker per bot. Keep the bot credential out of Git, chat, logs and screenshots.

The Docker service starts a Telegram worker only when `HACKLINE_ENABLE_TELEGRAM_WORKER=1`, `RELAY_PUBLIC_DEMO` is not `1`, and a bot credential is configured. The public simulator never starts that worker.

The existing private test used one participant and one organizer. Before any broader pilot, create an appropriate trusted group, prevent question ID reuse across sessions, verify correct recipient isolation and duplicate handling in real traffic, and choose durable storage and an operation plan. Organizer posts may expose question text to group members. Obtain appropriate consent and use fictional examples for testing.

A Telegram API acceptance is not the same as confirmation that a participant read a reply. An interrupted or uncertain send needs review before retry; there is no demonstrated exactly-once guarantee.
