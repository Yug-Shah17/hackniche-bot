# Relay · Evidence-Bound WhatsApp Support Bot for HackNiche 5.0

> **Zero hallucinations. Zero per-message API cost. Sub-10 ms local CPU routing.**  
> Built for **GDG DJSCE Mumbai** as a working local prototype for **HackNiche 5.0**, grounded in verified **HackNiche 4.0** archive sources until official 5.0 details are published.

Every factual reply cites an exact archived URL and section label, explicitly marks itself as a **HackNiche 4.0 example** (never inventing unconfirmed 5.0 dates, sponsors, or rules), and escalates anything outside verified evidence to organizers.

---

## Why Relay Stands Out

- **Zero-hallucination evidence architecture:** No generative LLM invents answers. Every automated reply comes from reviewed records in `faq.py`, `rounds.py`, and `directory.json`, paired with its exact source URL and section label.
- **100% local, ₹0 inference:** Runs `all-MiniLM-L6-v2` locally via ONNX Runtime (`~91 MB`, `~3–9 ms/query` on Apple Silicon CPU) with automatic rules-only fallback (`RELAY_RULES_ONLY=1`). Zero API keys, zero cloud latency, zero token spend.
- **Safety-first inbox triage:** Screens spam, scams, abuse, and safety incidents *before* FAQ routing. Safety reports (phishing/OTP/QR scams, electrical hazards, harassment, physical fights — including Devanagari script) bypass rate limits and jump to **Priority**, while spam floods collapse silently into **Filtered**.
- **Race-safe numbered organizer group handoff:** Concurrent SQLite transactions (`BEGIN IMMEDIATE`), conditional ticket claims, idempotent webhook replay protection, and numbered `@bot Q#` / quoted organizer replies ensure **one question → one owner → one private reply**.
- **Verified by 74 automated tests + mixed-load stress test:** Tested under 400 spam messages + 400 webhook retries alongside concurrent genuine requests (`6.6 ms` median, `8.0 ms` max local response).

---

## System Architecture

```mermaid
flowchart TD
    In["Inbound Participant Message (Web Simulator or Signed Webhook)"] --> Mod["Local Moderation & Triage (moderation.py)"]
    Mod -->|"Phishing / Hazard / Harassment"| Pri["Priority Safety Report (Bypasses Rate Limit)"]
    Mod -->|"Spam / Promo / Abuse / Chatter"| Fil["Silent Filtered Queue (Grouped by Fingerprint)"]
    Mod -->|"Clean Message"| Guard["Scope, 5.0 Boundary & Clarify Guards (dialogue.py / routing.py)"]
    Guard -->|"Missing Subject"| Clar["Ask Clarifying Question (No Guess)"]
    Guard -->|"Unsupported / Unconfirmed 5.0"| Org["Organizer Handoff Ticket (Numbered Q#)"]
    Guard -->|"In-Scope"| Match["Deterministic Rules + Preamble Clause + Follow-up Context (15 min)"]
    Match -->|"Matched"| Ans["Verified 4.0 Answer + Exact Citation URL"]
    Match -->|"Unmatched"| Vec["Local ONNX MiniLM Encoder (semantic.py, 384-dim)"]
    Vec -->|"Score >= 0.49 & Margin >= 0.06"| Ans
    Vec -->|"Low Confidence / Ambiguous"| Org
    Org --> Grp["Simulated 5-Organizer Group (group_flow.py)"]
    Pri --> Grp
```

### Numbered Organizer Group Handoff (`@bot Q#`)

```mermaid
sequenceDiagram
    participant P as Participant
    participant R as Relay (SQLite + Router)
    participant G as Organizer Group (5 Leads)

    P->>R: "Can a team mix students from two colleges?"
    R->>R: Scope guard rejects unverified cross-college rule
    R->>G: Posts "Q1 · [screened question]"
    R-->>P: "I can't confirm that for HackNiche 5.0. Passed to organizers."
    G->>R: Organizer replies "@bot Q1 Yes, cross-college teams are allowed."
    R->>R: BEGIN IMMEDIATE transaction claims & closes Q1 once
    R-->>P: Delivers single attributed organizer reply to original sender
    G->>R: Second organizer replies "@bot Q1 Duplicate answer"
    R-->>G: Group notice only (no duplicate message sent to participant)
```

---

## Measured Engineering Results

All measurements below are reproducible locally with **₹0** runtime cost (full log in [03_verification/check.md](03_verification/check.md)):

| Verification Check | Measured Result |
|---|---|
| Full unit & integration suite (`unittest`) | **74/74 passing** (`11.96 s`), `ruff check` & `node --check app.js` passing |
| Mixed-load stress test (400 ads + 400 retries + 20 genuine requests) | **400/400 spam held** in 20 groups, **10/10 FAQs answered**, **1/1 priority report**, **6.6 ms median** |
| Fresh English-only blind check (40 cases, 45 turns, 0 duplicates) | **15/20 supported**, **8/8 Organizer**, **5/5 Filtered**, **4/4 Priority**, **2/3 Clarify**, **0 missing `4.0` labels**, **9.44 ms/query** |
| Sender & context isolation (`test_language_evidence.py`) | Per-sender 15-minute context window; interleaved chats never leak topics |
| 4-model CPU comparison (Colab Pro CPU) | Kept `all-MiniLM-L6-v2` (`91 MB`, `~3 ms` local ONNX) over `multilingual-e5-small` (`471 MB`, `58.1 ms`, 3 unsafe) and `bge-m3` (`2.27 GB`, `270.1 ms`) |

> **Honesty boundary:** The local simulator models WhatsApp webhooks, signed payloads, numbered group replies, and outbox queues end-to-end, but **does not send live Meta WhatsApp Cloud API traffic** and **never claims unconfirmed HackNiche 5.0 facts**.

---

## Quick Start (Local Demo)

### 1. One-time setup (Apple Silicon / Python 3.12, no API keys)

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python model_files.py
```

### 2. Run the HackNiche 5.0 preview server

```sh
WA_RECEIVE=0 .venv/bin/python server.py
```

- **Participant & Organizer Simulator:** `http://127.0.0.1:8765` (uses `preview.sqlite`).
- **Operator Evidence Dashboard:** `http://127.0.0.1:8765/ops`.
- **Switch to 4.0 Archive Mode:** stop the server and run `RELAY_EDITION=4.0 WA_RECEIVE=0 .venv/bin/python server.py` (uses `inbox.sqlite`).

### 3. Run the verification suite

```sh
.venv/bin/python -B -m unittest -v
ruff check *.py 03_verification/*.py
node --check app.js
```

---

## 60-Second Interview Demo Script

Open `http://127.0.0.1:8765` in two side-by-side windows — a narrow window for the **Participant** and a wide window for the **Organizer**.

| Time | Action | What It Proves |
|---|---|---|
| **0–10 s** | Ask `"Team size"` | Sourced 4.0 example answer (`2–4 students`) with Devfolio citation link. |
| **10–20 s** | Follow up with `"What about five?"` | Stateful 15-minute per-sender follow-up resolution without re-stating the topic. |
| **20–30 s** | Send `"Buy now free cash"` | Silently routed to **Filtered** on desktop; zero organizer alert noise. |
| **30–40 s** | Send `"Someone asked for my OTP"` | Immediate **Priority** safety alert pinned above ordinary tickets. |
| **40–55 s** | Claim as **Mira** and reply `"I've flagged this for review."` | Atomic claim exclusivity + single attributed reply delivered to the participant. |
| **55–60 s** | Click **Try the AI** with `"Do I need a partner to compete?"` | Live read-only side-by-side comparison of rules baseline vs. local MiniLM semantic router. |

### Interactive 5-Organizer Group CLI Demo

```sh
.venv/bin/python group_demo.py
```

| Try in terminal | Expected behavior |
|---|---|
| `@bot q2 Please check your application dashboard.` | Delivers reply to Participant B; Q1 and Q3 keep their numbers. |
| `/reply Q1 Please check the team rules.` | Simulates quoting Q1; delivers reply to Participant A. |
| `@bot yes` or `@bot Q2 Another answer` | Posts group guidance only; blocks duplicate or ambiguous private replies. |
| `@bot Q3 Please ask at check-in.` | Delivers reply to Participant C. |

---

## Verified Knowledge Base & Sources

All example facts are audited against HackNiche 4.0 public sources (reviewed 27 December 2026):

- **Event Site** ([hackniche4.vercel.app](https://hackniche4.vercel.app/)) — eligibility, selection stages, venue, certificates.
- **Devfolio Listing** ([hackniche4-0.devfolio.co](https://hackniche4-0.devfolio.co/)) & **Schedule** ([schedule](https://hackniche4-0.devfolio.co/schedule)) — registration fee/deadline, team size (`2–4`), rules/NDA, domains, prizes (`₹50k / ₹30k / ₹20k`), organizers.
- **Devfolio Offline Guide** ([guide.devfolio.co](https://guide.devfolio.co/docs/guide/participating-in-hackathons/offline-hackathons)) — step-by-step team application procedure.
- **DJSCE GDG Annual Report 2025–26** ([PDF pp. 17–19, 23](https://www.djsce.ac.in/images/IT%202026-27/GDG%20Annual%20Report%2025-26.pdf#page=18)) — 4,000+ registrations, 39 shortlisted teams (143 participants), judging criteria, on-site mentoring/judging timetable, 10 sponsors.
- **GDG DJSCE Public Directory** ([team](https://gdg-djsce.vercel.app/team) · [co-committee](https://gdg-djsce.vercel.app/team/cocom)) — 15 leadership entries and 66 co-committee entries for role/LinkedIn lookups.

---

## Production Path to Live HackNiche 5.0 WhatsApp

The webhook verifier (`cloud.py`), HMAC signature check, replay deduplication, numbered group adapter (`group_flow.py`), and outbox send contract are already implemented and tested with a mock HTTP transport. Going live for HackNiche 5.0 requires:

1. Swapping 4.0 sample records in `faq.py` and `rounds.py` with confirmed HackNiche 5.0 facts.
2. Deploying behind HTTPS with `WA_RECEIVE=1`, `WA_VERIFY_TOKEN`, `WA_PHONE_ID`, and `WA_APP_SECRET`.
3. Connecting a delivery worker with retries/status callbacks to Meta's [WhatsApp Business Cloud API](https://www.postman.com/meta/whatsapp-business-platform/overview) and adding organizer authentication.

---

## Project Documentation

- [01_product/PRD.md](01_product/PRD.md) — Product requirements, user journeys, and interview release plan.
- [02_design/TRD.md](02_design/TRD.md) — Technical architecture, SQLite concurrency model, and webhook design.
- [03_verification/ACCEPTANCE.md](03_verification/ACCEPTANCE.md) — Acceptance criteria, browser checks, and benchmarks.
- [03_verification/check.md](03_verification/check.md) — Complete chronological verification ledger and known limitations.
