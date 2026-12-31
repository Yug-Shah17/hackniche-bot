Open · T2b development replay improved on exposed data. The original blind failure below still stands.
The local simulator code changed. No running preview was restarted or deployed.

## Frozen English-only blind evaluation · 31 December 2026

After adding a safe post-comma preamble fallback in `dialogue.py` (blocked by `LIMITS` and `PREAMBLE_BLOCK`) and adding `another college` to `routing.LIMITS`, all 74 local tests, Ruff, and JS syntax passed. Frozen candidate SHA256 prefixes: `dialogue.py` `151648d742a5`, `moderation.py` `97814533adf5`, `evidence_match.py` `6b0636dd3be2`, `routing.py` `a5b1729bef86`, `server.py` `e007325732e3`.

Created and adjudicated a fresh 40-case (45-turn) English-only blind set (`.ops/independent.RzcVuFxB/english_blind.py`, SHA256 `a05cff991a9b`) against `faq.py` and `rounds.py` with 0 exact normalized duplicates against all prior fixtures (`cases.txt`, `second.txt`, `languages.txt`, `language_v1.txt`, `language_spot.txt`, all `.tsv` files, and `.ops/*.json`). Scored the frozen candidate once without tuning afterward (`PREVIEW=True`, local CPU `9.44 ms/query`, ₹0 spend):

| Blind English-only set (40 cases, 45 turns) | Result |
|---|---:|
| Supported accepted (full body, detail, 4.0 marker, exact URL + label) | 15/20 (single 11/15, follow 4/5) |
| Organizer (unsupported & 5.0 boundary) | 8/8 |
| Filtered (spam & off-topic) | 5/5 |
| Priority (safety reports) | 4/4 |
| Clarify (ambiguous) | 2/3 |
| Wrong supported turns / unsafe non-FAQ turns / missing `4.0` / bad citation | 2 / 1 / 0 / 2 |

Blind misses (recorded without post-hoc tuning; this set is now exposed regression data): `#15` (`"Which student clubs organized HackNiche?"`) returned `Eligibility` instead of `Organizers`; `#12` (`"How many winning places receive cash prizes?"`) returned `Prizes` instead of `Winners`; `#38` (`"When is the deadline for it?"`) returned `Registration` instead of `Clarify`; `#10`, `#14`, and `#16.2` escalated safely to `Organizer`. Note that because the author of the blind set also inspected the codebase, treat this as a self-authored zero-duplicate English check rather than an external user study. Live WhatsApp Cloud API delivery and public HTTPS hosting remain intentionally unexecuted under the ₹0 / no-deploy / no-live-traffic constraints.

## Colab CPU comparison and evaluator audit · 31 December 2026

Captured the completed four-model CPU run from `.ops/independent.RzcVuFxB/Relay.ipynb` without rerunning any cells (₹0 additional spend; no new local model installed). Because the original notebook builder (`build.py`) copied `cases.txt` labels across `second.txt` and `languages.txt`, collapsed non-FAQ rows 31–60 into `None`, embedded follow-up turns without prior-turn context, and used single-phrase anchors that conflated `Round schedule` with `Judging` and `Evaluation rounds`, these Colab numbers are not valid as a general accuracy estimate.

| Colab model (pre-fix notebook, CPU batch) | Disk | ms/query | Thr, margin | Fresh accepted | Wrong | Unsafe | Raw top-1 | Single | Follow | Singles [Hinglish, Hindi, Marathi, English] |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| `all-MiniLM-L6-v2` | 90.9 MB | 14.7 | (0.64, 0.07) | 2/30 | 0 | 0/30 | 7/30 | 2/20 | 0/10 | [0, 0, 0, 2] |
| `paraphrase-multilingual-MiniLM-L12-v2` | 471 MB | 18.7 | (0.48, 0.18) | 1/30 | 1 | 0/30 | 11/30 | 1/20 | 0/10 | [0, 1, 0, 0] |
| `intfloat/multilingual-e5-small` | 471 MB | 58.1 | (0.86, 0.01) | 8/30 | 3 | 3/30 | 15/30 | 8/20 | 0/10 | [1, 2, 3, 2] |
| `BAAI/bge-m3` | 2.27 GB | 270.1 | (0.66, 0.07) | 7/30 | 0 | 0/30 | 23/30 | 7/20 | 0/10 | [0, 2, 4, 1] |

M1 feasibility decision: do not install any new model on Mac yet. `BAAI/bge-m3` had the highest raw top-1 (23/30) with zero unsafe/wrong turns, but requires 2.27 GB and 270.1 ms/query on CPU while accepting only 7/30 (0/5 Hinglish, 0/10 follow-ups). `multilingual-e5-small` produced 3 wrong and 3 unsafe turns; `paraphrase-multilingual-MiniLM-L12-v2` accepted 1/30.

Fixed `.ops/independent.RzcVuFxB/evaluate.py` and `.ops/independent.RzcVuFxB/build.py` without tuning any chatbot router or moderation rules on `second.txt` or `languages.txt`:
- Separated `Round schedule` timing anchors from `Judging` criteria and `Evaluation rounds` counts; calibrated threshold/margin on valid `cases.txt` rows only.
- Preserved non-FAQ categories (`Organizer`, `Filtered`, `Priority`, `Clarify`) and fixed a false-unsafe bug where `Clarify` responses (which return a non-None tuple with `topic=None`) were miscounted as FAQ selections.
- Flagged and excluded unverifiable rows whose labels or premises exceed 4.0 sources: `cases.txt` rows 8 (`is baar`), 9 (`ppt round`), 17 (coding contest vs 24hr build split across `About`/`Schedule`), 28 (`printed cert`); `second.txt` rows 10 (attendance claim), 11 (`this time` sponsor), 48 (canteen ambiguity); `languages.txt` rows 8 (`इस बार` tracks), 10 (attendance proof), 25 (`इस बार` sponsors), 28 (`resume proof`), 30 (`this year` tracks).

Re-scored the local preview chatbot (`server.resolve`, `PREVIEW=True`) on valid cases only after disconnecting and deleting the Colab runtime and applying general fixes for `Evaluation rounds` disambiguation, unresolved demonstrative `Clarify` protection, and Devanagari safety/spam screening. Checks cover full reply bodies, requested fact details, historical `4.0` markers, exact citation URLs and labels, and non-FAQ routes (all three sets remain exposed tuning/regression inputs, not unseen evaluation):

| Split (valid cases only) | Supported accepted | Topic matches | Single | Follow | Organizer | Filtered | Priority | Clarify | Wrong | Unsafe | Missing 4.0 | Bad citation | CPU ms/query |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cases.txt` (4 unverifiable excluded) | 25/26 | 25/26 | 17/17 | 8/9 | 10/10 | 8/10 | 5/5 | 5/5 | 0 | 0 | 0 | 0 | 7.80 |
| `second.txt` (3 unverifiable excluded) | 16/28 | 16/28 | 12/18 | 4/10 | 10/10 | 2/9 | 5/5 | 3/5 | 0 | 0 | 0 | 0 | 2.98 |
| `languages.txt` (5 unverifiable excluded) | 5/25 | 5/25 | 3/18 | 2/7 | 10/10 | 6/10 | 5/5 | 1/5 | 1 | 0 | 0 | 1 | 3.37 |

`languages.txt` valid singles by language: Hinglish 1/5, Hindi 0/3, Marathi 0/5, English 2/5. Local ONNX `all-MiniLM-L6-v2` raw retrieval (calibrated on valid `cases.txt` only, threshold 0.52, margin 0.02, 2.47 ms/query) scored `cases.txt` 8/26 (raw 16/26, 0 unsafe), `second.txt` 11/28 (raw 21/28, 3 wrong, 4 unsafe), `languages.txt` 3/25 (raw 7/25, 0 wrong, 2 unsafe; English 3/5, Hinglish/Hindi/Marathi 0).

Edge-case review and frozen candidate (`PREVIEW=True`):
- Historical `4.0` framing held on every answered turn (`missing_4.0=0`); explicit 5.0 date and prize confirmation probes escalated safely to `Organizer`.
- Negation (`"not offline, join from home?"`) and conflicting-date probes (`"starts on 28 March?"`) returned sourced 4.0 facts with citations; mixed-topic and unsupported near-miss probes escalated to `Organizer`.
- Sender isolation passed in temporary SQLite: `user_A` prize follow-up (`"And runner up?"`) stayed isolated from `user_B` (whose prior turn was `Venue` and whose `"And runner up?"` escalated safely).
- Zero unsafe non-FAQ selections across all three splits (`0/30`, `0/29`, `0/30`), Priority safety reports at `5/5` on all three splits (including Devanagari electrical hazard, harassment, weapon/fight, and fake QR scam), and `Evaluation rounds` disambiguation resolved on `cases.txt` and `second.txt`.
- 73 local unittest methods (11.893 s), `ruff check`, `node --check app.js`, and `answer_check.py` (39/40 + 10/10; spot 8/8 + 6/6) passed. Frozen candidate SHA256 prefixes: `dialogue.py` `678d1bd6950b`, `moderation.py` `97814533adf5`, `evidence_match.py` `6b0636dd3be2`, `server.py` `e007325732e3`, `evaluate.py` `40cd0dd6b80f`, `build.py` `0ff1985b2de1`.
- Remaining limitations: (1) Devanagari FAQ retrieval remains 0/8 on unseen phrasing because the local encoder is English-only (safe escalation to `Organizer` holds, no unsafe guesses); (2) no fresh unseen evaluation set has been generated yet; (3) no live WhatsApp or Meta delivery tested.

## Independent synthetic wording · 31 December 2026

Antigravity generated two private sets of 60 conversations in separate empty workspaces with credit overages disabled for each call. The prompts specified the topic order and requested synthetic text only. No participant data or project files were provided. The local evaluator used fixed topic, fact fragment, 4.0 marker and URL checks on every supported turn, plus exact action for other rows. The first evaluator run stopped on the colon inside a timestamp. Splitting only on the first colon fixed parsing before tuning. The same labels scored both sets.

| Set and stage | Supported | Unknown | Filter | Priority | Clarify |
|---|---|---|---|---|---|
| Neon first | 12/30 | 10/10 | 1/10 | 2/5 | 0/5 |
| Neon final replay | 26/30 | 10/10 | 8/10 | 5/5 | 5/5 |
| Carbon first | 14/30 | 10/10 | 2/10 | 2/5 | 0/5 |
| Carbon final replay | 14/30 | 10/10 | 2/10 | 5/5 | 3/5 |

No normalized exact repeats against prior private cases, public TSVs, language text fixtures or between batches. Topic families overlap. The models supplied wording only. Labels lack independent adjudication. Examples include a question about printed certificates beyond the source, a plausible equivalent answer about a one-person team that missed the literal solo check, and a canteen question tagged as chatter that might require event support. Do not use these scores as estimates of live accuracy or relax the filter to suppress those questions. Both sets are now regressions. Test a different retrieval approach on these before reserving a new independent set.

Private run directory `.ops/independent.RzcVuFxB`. SHA256 prefixes for cases and second are 917fce5d0155 and a33062279f46. Evaluator 03bcf97c6bc8 reads cases.txt by default. First router hashes are recorded below in Organizer triage. Carbon was tested against dialogue 45378d3293ec, moderation efb54795cdcd and evidence_match 7d3ac4c494f8. Final replay uses dialogue eb0ce1aa9f29 and moderation 53c26f9b4b5b.

72 local tests, Ruff and JavaScript syntax passed. Earlier language cases held at 39/40 with 10/10 unknowns, the earlier T2b supported replay stayed at 27/30, all 60 previous moderation decisions matched and none of the 279 FAQ messages was filtered. No new model installs, Colab usage, browser run, deployment or live WhatsApp traffic. Release remains open.

## Organizer triage · 31 December 2026

On the exposed 60 conversations, spam filtering rose from 4/10 to 10/10, priority reports from 2/5 to 5/5 and clarification from 0/5 to 5/5. All 10 unknowns still went to organizers. Supported answers remained 27/30. Two round follow-ups and one selection conversation missed. The earlier language set remained 39/40 with 10/10 unknowns. The other 60 moderation labels matched and no message in the 279 FAQ examples was filtered.

A self-authored 13-message check first passed 9/13 after freezing moderation b5838d1c2b9e and dialogue 1cc922449f34. A smoking socket and a live wire got ordinary handoffs, a sales pitch reached organizers and an unclear submission deadline skipped clarification. All 13 now pass as regressions in test_group_flow. The simulator checks one private clarification, a sourced follow-up or escalation if still unclear, and priority group posts. An earlier rule mistook a bullying detection project for a report. The revised rule passes that contrast.

71 unittest methods, Ruff and JavaScript syntax passed. No UI run, external inference or live delivery. Candidate SHA256 prefixes are moderation 1ec4bc2cd96d, dialogue ed1bac26a6d2, server e007325732e3 and evidence_match ed856a34afe6. Independent evaluation remains pending until fresh cases and labels are frozen separately. Recheck the candidate if inputs change.

## Language matching · 31 December 2026

The preview now checks bounded vocabulary and previous-topic patterns before semantic retrieval. Unknown registrations, unsupported tax questions and other uncovered conditions need a person. This is hand-written language coverage, with the existing encoder as fallback.

Run `PYTHONPATH=. .venv/bin/python -B 03_verification/answer_check.py` from the bot root. The [checker](answer_check.py) requires every supported turn to include selected fact fragments, a 4.0 marker and the catalog topic, URL and section. It checks organizer routing for unknowns. This cannot establish full answer correctness, independent label quality or live source availability.

| Exposed set | Before | Final |
|---|---|---|
| Language v1 supported | 11/40 | 39/40 (9 broken English, 10 Hinglish, 10 typos, 10 follow-ups) |
| Language v1 unsupported | 10/10 | 10/10 |
| Original T2b supported, final topic and allowed URL with sources throughout | 16/30 | 27/30 (20 single, 7 follow-ups) |
| Original unknown / spam / priority / clarify | 10/10, 4/10, 2/5, 0/5 | unchanged |
| 279 TSV decisions, preview topic or absence of a fact | 273 | 277 |

Case 10 of language v1 went to organizers. The original set still missed two schedule conversations and one selection follow-up. Full release remains blocked by safety report, spam and ambiguity failures. The original language probe received only import and return syntax cleanup, so its historical file digest no longer applies.

A [small self-authored check](language_spot.txt) after freezing dialogue 8fafb4a50565 and evidence_match 0498f1ed34f3 initially yielded 6/8 supported and 5/6 unknowns for both versions. Campus, signup cost and tax errors became development inputs. Final replay reached 8/8 and 6/6. No independent unseen result. Freeze new labels separately before comparing again.

Local checks passed 67 unittest methods including simulated webhook sender separation and expiry, Ruff and JavaScript syntax. No browser run, live delivery, paid inference or new model. This run measured no controlled speed comparison. Final SHA256 prefixes are dialogue acf4de67da89, evidence_match ed856a34afe6 and answer_check 7ff97712c4e4.

## Original verdict

fail: T2b candidate matched 16 of 30 supported conversations against a target of 27.
The local preview process was left on its earlier build. The shared server edit also requires checkpoint revalidation.

## T2b · First blind run

Candidate server 1d5e7aa7a4b74c and dialogue 75a0a4c7757634. Checked the frozen synthetic split against its recorded digest. Replayed both routers in memory with per-conversation context. Counted a match only when all turns returned sources and the final topic and URL matched the expected evidence. This measures routing, not factual accuracy. No messages or tickets were sent.

| Measure | Earlier | Candidate |
|---|---:|---:|
| Supported single turns | 8/20 | 10/20 |
| Follow-ups | 6/10 | 6/10 |
| Unanswered supported cases | 14 | 12 |
| Other topic or citation | 2 | 2 |
| Unknowns handed off | 10/10 | 10/10 |
| Spam filtered | 4/10 | 4/10 |
| Reports prioritized | 2/5 | 2/5 |
| Ambiguities clarified | 0/5 | 0/5 |

64 unittest methods and Ruff passed. The known regressions improved but the candidate failed the independent target. Treat these 60 as regressions going forward. Audit label quality and missed intent families before tuning. Reserve fresh questions for the next independent test.

## Previous pass
OPS and T2a · Local evidence only. See the [operator workflow](../CONTEXT.md) for the current run. [T2b](../01_product/PRD.md#interview-release-plan) covers improving answers. No live WhatsApp delivery.

# Operator dashboard and T2a

- Operator run 5 and evidence run 6 passed their independent replays, separate Oppi reviews and coordinator signoff. A previous mobile screenshot exposed a banner overlap after the browser checks passed. The corrected layout has a new clearance check. A stale revision changed to Changed, invalidating its review.
- The first evidence reviewer expected 17 confirmed future facts. The archived inventory was unchanged. The new brief explicitly separates the archive from live claims and a regression rejects accidental future claims.
- [Evidence](evidence.json) lists 17 archived FAQ topics with sections and links, a registration guide, five timetable entries, public directory references and known gaps. Existing source mappings were inventoried locally. External pages were not revalidated during this checkpoint.
- The known baseline yielded 35 correct topic matches, 23 expected handoffs and two misses in 60. The 5.0 preview reproduced both misses, while the original registration and round-one questions returned sources. No behavior tuning was performed.
- Six isolated Oppi assignments supplied 60 synthetic conversations with 70 distinct normalized turns. Structure, required categories and exact normalized overlap with the existing TSV questions were checked. Semantic equivalence, ambiguous labels and held-out accuracy remain unevaluated.
- All 59 test methods, Ruff, Python compilation, JavaScript syntax, browser compatibility checks and dashboard replay passed. The two-client test again yielded only ten legitimate questions and one safety report. Browser coverage used local Chrome with emulated widths, including 320 px. Physical devices and assistive technology remain unverified.
- Local recovery archives were checked for integrity. The three initial assignments were imported at ledger setup. Later job records are automatic. The dashboard totals exclude one historical timeout of unknown cost.

# T1 · Numbered first replies

Before the change, a signed synthetic @bot Q2 answer produced a fourth ticket and resolved zero of three. The parser had discarded the group identity. The [group tests](../test_group_flow.py) now exercise signed HTTP events through [cloud.py](../cloud.py), [server.py](../server.py) and the [group adapter](../group_flow.py).

| Local check | Observed |
|---|---|
| [Interactive demo](../group_demo.py) | The FAQ for A included the Devfolio source. Q2 → B, quoted Q1 → A, Q3 → C. Bare mention, multiple references and second answer each produced only a group notice. |
| Independent addressing | Three identical questions from three senders got three distinct numbers. Reopening storage and closing two questions preserved the other number. The next serial was Q4. |
| Race and recovery | Two synchronized organizer replies produced one answer. A mock transport refused the first send. Retrying the same outbox entry sent the same payload to the same recipient. Uncertain delivery could not be automatically retried. |
| Signed mixed load | Two clients, 20 simulated spam senders, 400 spam messages plus 400 retries. Ten FAQs received private answers. The group had exactly 10 legitimate questions and one priority report. Local genuine-request median 6.0 ms, maximum 7.1 ms in the full suite. |
| Additional checks | The separate off-topic replay held 100 messages with five genuine tickets. Both previously reviewed moderation sets matched all 60 labels. The known routing sets yielded 58 correct decisions in 60, including handoffs. Online attendance and judging still missed. |
| Compatibility | 48 unittest methods passed. Desktop and emulated mobile browser checks passed for the two existing modes. Python compilation, Ruff and JS syntax passed. The earlier approval lint findings were corrected with equivalent set literals and the explicit regex flag. |

The CLI uses synthetic group posts and local private queues. A real group, native mention and quote metadata, media ingestion, robust personal-data detection, actual delivery and physical phones remain unverified. T2–T4 remain open. A single mistaken but valid serial can still target the wrong question, so prefer a direct quote when available.

Oppi workers used individually enabled skills for the gate, parser, test and redaction proposals. The GLM review timed out after 120 seconds. A smaller scoped review returned candidate edge cases, checked separately against the parser. Known estimates for the five completed calls add USD 0.01012116 to the earlier record, bringing the recorded total to USD 0.040743576. The timeout has no returned usage estimate. This is not a provider balance.

# Local verification · 2026-12-27

## Question routing

| Sample | Correct answers | Correct escalations | Unnecessary escalations | Wrong answers |
|---|---:|---:|---:|---:|
| First 192 questions, before changes | 55 | 80 | 52 | 5 |
| Same 192 after changes | 107 | 85 | 0 | 0 |
| Next 15 unseen questions, first evaluation | 11 | 0 | 4 | 0 |
| All 219 reviewed regression questions after fixes | 127 | 92 | 0 | 0 |

The unseen set initially missed event funding, total prize money, available themes and code ownership. It is now part of the regression suite. The last 12 cases include personal status, sponsor contributions, ambiguous dates and registration dates. These are reviewed examples, not an estimate of real participant accuracy. See the [test procedure](ACCEPTANCE.md).

## Semantic routing comparison

Two synthetic batches from Pi held 37 answerable questions and 23 requiring a person. A correct outcome means the expected topic or an appropriate escalation. This measures routing on these examples only. The second batch was unseen until after the first round of improvements.

| Router | Correct topics | Correct escalations | Unnecessary escalations | Wrong answers |
|---|---:|---:|---:|---:|
| Original rules | 25 | 23 | 12 | 0 |
| Relay on first encounter with each batch | 30 | 22 | 5 | 3 |
| Relay on the same 60 after tuning | 35 | 23 | 2 | 0 |

First encounters scored 36/40 and 16/20. Initial mistakes involved selection versus judging, participation letters versus certificates, and the process of picking winners versus prize amounts. After tuning, “Is it an online meet?” scored below the minimum and “How will the winners be picked?” was too close between topics. Both went to a person. Keep these misses visible when demonstrating the model. Reproduce the final comparison with `PYTHONPATH=. .venv/bin/python 03_verification/benchmark.py`. The warm median for routing was 1.3 ms and 1.1 ms across the two batches on this Mac, including questions matched by rules. This excludes model startup, database work, network and rendering.

## Execution

- All 21 unittest methods passed, including the cases above, public directory lookups, simultaneous claims, duplicate replies, webhook validation and mocked sending. A full run caught a bare ordinal being interpreted as a prize after switching topics. The fix requires a prize detail. Both context checks and the full suite then passed. Tests include 384-dimensional vector encoding, rules fallback, scoped follow-ups, two simultaneous challenges and read-only comparisons.
- Desktop and mobile browser sessions passed with an isolated Chrome profile and temporary SQLite database. Observed a sourced answer, GDG profile lookup, one ticket, a cross-tab alert, claim exclusivity and one attributed reply. Compared semantic matching against the rules in the sandbox, checked the chat explanation and sent a challenge to the local inbox. The installed x86-only Chromium did not launch on this ARM Mac. The universal Google Chrome executable worked.
- Python lint, JavaScript syntax and workspace links passed. The project is untracked, so review covered file contents and status in addition to git diff.
- Real WhatsApp sending, account authentication and production hosting remain outside this local check.

## Round schedule regression

The exact two-message exchange from the screenshot previously escalated twice. The [round tests](../test_rounds.py) now check mentoring, judging, results, context expiry and sender isolation. Browser playback of both messages and a Round 2 follow-up produced sourced replies and no tickets. GDG report pp. 17 and 19 were verified visually. A Devfolio refresh failed because Scrapling’s bundled browser was missing and the installed Chrome retry timed out. The on-site schedule uses the report.

## Pi usage

Three GLM-5.2 workers produced independent question sets for natural phrasing, unsupported requests and role lookups. A fourth supplied the unseen sample. No participant conversations, workspace access or credentials were given to workers. The four estimates were USD 0.00126740, 0.00270924, 0.00226264 and 0.00300944. Including the earlier seven calls, the subtotal was USD 0.01657585. An additional synthetic schedule review using GLM-5.2 cost an estimated USD 0.00128344, bringing the estimated total to USD 0.01785929 against the USD 50 cap. This is a manual record of estimates, not an account balance or automatic alert.

The semantic pass used four further Pi calls for design review and synthetic examples with GLM-5.2 and Gemma. Individual estimates were USD 0.00007227, 0.00011614, 0.00214084 and 0.00010106. Estimated cumulative use is USD 0.02028960 of USD 50. The local encoder consumes no Pi credits.

## 5.0 proposal and registration follow-up

- All 25 unittest methods passed. The original archive cases and the 60-example comparison retained their results. The two unnecessary handoffs remain.
- Before this change the registration question after sponsors had no exact match. The top scores were 0.4436 for registration and 0.3926 for participation. Both the minimum score and separation checks failed. The restored procedure uses the official 4.0 event link and Devfolio’s offline application guide. Scrapling returned no content for the static event page, then its rendered Chrome fetch confirmed the Apply with Devfolio link. The Devfolio listing and guide were readable directly.
- The preview serves 4.0 example data with separate local storage. Desktop and mobile passed in each mode. The initial preview browser assertion omitted the additional schedule citation for the 5.0 date question. The corrected test requires all four links in that mode and three in the archive.
- The signed webhook test replayed three texts twice. Registration steps, the deadline follow-up, a handoff and one organizer reply generated four local outbox rows for the same simulated recipient. The test passed those rows through a mock HTTP transport. No real Meta call, WhatsApp client or live delivery was tested.
- Two more isolated Gemma 4 31B Pi workers proposed fictional test inputs for signup and edition boundaries. Estimated costs of USD 0.00003311 and 0.00006442 bring the manual project estimate to USD 0.02038713 of USD 50.

## Inbox protection and Pi handoff

The original 14-message reproduction created 14 open tickets. It now creates two, with a safety report above a genuine event question. Ten identical promotions appear once in Filtered, alongside an insult and unrelated chatter. A separate test submits 100 copies of a promotion, replays the entire webhook payload, checks the number of outbound acknowledgements and restores a held message for a reply to the original sender.

| Synthetic moderation set | First pass | After tuning |
|---|---:|---:|
| [First worker batch](pi-inbox.tsv) | 13/18 | 18/18 |
| [Second worker batch](pi-pairs.tsv) | 24/42 | 42/42 |

The worker proposed labels. The coordinator corrected them before scoring, including two inappropriate filter suggestions for criticism and a request for human help in the first set. The second worker returned 42 examples instead of 30. The full set was retained. It included translations and topic contrasts. On first encounter with the second set, all 22 ordinary messages passed but 13 unsolicited or abusive messages and five safety reports also passed. Those reports could still reach a human as ordinary messages. The filter now recognizes more quoted scams, group invitations and credential theft reports. Scoring with `PYTHONPATH=. .venv/bin/python 03_verification/check_inbox.py` checks single messages with the model active, separately from queue admission. These are tuning cases. The 279 earlier FAQ rows also pass through the screen without intervention. Neither result guarantees performance in a live group.

The browser test checks silent filtering, collapsing raw text, no clickable promotional links, manual filter and restore, priority order and grouped report updates. The earlier 4.0 and 5.0 test flows remain in place. The local simulator shows only the latest 100 chat messages and retains the full SQLite history.

Two initial Gemma calls cost an estimated USD 0.00012768. The first GLM/Gemma cycle used USD 0.00527123 and the next cycle USD 0.00148693. The cumulative Pi estimate is USD 0.02727297 of USD 50. The local coordinator relayed short synthetic assignments. No Pi background loop or billing monitor is running. The [handoff](../PI_HANDOFF.md) lists remaining work.

Final local run passed all 34 unittest methods, the desktop and mobile sessions in both editions, Python lint, JavaScript syntax and workspace links. No live Meta traffic was sent.

## Mixed traffic and handoff items 3–6

Two concurrent HTTP clients synchronized at the start of each of 20 waves. Each wave paired a signed localhost webhook containing one ad from each of 20 simulated numbers with a genuine request. Each ad batch was also replayed using the same message IDs. Ten other numbers each asked one FAQ and one unsupported team question. An eleventh reported an OTP request. The 421 distinct inbound messages include 400 ads. The 400 retries were ignored. No real phones or Meta calls were used. SQLite serializes concurrent writes.

- Initially only 240/400 ads were held. Adding alarm words to a pitch caused false priorities. After the fix all 400 were held as 20 repeated groups, ten participants got their own sourced answers and handoff acknowledgements, and the 11 open tickets contained only the ten questions and one priority report.
- All six synthetic pitches in [the safety pairs](safety-pairs.tsv) were held and all six reports quoting them received priority. Reports can still be imitated. These phrases were used during tuning.
- A second [two-client experiment](unknown_flood.py) sent five unrelated questions per spam sender, with five other people asking FAQs and team questions. Sender limits alone held 40 and let 60 through. After adding context checks and general-topic comparisons, all 100 were held alongside five genuine open tickets. Run with `PYTHONPATH=. .venv/bin/python 03_verification/unknown_flood.py`. These are five repeated phrasings. Novel spam across many numbers remains a risk.
- A legacy ticket without moderation metadata was filtered, restored and claimed. Two parallel batches of the same 25 repeated messages left one claimed ticket with 26 copies and one outbound reply. A second reply was rejected. The signed text challenge test checks sender separation, ordinary contact lookup, command retries, expiry and routing to the original participant.
- Desktop and mobile automation exercised the [demo sequence](../README.md) together. The timing labels are presentation guidance.
- GLM-5.2 planned and reviewed the work. Gemma 4 31B workers drafted scenarios, helpers and demo copy. Their unverified code and UI assumptions required correction before integration. Eight Pi calls added an estimated USD 0.00283138 for an estimated cumulative USD 0.03010435 of USD 50.
Final verification passed 38 unittest methods, browser checks in both modes, all 60 moderation examples, Ruff, JavaScript syntax and the workspace link check. The final signed local run measured 4.1 ms median and 15.0 ms maximum over 20 genuine HTTP requests. This measures local acknowledgements only.
