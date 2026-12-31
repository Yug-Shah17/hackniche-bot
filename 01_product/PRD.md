# Product requirements · HackNiche Relay

**Start here** — [Interview release plan](#interview-release-plan) · [WhatsApp workflow](#whatsapp-workflow--t1) · [Reframe and sharpen notes](#research-notes--what-the-whatsapp-bot-has-to-decide).

## Problem and outcome

Participants ask the same question in many ways. A missed paraphrase wastes an organizer’s time. A confident answer about an undocumented rule can mislead a team. Relay should resolve common questions in one exchange, with a source participants can open. A person should take over when the evidence runs out.

The default local portfolio demo previews HackNiche 5.0 with example data from the completed HackNiche 4.0 edition, 25–26 March 2026. The [source inventory](../README.md) sets the information boundary. No registration is open through this app.

## Interview release plan

**Proposed finish line** — A panelist asks an unfamiliar question and a follow-up. The student sees either a supported answer with a source or one useful next step. When an organizer answers Q2 out of order, the right private conversation updates exactly once. The presenter can show how this decision was made, what was tested and which parts are simulated.

**Starting point** — [T1 evidence](../03_verification/check.md) covers synthetic WhatsApp events. The [older walkthrough](../README.md#one-minute-panel-demo) and [group simulation](../README.md#try-the-five-organizer-group-locally) currently demonstrate different journeys. The original 2–3 day target was for the prototype. The interview date and live account access are unconfirmed. Prioritize the local demonstration and make live readiness a separate verdict.

### Build sequence

Keep the Python and SQLite backend, existing browser UI and local retrieval model. Follow the [T2–T4 implementation details](#implementation-order-after-approval) and [evaluation protocol](#how-to-decide-whether-it-is-better). These are planned checks. A later stage starts when its dependency passes.

| Order | Work and owner | Acceptance before proceeding |
|---|---|---|
| 1 · T2a | The next worker inventories the approved sources by edition, page, section and topic. A separate evaluator freezes the 60 fresh conversations and expected evidence before tuning. Save the baseline in the verification record. | Every promised FAQ has a source or an explicit gap. Keep test families separate from tuning examples. Reproduce the existing online-attendance and judging misses independently of the fresh set. |
| 2 · T2b | Improve retrieval and follow-ups in the existing router. Compare the current matcher with retrieval followed by checks for missing conditions, conflicting dates, negation and edition. Preserve correct parts of mixed requests. Ask one clarification or forward only the unresolved issue. | Run the T2 checks below. Meet the blind-set thresholds, including at least 27 of 30 supported conversations answered with evidence, all ten relevant unknowns routed, and zero invented facts, leaks, duplicate answers or missed safety reports. Confirm the other chat remains unchanged after a topic switch, expiry or restart. |
| 3 · T3 | Protect the group under varied traffic. Compare false blocks with unnecessary alerts. Preserve access to help after a participant is incorrectly filtered. | Run the two-client workload below with new wording. Verify the actual group posts, private recipients and recovery message. Add a second run where many genuine teams report the same outage. Group the alert and preserve each case. Report p95 latency with and without the flood. |
| 4 · T4 | Prototype the same registration question as text, screenshot, native PDF and scanned PDF. Then integrate the best working extraction path into the signed message handler. | Compare exact field values and sources on at least 12 paired fixtures covering readable, unclear and conflicting material. Clear examples must match the text answer. Unreadable details must trigger recovery. No unsolicited file sharing, new facts from uploads or silent drops. Confirm regular text still works during slow extraction. |
| 5 · T5 | Connect the existing participant view and a simulated five-member group in one local demonstration. Use the real decision and ticket logic. Preserve the browser claim workflow separately. | Pass the panel rehearsal below three times from clean temporary storage, including one run offline. Run the existing browser checks and full suite. Keep a tested local fallback if the venue network fails. |
| 6 · T6 | Once authorized, validate the real WhatsApp transport and club access in the order below. | Require device evidence for each live capability. Mark unavailable capabilities as simulated or blocked. A successful local run cannot pass this stage. |

**Interview quality bar** — All showcased paths must pass on every rehearsal. Show absolute counts and examples of misses. Keep the blind set sealed until candidate selection. If it exposes a defect, keep that case as a regression and use fresh untouched cases for the next independent assessment. Do not infer universal accuracy from a fixed test set.

### T5 · One screen for the panel

Use `index.html`, `app.js` and `style.css` for a clearly labeled local WhatsApp simulation. Reuse `group_demo.py` fixtures and `server.execute` through an isolated, loopback-only demo interface with fictional identities and a disposable database. Do not expose the demo controls on the live webhook host. Verify that two private chats and the group can be driven independently before visual polish.

Show the answer and source first. Keep the student chat and organizer group side by side on desktop and switchable on a phone. Use existing styles and a visible label for the 5.0 preview with 4.0 data. Let the presenter inspect the chosen topic, supporting passage, handoff reason and delivery state. Keep participant IDs, raw uploads and private history out of the group. Show pending, failed, retry and already answered states in words.

| Time | Panel action | Observable result |
|---|---|---|
| 0–25 seconds | Invite a panelist to rephrase a question about registration or rounds, then ask a short follow-up. | An edition-labeled answer cites the right passage. A different participant cannot inherit the topic. |
| 25–45 seconds | Send a synthetic screenshot with a misleading date or an unreadable digit. | The bot uses the approved source or asks for a clearer crop. No alert for the conflicting file alone. |
| 45–75 seconds | Open three distinct unresolved cases. Let two organizers answer Q2 at once. Try a bare @bot and a quote that disagrees with Q3. | One private answer to the Q2 sender. Q1 and Q3 remain open. Ambiguous input stays in the group. |
| 75–90 seconds | Compare a scam promotion with a participant reporting the same words. | Only the report alerts the group. Show the measured mixed-load results and one remaining limitation. |

Extend `03_verification/browser_check.py` to exercise the actual controls and assert stored state after reload, duplicate clicks and a failed delivery. Inspect desktop, phone, 320 px reflow, keyboard focus, screen-reader status text and 200% text resize. Test an absent encoder and a missing file reader. Require an honest fallback or clear recovery. Run the [release checks](../03_verification/ACCEPTANCE.md) serially. Record the revision, fixture set, transcripts, timing, observed misses and devices tested in the verification record. Prepare a one-page explanation of retrieval, source checks, moderation and the first-answer transaction.

### T6 · Live WhatsApp trial

1. **Check feasibility early.** Confirm the club’s business account, group eligibility and permission to use a test number. Follow the [group constraints](#how-the-five-organizers-answer). Check expected costs before any send. If group access is unavailable, retain the local simulation. A private WhatsApp trial alone needs separate approval and must be labeled accurately.
2. **Separate the live boundary.** Before exposure, implement a dedicated HTTPS [webhook](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview) entry point. Keep demo and organizer HTTP routes private. Verify signatures, destination, roster membership and group identity. Confirm consent, approved content, retention and removal of personal data. Keep credentials out of chats and fixtures.
3. **Prove private delivery first.** Use authorized test participants only. Connect `cloud.send` to a persistent outbox worker. Acknowledge after durable intake. Verify actual text and media payloads, delivery statuses, duplicate events, restarts and the permitted response window. Simulate rejected, delayed and uncertain sends. No blind resend on uncertain delivery.
4. **Prove the five-member group.** Capture sanitized event shapes for group posts, native replies and mentions. Map provider post IDs back to the permanent question serial. Repeat the three-question race with authorized devices, replay an old reply, remove a member and test an outsider. Prove one correct delivery, no cross-chat disclosure and no duplicate. Disable the live route on a routing or privacy failure.

**Next handoff** — T2a starts with the evidence inventory and baseline. Keep authoring and evaluation separate. The orchestrator reviews each stage against its actual output before updating its verdict. The prior [T1 tests](../test_group_flow.py) remain mandatory regressions.

## Essential journeys

| ID | User need | Acceptance |
|---|---|---|
| P1 | Get one clear answer | A chip and a supported rewording produce the same archived fact and source. A question about cost gets the fee, while a question about who may sign up gets eligibility. |
| P2 | Ask naturally | Allow changes in word order, everyday synonyms, common typos, chat shorthand and selected Romanized Hindi phrases. Preserve dates, conditionals and exceptions. Test unfamiliar wording separately. |
| P3 | Understand event results | Distinguish prize places from winner identities, registrations from shortlisted participants, and stages from judging rounds. Unknown names and exceptions go to organizers. |
| P4 | Find a club contact | Search by full name, department or role. Link only profiles published by GDG. Explain missing links. Keep event contacts, club roles and the five fictional demo identities separate. |
| P5 | Get help | For distinct, in-scope unsupported, mixed or unclear requests, acknowledge uncertainty and create one ticket. Show the new ticket and an alert in active organizer tabs. One organizer claims it. Their single attributed reply reaches the correct conversation. |
| P6 | Protect the demo | No paid inference, credentials or live messaging required. No personal data in model prompts. Show a historical label and the local simulation status on desktop and mobile. |
| P7 | Ask about a round | Give dates and times for the requested on-site round. Show both mentoring and judging if the number alone is ambiguous. Resolve short timing follow-ups only in the same recent conversation. Escalate unverified screening dates and exceptions. |
| P8 | Ask in unfamiliar words | Compare the meaning of a question against supported facts locally. Preserve sources, unsupported exceptions and offline fallback. |
| P9 | Continue a conversation | Use recent context to interpret a new constraint or ask for a specific detail. Switching topic, a human reply or expiry resets the relevant context. |
| P10 | Demonstrate reliability | Inspect the route and source for a chat reply, compare the original matcher against unfamiliar questions and demonstrate a real handoff without live messages. |
| P11 | Present the next edition | Show a 5.0 proposal using 4.0 examples. Separate old dates and contacts from confirmed announcements. Keep archive access and its inbox intact. |
| P12 | Understand registration | Give the Devfolio offline team workflow and both sources. Explain platform uncertainty, preserve status handoffs and exercise a text-only WhatsApp conversation. |
| P13 | Protect organizer attention | Keep promotions, abusive content and obvious unrelated chatter out of Open. Merge repeats per sender. Bound bursts without blocking FAQs or other participants. Prioritize reports of harm even when quoting abuse. Allow manual filtering and restoration with no duplicate claims. |

## What counts as success

Every reviewed regression case must route correctly. Count wrong answers separately from unnecessary escalations. Check that racing claims and replies each have one winner. Verify both views using fictional messages. A test set measures its own examples only.

## Outside this release

No enrollment, future edition promises, automated decisions about exceptions, live WhatsApp sending, organizer authentication, broad multilingual support or open-ended generation. Confirm the next edition, approved contacts, data retention and real organizers before considering a live rollout.

## WhatsApp workflow · T1

**Status** — Product direction confirmed in conversation. See [verification status](../03_verification/check.md) for the current checkpoint. P1–P13 above document the earlier demo. This proposal replaces P5’s claim step for the WhatsApp journey and changes how an unclear message is handled. Keep the old web demo and archive working. Relay is simply the local test app. Participants and the five club members should be able to finish on WhatsApp alone.

**First useful result** — Two students ask different questions in private. A known one gets a short sourced answer. An unresolved event question appears once in the organizers’ private group. Two members answer at once. Only one answer reaches the correct student. No one claims a ticket, signs into a dashboard or sees the student’s number.

Target the original 2–3 day local prototype window for the first working conversation and the highest-risk tests. Budget the upload work after its feasibility check. No live date is agreed. No real sending, deployment, credentials, paid inference, model training, automatic publishing of organizer replies or enrollment. No dependency on a new dashboard.

### What the participant experiences

| Situation | Bot action | Organizer interruption |
| --- | --- | --- |
| “what are the steps to register” after a sponsor question | Switch to registration. Give the 4.0 Devfolio workflow, event link and guide, clearly labeled as a 5.0 example. | None |
| “when does the round 1 hapen” → “are u sure u dont have access to the dates ??” | Keep the round in context. Show the documented mentoring and judging slots with the source page. Distinguish any unverified screening date. | None for documented slots |
| “Is that allowed?” with no clear referent | Ask one concrete question. If the clarification still leaves a real event issue unresolved, pass it on with the relevant context. | At most one |
| “Can we replace an injured teammate after submission?” without an approved rule | Acknowledge the question, then send only the necessary redacted detail. | One |
| “This form is bloody broken” plus a screenshot | Help with the form. A swear word alone cannot disqualify a genuine issue. | Only for a remaining support issue |
| Promo, repeated insults, unrelated homework or fake giveaway | Redirect briefly at most once per burst. Suppress repeats and allow a fresh genuine question. | None |
| “Someone claiming to be staff asked for my OTP” | Treat the message as a report, even if it quotes a scam. Redact sensitive details and prioritize it. | One priority case, with related updates |

**Knowledge ownership** — The club supplies the approved brochure and records. Inventory each supported topic in the [existing sources](../README.md) with edition, section or page, exact fact, exceptions and review status. Cover registration, eligibility, team rules, rounds, schedule, venue, rules, sponsors, prizes, published results and contacts. Separate club directory entries from event staff. Preserve genuine gaps. The 5.0 proposal uses 4.0 examples until an organizer confirms a 5.0 fact. Never turn an archived deadline into a live deadline. Do not use a participant’s file or a single group reply to update shared knowledge.

**Attachments** — Accept a brochure PDF, a registration screenshot or a site screenshot in a private chat. Read its caption and the prior question together. With neither, ask “What would you like me to check in this file?” Extract selectable text first, then test OCR on scanned pages and images. Use the visible field or error to locate an approved answer and show its source. Ignore a conflicting date in an unofficial upload. Do not alert the group merely because the file disagrees. If the actual event question is unresolved, forward only the sanitized question. Ask for a clearer crop or typed error when unreadable. Offer that same recovery for unsupported, oversized or locked files. Never infer acceptance, payment or identity from an image.

### How the five organizers answer

1. Record the unresolved question and queue one group post such as “Q24 · Can a team replace a member after submission?” Keep the private recipient mapping server-side. Avoid names, phone numbers, raw uploads and unrelated chat history.
2. Any of the five authorized organizers can use **Reply** on that post. If quoted reply metadata is unavailable, accept **@bot Q24 Yes, …** (also accept @bot #24 for compatibility) as plain text. Assign every posted question a permanent serial within the preview database. Resolving Q1 leaves Q2 and Q3 unchanged. Require the serial for this fallback even with one open question. Ask for a reference in the group when an addressed answer is ambiguous. A bare mention, conflicting references, a stale ID, unrelated chat, an empty response or an incorrect group or an unauthorized sender cannot trigger a private message. Never guess from the last post.
3. The first valid answer committed wins. In one SQLite transaction, record it against the open question and enqueue one private reply for its original sender. Ignore duplicate events and later competing replies. Keep an internal audit of the responder. The participant sees “An organizer replied” and the answer.
4. Track queued, sent and failed delivery separately from the accepted answer. A retry reuses the same logical reply. An uncertain delivery needs reconciliation before resending. Keep pending questions visible on a failed group post and tell the student accurately what is pending. Never promise exactly-once delivery across a live network.

**Live feasibility** — [Meta’s Groups API](https://developers.facebook.com/documentation/business-messaging/whatsapp/groups) requires an Official Business Account and describes invite-only groups, a maximum of eight participants, unsupported interactive messages and per-message pricing. Five organizers plus the business fit the stated size. Club eligibility, access to an existing group, quoted reply identifiers, mention formatting and live delivery remain unverified. Start with synthetic group events and literal text. Before connecting, verify real payloads on an authorized test account, group membership, applicable messaging windows and cost. If unavailable, stop at simulation and agree a fallback with Yug. Do not silently switch the club to a web inbox.

### Implementation order after approval

Reuse Python, SQLite, the current sentence encoder and fallback, and signed webhook fixtures. Keep preview and archive databases separate. Each task follows the preceding one. The test names below for new checks are proposals.

| Task | Change and boundary | Evidence required |
| --- | --- | --- |
| T1 · First checkpoint | In `cloud.py` and `server.py`, separate private text from group replies before `ask`. Reuse `resolve`, `handoff`, message deduplication and the outbox. Pass message ID, sender, group ID if present, quoted post ID if present and text through a mock adapter. Verify the signature and destination before routing. Preserve the old browser claim API for compatibility. | Add `test_group_flow`. Replay the first useful result above with two simultaneous answers, reversed order, a replay and a failed send. Repeat with two open questions, a quote for Q24 carrying Q25, bare @bot, a nonmember, wrong group and forged signature. Expect one accepted answer per resolved case, one correct private outbox entry, zero leaks or group loops. Verify via `.venv/bin/python -m unittest test_group_flow test_bot.BotTests.test_webhook test_bot.BotTests.test_claim_and_reply`. |
| T2 · Evidence and context | In `preview.py`, `routing.py`, `rounds.py` and `server.py`, separate relevance from answerability. Compare existing retrieval with checks for edition, number, negation, conditions and source support. Scope the last useful topic to that sender and edition for at most 15 minutes. Clear on topic change, human answer or expiry. | Extend `test_routing` and `test_rounds`. Run `.venv/bin/python -m unittest test_routing test_rounds test_bot.BotTests.test_preview_whatsapp`. Check actual answer and page as well as the route. Test two interleaved chats and fallback without the encoder. |
| T3 · Protect the group | In `moderation.py` and `server.py`, reuse sender limits, repeat detection, safety priority and recovery. Add burst detection across senders. Batch suspicious repeats without merging private recipients. Keep a way to challenge an incorrect filter without creating unlimited alerts. | Run `.venv/bin/python -m unittest test_bot.BotTests.test_mixed_load test_bot.BotTests.test_text_challenge test_moderation` and the new mixed workload below in `test_group_flow`. Measure actual group posts and delivery recipients. |
| T4 · Private media | The current `cloud.incoming` accepts text only. First prototype local text extraction and OCR on paired fixtures. Compare correct field, date, time, memory and latency before choosing dependencies. Then support signed image and PDF events with media ID, verified type and optional caption. Use a mock fetcher. Bound bytes, pages, pixels, time and concurrency before expensive work. Keep extraction outside SQLite write transactions. | Add `test_media` and run `.venv/bin/python -m unittest test_media test_group_flow`. Exercise the same question as text, native PDF, scan and image. Include a cropped digit, expired fetch, spoofed type, locked or oversized file, malicious instruction, replay, another sender’s follow-up and a text FAQ during slow OCR. No silent drops, raw file logs, cross-chat access or alert solely for a bad upload. |

Proposed privacy default for the prototype is synthetic files, transient processing and only the minimum redacted context for a follow-up. Do not train on uploads or forward raw content. Confirm retention, access and the five real identities before live use.

### How to decide whether it is better

- **Blind conversations** — Freeze 60 new synthetic conversations before tuning, with 20 supported paraphrases, 10 follow-ups or topic changes, 10 relevant unknowns, 10 spam attempts, 5 genuine reports and 5 unclear messages. Separate paraphrase families across development and evaluation. Label the expected fact, source, action, recipient and acceptable clarification. Include “Judging rounds kitne the?” versus “Judging rounds kitne honge?” and “registration link nahi chal raha” versus a promotion posing as help. Score the same cases with both versions. Keep the original regression tests.
- **Proposed acceptance** — Require zero unsupported factual assertions, wrong recipients, duplicate accepted replies or missed reports on this set. Resolve at least 27 of the 30 supported conversations correctly with evidence. All 10 genuine unknowns must reach the group. Record unnecessary posts and missed requests separately. Keep a list of failures even if totals pass. A reused test set is a regression set.
- **Mixed traffic** — Repeat the [previous two-client baseline](../03_verification/check.md). Then use two synchronized clients with 20 simulated spam senders × 20 varied messages plus identical-ID retries, interleaving 10 genuine FAQs, 10 legitimate unknowns and one scam report. Include evasive spelling, quoted abuse and a loud sender who later asks a real question. Expect zero spam posts, 10 sourced FAQ replies, 10 separate support cases plus one priority case, and no additional posts on replay. Count the recovery question separately. Report local median and p95 latency versus clean traffic. Distinguish simulated senders from concurrent connections.
- **Review** — Run the [existing release checks](../03_verification/ACCEPTANCE.md) once on the final state and check the simulated private and group transcripts side by side. Verify archive compatibility. Check existing approval behavior for compatibility. Group answers must never become shared facts automatically.

**T1 review** — Show the two private transcripts, the group post and the outbox count. Review that checkpoint before changing retrieval or adding uploads.

## Research notes · What the WhatsApp bot has to decide

### Reframe

Three failures can look like “the bot isn't smart.”

| Problem | How to tell |
| --- | --- |
| Retrieval failure | The published date exists but the search results miss the relevant round. |
| Context loss | The date question works alone and fails as “and when did that close?” |
| Triage failure | The bot treats a missing answer, an unclear question and an unsolicited promotion alike. |

Start with triage. A better search score cannot decide who needs a human. In a local MiniLM probe, “Can teammates be from different colleges?” scored 0.9498 against the same question with “same” substituted for “different”. A genuine paraphrase scored 0.9177. These are similarity scores from one comparison. They cannot establish accuracy or whether the rules support either answer.

### Vocabulary ranked by its effect on this build

| Term and example | What it means here | What to ask the builder for |
| --- | --- | --- |
| 1. [Semantic search](https://www.sbert.net/examples/sentence_transformer/applications/semantic-search/README.html) | Retrieve candidate facts by meaning when participants rephrase a question. | Show which passages were retrieved and separately check that one answers the specific question. |
| 2. [Session parameters](https://cloud.google.com/dialogflow/cx/docs/concept/parameter) | Remember short-lived details such as the round or the document being discussed. | Resolve “what about the second one?” only in the right chat and reset stale context. |
| 3. [Grouping](https://prometheus.io/docs/alerting/latest/alertmanager/) | Bundle similar alerts so five organizers can see a spike without receiving a ping per message. | Show one notification with a count and keep each participant’s case private and independently answerable. |
| 4. [Deduplication](https://prometheus.io/docs/alerting/latest/alertmanager/) | Recognize repeat deliveries of an event already handled. | Replay one message ID and prove there is only one ticket and one logical reply. |
| 5. [Groups API](https://developers.facebook.com/documentation/business-messaging/whatsapp/groups) | Meta provides a separate interface for eligible businesses to use WhatsApp groups. | Demonstrate a mock organizer alert and keep the question pending when group delivery is unavailable. |
| 6. [OCR](https://docs.cloud.google.com/vision/docs/ocr) | Optical character recognition reads text in screenshots and scans. | Show the exact region containing the date and ask for a clearer image if a digit is missing. |
| 7. [Asymmetric search](https://www.sbert.net/examples/sentence_transformer/applications/semantic-search/README.html) | A short question can point to a much longer section of a PDF. | Return the matching passage and page, keeping the rest of the file private. |
| 8. [Indirect prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) | An uploaded file can contain instructions intended to manipulate a model. | Keep file text separate from commands and prove it cannot change event facts or send an alert by itself. |
| 9. [Webhooks](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview) | WhatsApp delivers events to the server even when nobody has Relay open. | Replay signed local text and attachment fixtures through the same entry point. |

These systems illustrate design choices. They introduce no required cloud service.

### Two useful comparisons

- **Incident response** uses grouping and deduplication to protect attention. Two people reporting the same broken registration form still need separate replies. A single alert can represent both cases.
- **Document search** uses OCR and asymmetric search to locate evidence. Finding “March 25” in a screenshot says what the screenshot shows. Only the organizers can confirm whether it applies to the next edition.

A missed question can disappear silently. Give participants a way to challenge a bad answer or a mistaken filter, and make recoveries visible to organizers. Keep these distinct from repeat alerts. Protect private receipts, registration IDs and phone numbers even in diagnostics.

**Reframed brief** — Build a WhatsApp triage service for HackNiche 5.0. Use session context and semantic search to find evidence, label 4.0 examples, explain private attachments and post relevant unresolved questions to the five organizers and return the first authorized answer privately. Group noisy alerts, preserve every legitimate case and verify that the right participant receives one reply.

### Sharpen

1. A support lead would measure **wrong answers, missed requests and interruptions** separately. A bot can appear efficient by silencing everyone.
2. Start with original participant turns, including typos and topic changes, the dated source passages, sample brochure pages, screenshots and webhook deliveries. Use synthetic or consented redacted examples. Keep a fresh set hidden from tuning.
3. Replay identical conversations against the current router and a candidate. Record the expected fact, acceptable evidence, action and recipient before testing. Use SQLite fixtures, signed webhook simulations, two concurrent clients and matched text, PDF and image examples. Compare native PDF extraction with OCR on the same pages.
4. Evidence comes from the source page, expected outcome labels, ticket and notification counts, and participant-visible replies. Have a club member resolve genuinely disputed cases before counting them as correct.

### Brief for the next implementation stage

Across the planned checkpoints, prototype the smallest complete support conversation. Compare the existing router with a version that checks whether the question belongs to the event and whether the retrieved passage actually answers it. Include follow-ups, changes of subject, misleading near matches, one private upload and concurrent unrelated traffic. Recommend the simplest option that meets the agreed checks, using measured mistakes and organizer interruptions. Publish the misses alongside successes in the local verification record. Respect the WhatsApp group, no-claim workflow and approved-source policy. Confirm retention with the club before live use. Do not send live messages.
