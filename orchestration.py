"""Local evidence store. The browser only reads derived, non-sensitive status."""

import hashlib
import json
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STORE = ROOT / ".ops"
CARRY = 0.040867516
CAP = 50
TASKS = {
    "OPS": (
        "Orchestration",
        "Run checks, verify independently and sign off the same revision.",
    ),
    "T2a": (
        "Evidence & baseline",
        "Map the published facts and freeze independent conversations before tuning.",
    ),
    "T2b": ("Conversation quality", "Measure paraphrases, follow-ups and uncertainty."),
    "T3": ("Inbox protection", "Stress the organizer group with mixed traffic."),
    "T4": ("Private documents", "Read screenshots and PDFs with safe recovery."),
    "T5": ("Panel rehearsal", "Exercise both sides of the conversation offline."),
    "T6": (
        "Live trial",
        "Requires permission, account eligibility and tested delivery.",
    ),
}
FILES = {
    "OPS": (
        "orchestration.py",
        "ops.py",
        "test_ops.py",
        "ops.html",
        "ops.css",
        "ops.js",
        "server.py",
        "index.html",
        "style.css",
        "03_verification/check_ops.py",
    ),
    "T2a": (
        "baseline.py",
        "test_baseline.py",
        "faq.py",
        "rounds.py",
        "preview.py",
        "routing.py",
        "semantic.py",
        "matching.py",
        "moderation.py",
        "directory.py",
        "directory.json",
        "approvals.py",
        "server.py",
        "03_verification/independent.tsv",
        "03_verification/holdout.tsv",
        "03_verification/evidence.json",
        ".ops/sealed.json",
    ),
}
NEXT = {
    "Ready": "Start the next assignment",
    "Running": "Waiting for local checks",
    "Needs review": "Run the independent verifier",
    "Needs signoff": "Inspect the evidence and sign off",
    "Blocked": "Inspect the failed check before retrying",
    "Changed": "Repeat checks for the new revision",
    "Verified": "Checks, independent review and signoff agree",
    "Waiting": "Complete the previous checkpoint first",
    "Planned": "Define checks before implementation",
}


def revision(task):
    h = hashlib.sha256()
    for name in FILES.get(task, ()):
        path = ROOT / name
        if not path.is_file() or path.is_symlink():
            return ""
        h.update(name.encode())
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


@contextmanager
def database():
    STORE.mkdir(mode=0o700, exist_ok=True)
    with closing(sqlite3.connect(STORE / "control.sqlite", timeout=5)) as db, db:
        db.row_factory = sqlite3.Row
        db.executescript("""
        CREATE TABLE IF NOT EXISTS runs(
          id INTEGER PRIMARY KEY, task TEXT, revision TEXT, started INTEGER,
          checks TEXT, review TEXT, approved INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS jobs(
          id INTEGER PRIMARY KEY, task TEXT, label TEXT, model TEXT, skill TEXT,
          started INTEGER, state TEXT, cost REAL);
        """)
        yield db


def phase(run, current, required):
    if not run:
        return "Ready" if required else "Planned"
    if not current or current != run["revision"]:
        return "Changed"
    if run["checks"] is None:
        return "Running" if time.time() - run["started"] < 600 else "Blocked"
    checks = json.loads(run["checks"])
    if (
        not required
        or set(checks) != set(required)
        or any(v is not True for v in checks.values())
    ):
        return "Blocked"
    if not run["review"]:
        return "Needs review"
    review = json.loads(run["review"])
    if (
        review.get("role") != "review-project"
        or review.get("reviewer") != "Oppi verifier"
        or review.get("run") != run["id"]
        or review.get("revision") != current
        or review.get("verdict") != "pass"
        or review.get("replay") is not True
    ):
        return "Blocked"
    return "Verified" if run["approved"] else "Needs signoff"


CHECKS = {
    "OPS": {
        "Gate tests": ("-m", "unittest", "test_ops"),
        "Browser script": ("node", "--check", "ops.js"),
        "Workflow links": ("-I", "_tools/links.py"),
    },
    "T2a": {
        "Evidence inventory": ("baseline.py", "check"),
        "Evaluation fixtures": ("-m", "unittest", "test_baseline"),
        "Conversation regressions": (
            "-m",
            "unittest",
            "test_routing",
            "test_rounds",
            "test_group_flow",
        ),
    },
}


def latest(db, task):
    return db.execute(
        "SELECT * FROM runs WHERE task=? ORDER BY id DESC LIMIT 1", (task,)
    ).fetchone()


def dashboard():
    with database() as db:
        tasks = []
        ready = True
        for task, (title, summary) in TASKS.items():
            row = latest(db, task)
            current = revision(task)
            state = phase(row, current, CHECKS.get(task)) if ready else "Waiting"
            ready = state == "Verified"
            results = json.loads(row["checks"] or "{}") if row else {}
            review = json.loads(row["review"] or "{}") if row else {}
            tasks.append(
                {
                    "id": task,
                    "title": title,
                    "summary": summary,
                    "state": state,
                    "revision": current[:10],
                    "run": row["id"] if row else None,
                    "next": NEXT[state],
                    "review": review.get("reason", ""),
                    "checks": [
                        {"title": k, "ok": results.get(k)} for k in CHECKS.get(task, {})
                    ],
                }
            )
        jobs = [dict(r) for r in db.execute("SELECT * FROM jobs ORDER BY id DESC")]
    for job in jobs:
        if job["state"] == "Running" and time.time() - job["started"] > 180:
            job["state"] = "Interrupted"
    return {
        "tasks": tasks,
        "jobs": jobs[:30],
        "cap": CAP,
        "active": sum(j["state"] == "Running" for j in jobs),
        "unknown": 1 + sum(j["cost"] is None and j["state"] != "Running" for j in jobs),
        "cost": CARRY + sum(j["cost"] or 0 for j in jobs),
    }
