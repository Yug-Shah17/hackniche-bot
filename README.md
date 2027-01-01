# Hackline · HackNiche support demo

Hackline is an independent student project by Yug Shah. It combines a Telegram question bot and a browser-based support simulator. The project uses historical HackNiche 4.0 information as **labelled examples**; HackNiche 5.0 details are not confirmed.

## What it does

- Answers supported questions from reviewed sources and includes a source link.
- Sends eligible unanswered Telegram questions to a private organizer group, where an organizer can reply to the question. The reply is routed to the participant's private Telegram chat.
- Provides a web simulator for participant questions, a simulated organizer inbox, moderation, and an answer comparison tool.
- Runs its matching locally, with a rules-only fallback when the local model is unavailable.

The web simulator is separate from the Telegram chats. Its organizer controls affect the simulator; they do not administer the live Telegram group. [Open the existing web demo](https://hackniche-bot.onrender.com/) (availability and deployed version may vary).

## Current status

The private Telegram test has posted a participant question to the organizer group and Telegram accepted an organizer reply to the participant. This was a single-person test, not a five-organizer production deployment. Old test sessions in the existing group reused question IDs; do not use that group for real participants until IDs and session handling are addressed. Test messages should be fictional.

The bot is not guaranteed to answer every question correctly. Unconfirmed event details require organizer review. A group member can see questions posted to the group; use a trusted private group. Delivery failures and uncertain outcomes need reconciliation before retrying. No guarantee of exactly-once delivery is made.

## Run the web simulator locally

Requires Python 3.12 and the packages in `requirements.txt`:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python model_files.py
WA_RECEIVE=0 WA_SEND=0 .venv/bin/python server.py
```

Open `http://127.0.0.1:8765`. The operator page at `/ops` is for local use on a trusted machine only. Model setup may download files; use `RELAY_RULES_ONLY=1` when working without the model.

## Verify

```sh
.venv/bin/python -B -m unittest
node --check app.js
```

See [DEPLOY.md](DEPLOY.md) for test boundaries and operational limitations. Code for earlier channel experiments remains in the repository but is disabled in this demo; it is not the current product direction.
