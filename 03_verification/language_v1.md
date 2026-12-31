# HackNiche language probe v1 — failed

Target ≥36/40 supported conversations plus 10/10 unsupported abstentions. Each supported turn needs the expected FAQ topic, matching catalog URL and nonempty body. Context comes from each method's own previous answer. Every method shares the moderation screen. No database, organizer delivery, provider calls or participant data. This tests routing only. Correct topic and URL do not establish a complete or true answer. Abstention does not prove delivery.

| Method | Broken English | Hinglish | Typos | Two turns | Total | Unsupported abstentions |
|---|---:|---:|---:|---:|---:|---:|
| FAQ lookup |1|0|0|0|1/40|10/10|
| MiniLM alone, existing thresholds |5|0|0|0|5/40|10/10|
| Earlier preview.resolve |3|0|0|1|4/40|10/10|
| dialogue.resolve without MiniLM |1|0|0|1|2/40|10/10|
| dialogue.resolve with MiniLM |3|2|4|2|11/40|10/10|

Each category has ten conversations. The raw ranker has no context and its concept coverage differs. Only the last pair isolates enabling MiniLM. Across 50 supported turns the current preview missed 32 and answered two with the wrong topic. Of five correct follow-up openers only two conversations finished correctly. One of these was a topic switch. No latency comparison.

Synthetic stress cases authored by the same assistant after freezing the methods, before scoring. No normalized literal overlap found with root Python files, verification TSVs or the original sealed JSON. Paraphrases may overlap. Labels lack independent review. Small sample, no population estimate. This set is now regression-only. Keep the original T2b verdict. Compare any future multilingual approach on fresh cases with independent labels and unsupported near-misses.

Run from the project root with PYTHONPATH=. .venv/bin/python -B 03_verification/language_probe.py
See language_results.json for errors by 1-based conversation and turn, expected topic, actual topic or action and URL. Counts of misses and wrong answers are per turn. Category scores are per conversation.

Frozen SHA256 of shasum -a 256 03_verification/language_probe.py *.py output
93a1546518dce086597ee7bdea1d36b21f0a1144819f91259349b62c8d98aa13
Fixture SHA256
051263e3f674bb2c56d9d632e03c56bdaad09d747a44d372ce4e70fcd27d1a59
