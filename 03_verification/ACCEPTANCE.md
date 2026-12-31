# Acceptance plan · Local release

Run commands from the bot root. Use synthetic inputs. Keep model-generated cases separate from roster data and review expected labels before scoring.

## Operator workflow and T2a

Use the [operator commands](../CONTEXT.md). [Gate tests](../test_ops.py) must reject missing checks, malformed output, old revisions, wrong reviewers and missing approval. [Browser replay](check_ops.py) exercises detail navigation, keyboard controls, offline response recovery and narrow screens. A prior revision must not appear approved after an edit.

Run `.venv/bin/python baseline.py replay` with the original local fixtures to compare the archived evidence and known baseline. [Evaluation tests](../test_baseline.py) check count, split, expected evidence and isolation. Never regenerate the blind set to improve a score. The next checkpoint must compare the candidate against the preserved original baseline before reporting improvement.

## T1 · WhatsApp group

Use signed simulated webhooks and temporary SQLite storage. Run `.venv/bin/python -m unittest test_group_flow test_bot.BotTests.test_webhook test_bot.BotTests.test_claim_and_reply` from the bot root.

| Check | Pass condition |
|---|---|
| Three unrelated private participants | One published FAQ has a source. Three genuine unknowns produce Q1, Q2 and Q3. No duplicate on replay. No private recipient ID in the group. |
| Addressing and recovery | Q2 can be answered first via @bot Q2. A quote works without typing a number. Bare mentions, missing targets, conflicting references and stale numbers never reach a participant. Clarification stays in the group. |
| Authority | Bad signature, wrong destination, wrong group, nonmember and casual chatter create no private replies. A filtered message cannot generate an alert. |
| Concurrency and restart | Race two valid responses. One wins, one private answer is queued, and no claim is needed. Replay, restart and retry a failed delivery without another logical answer. |
| Existing paths | Run the compatibility checks below, including browser claim and reply. Report open T2–T4 separately. |

## Browser and archive compatibility

| Requirement | Evidence |
|---|---|
| P1–P3 | Compare reviewed paraphrases, near misses and unknowns before and after. Test both the topic and presence of a source. Count wrong answers and escalations separately. |
| P4 | Verify all published names, role aliases and missing LinkedIn links. Check directory search in the browser. |
| P5 | Use two browser sessions to ask a known question, escalate an unknown, observe a local alert, claim and reply. Check the other identity cannot reply and the participant sees a single response. Race two requests in automated tests. |
| P6 | Inspect desktop and mobile. Run signed webhook fixtures, replay and mocked-send tests. No actual Meta request. |
| P7 | Replay a misspelled Round 1 question, a dates follow-up and a switch to Round 2. Verify both session types, isolated senders, expiry and unknown round escalation. |
| P8 | Verify real model dimensions, previously unmatched questions, unsupported requests, earlier regression cases and the rules fallback. |
| P9 | Test quantity, rank, dates, profile and topic changes. Verify context isolation between senders. |
| P10 | Compare both routes on typed questions. Check that sandbox turns write nothing. Challenge the latest answer and race two escalation requests. |
| P11–P12 | Check 5.0 and archive source labels, the sponsor-to-registration turn, platform follow-ups, both desktop and mobile layouts, and a signed preview webhook through a human reply to a mock transport. Verify edition-specific storage. |
| P13 | Flood with repeated and varied spam, race admissions, test isolated senders, expiry, priority reports, ordinary questions, the WhatsApp outbox, manual filtering, recovery, and organizer alerts. |
| Maintenance | Run Python syntax and lint checks, `python3 -I _tools/links.py` and `.venv/bin/python -m unittest -v`. Review changes and preserve existing data. |

Keep a small, previously unseen sample for evaluation after implementation. Report misses even if regression tests pass. Do not claim a general accuracy rate.

## Reproduction

The [reviewed cases](questions.tsv) use one expected topic and one question per line, separated by a tab. UNKNOWN requires escalation. Run `.venv/bin/python -m unittest -v test_routing` for the routing checks. Run `ruff check *.py 03_verification/*.py` and `node --check app.js` for the code checks.

With the [model setup](../README.md) complete, run `PYTHONPATH=. .venv/bin/python 03_verification/benchmark.py` to score the two additional synthetic batches. Their labels are now known. The benchmark scores routing, so inspect answer text and evidence separately.

The optional [browser check](browser_check.py) uses Python Playwright with isolated temporary storage. Stop the demo first. Install the test-only dependency with `uv pip install --python .venv/bin/python playwright==1.66.1`. From the bot root, use `PYTHONPATH=. .venv/bin/python 03_verification/browser_check.py` in an environment with Playwright and its Chromium browser installed. Alternatively set CHROMIUM_PATH to a compatible local Chrome executable. The mobile test emulates a 375-pixel viewport.

For mixed traffic, run `.venv/bin/python -m unittest test_bot.BotTests.test_mixed_load test_bot.BotTests.test_text_challenge` with the demo stopped. Replay the second flood with `PYTHONPATH=. .venv/bin/python 03_verification/unknown_flood.py`. Count held copies separately from tickets and webhook retries. Keep the local timings distinct from WhatsApp delivery latency.
