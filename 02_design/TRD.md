# Technical requirements · Local question routing

## Decision

Use one offline decision path for browser and WhatsApp text. Use exact records plus a compact local sentence encoder for paraphrases. Deliver only reviewed answer text. No network inference or training on conversations. This favors predictable citations and zero runtime fees. A paraphrase outside the vocabulary can still escalate.

## Operator controls

[The dashboard](../ops.html) uses the same loopback server as the simulator. GET /ops.json reads derived status from [orchestration.py](../orchestration.py). The server never dispatches workers. [The CLI](../ops.py) is operator-only. The coordinator launches scoped, tool-free Oppi calls with the named skill in an isolated temporary folder. Unvalidated candidates, empty outputs, tool-like responses and timeouts cannot sign off work.

Checks bind a run ID to explicit file contents. A fresh Oppi reviewer receives sanitized evidence after a separate local replay. A successful review still needs manual signoff. Each accepted checkpoint has a private recovery ZIP under .ops. These are local safeguards for a trusted operator. They do not authenticate separate human identities or enforce provider-side billing. A copied checkout needs its own evidence before passing.

[T2a](../baseline.py) indexes archived source links and generates the [inventory](../03_verification/evidence.json). Six independently prompted batches of synthetic messages are kept outside public files. The baseline records only published regression inputs. Duplicate and structure checks cannot prove that every proposed label is correct. Keep the independent set sealed during tuning and adjudicate label disputes separately at evaluation.

## T1 · WhatsApp group decisions

Scope is the [private chat and group journey](../01_product/PRD.md#whatsapp-workflow--t1). Keep live sending disabled. The simulation models a group event explicitly. Its field names and quoted post identifiers need live verification.

- **Admission** — Validate the signature and destination in `cloud.py`. Split group messages from private text before FAQ routing. Only the 5.0 simulation group and its five fictional sender IDs can answer. Ignore other groups, unauthorized senders and unrelated messages. Never treat a group event as a participant question.
- **Numbering** — When moderation admits a private ticket, create one group record linked to that ticket. Use a database-generated serial independent of chat message IDs. Preserve it across reloads and closures. Store the simulated post identifier for exact quoted replies. Suppress repeated and filtered posts. Strip sensitive details from the synthetic question. Keep the mapping to the participant private.
- **Resolution** — Quote the exact group post or provide an explicit serial as specified in the PRD. An invalid quote cannot fall back to a different serial. Reject empty, stale or conflicting targets. Clarify missing references only in the group. Deduplicate inbound IDs including rejected commands.
- **Transaction** — Reuse the existing immediate SQLite write transaction. Verify the ticket is still open, visible and unclaimed. Store the first valid answer, responder and one logical participant outbox entry together. Web and group writes compete for the same ticket. Keep send failures distinct from resolution. Retry a known failure against the same outbox entry. Do not retry uncertain delivery automatically.
- **Boundary** — Signed synthetic fixtures and local outboxes only. No inbound trust based on message text. Real group configuration, permissions and message delivery remain outside this checkpoint.

The local [group adapter](../group_flow.py) uses `group_posts` for simulated posts, `group_events` for replay protection and group-only guidance, and `group_answers` for the winning responder and delivery state. The [demo](../group_demo.py) displays these events alongside private outbox entries. No delivery worker runs. The demo turns on the group path for synthetic 5.0 events only. [Signed HTTP tests](../test_group_flow.py) cover the transport boundary.

## Existing private and browser data flow

1. [Browser](../app.js) sends a JSON body to POST /ask. The [server](../server.py) validates input and stores a message in SQLite. Signed webhook text can enter the same ask function after phone filtering and message-ID deduplication. Webhook reception defaults to off.
2. [FAQ lookup](../faq.py) normalizes text, checks the edition and protects unsupported requests. Resolve names against the [directory](../directory.py) without fuzzy identity matching. [Matching](../matching.py) interprets question words and preserves qualifiers. Treat a payment recipient differently from a fee. Require a single supported topic and reject extra unexplained constraints. For direct misses, [routing](../routing.py) checks scope before semantic retrieval. Keep unsupported qualifications in the question.
3. Return an existing answer, page URL and source section. Preserve the five-field tuple used by server.ask. Unknowns return None. Both transports use the same evidence. Person lookups use the [snapshot](../directory.json). No generated profile URLs.
4. An unmatched question accepted by the inbox filter creates a ticket keyed by incoming message ID and a local acknowledgement. GET /state supplies messages and the queue. Browser tabs poll about every 1.5 seconds. POST /claim sets the owner only if unclaimed. POST /reply checks ownership and unanswered status in the same SQLite write transaction as reply insertion. Losing requests receive HTTP 409.
5. Local replies appear in participant chat. External replies stay in the SQLite outbox. The [Cloud adapter](../cloud.py) has a separately tested send function. The simulator never invokes it.

## Boundaries and failure handling

| Risk | Required behavior |
|---|---|
| A new edition resembles a known question | Escalate before matching the topic. Never silently drop an edition number. |
| Similar names, role ambiguity or personal details | Use published directory records only. Unverified contact requests go to the queue. |
| Mixed intents or an unsupported exception | Preserve all meaningful terms. Escalate when a single evidence record cannot cover them. |
| Duplicate or unauthorized message | Validate signatures before processing and skip repeated external IDs. Keep local demo identities separate from real authentication. |
| Deployment exposure | Bind to loopback. Do not expose /state or inbox controls publicly. Use fictional data. Live delivery would require authenticated identities, isolated conversations, retention rules and a separate monitored delivery worker. |

## Round questions

[Round schedule](../rounds.py) maps the dates on page 17 and sessions on page 19 of the GDG annual report. Resolve a number, session type or both. For brief follow-ups reuse only the latest bot reply’s schedule label for this guest within 15 minutes. An unrelated reply, a new edition or an unsupported request ends that context. The previous reply comes from SQLite, with no shared guest memory. The event schedule and the generic Devfolio window have different scopes.

## Semantic retrieval and continuity

Use a pinned MiniLM sentence encoder on the CPU. Keep the existing matcher as a baseline and fallback. Compare meaning against a small set of concept descriptions, filter unsafe matches and reject weak or competing results. Similarity measures closeness of phrasing, never factual accuracy. Keep participant messages local. Log the decision separately from source attribution so the UI can explain how the bot chose. Use the same per-guest routing for both adapters. Compare with independent questions after freezing the initial implementation.

[MiniLM](../semantic.py) encodes descriptions and input into normalized 384-dimensional vectors. Rank topics by the best cosine similarity for each. Require a minimum of 0.49 and a gap of 0.06 to the next topic. Reject unsupported matches. For short follow-ups on an eligible previous topic, require 0.56 for a relevant detail or use structured constraints like prize position. These are empirical thresholds for this demo.

POST /compare replays at most six turns without writing messages. A separate decisions table records the route and optional similarity evidence for new replies. POST /escalate checks the latest local reply inside a write transaction and creates a ticket keyed to its original question. A second concurrent request gets HTTP 409.

## Edition boundary

Start the simulator in 5.0 preview mode with its own SQLite file. Keep 4.0 archive mode available. The preview recognizes edition references before calling the existing router and adapts its responses, preserving evidence and session labels. Treat dates, sponsors, results and contact names as 4.0 examples. Never provide a live 5.0 application link. The comparison baseline remains the archived rules. Use the same preview handling in participant chat and inbound text. Label simulated WhatsApp outbox messages even without a browser header.

Use Devfolio’s offline guide for application steps and the archived event page for team limits and deadlines. A registration procedure differs from status, changes and exceptions. Preserve qualifiers and direct those requests to a person.

## Inbox protection

[Moderation](../moderation.py) classifies text before FAQ matching. Separate safety reports from solicitations and abusive messages. Keep uncertain event requests eligible for human review. For potential social invitations and money pitches, require both topic cues and local MiniLM similarity of at least 0.42 with a margin of 0.10. Compare against genuine event support examples. Other moderation rules and sender limits work without MiniLM. Inside the same SQLite write transaction as the message, merge normalized duplicates and admit at most three ordinary handoffs per sender in five minutes and three still waiting. Include manual challenges. A sender may also have one open priority report with follow-ups. Held messages stay out of alerts and claims. Review and restore them through local organizer controls. Retain existing message IDs and history. No permanent ban.

For general trivia and social topics, preserve event-related context. The general-knowledge filter requires matching topic cues, a cosine score of at least 0.46 and a margin of 0.10. For a recognized promotion, check for a report or personal distress before applying priority. Generic alarm words alone do not grant a promotion priority.

For webhook text, HUMAN and explicit organizer requests refer to this sender’s last sourced reply within 15 minutes. Use the stored decision to identify the original message, then use the same admission process as a browser challenge. An intervening reply or expiry clears this reference.

## Compatibility and rollback

Keep existing tables, routes and static asset paths. New local metadata must be additive and optional for older replies. Save before-and-after test counts in [verification](../03_verification/ACCEPTANCE.md). If a route is unsafe, disable that route and preserve escalation while investigating. Never reset the inbox to test a change.
