"""Operator-only CLI. No HTTP route starts a worker or approves a run."""

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import orchestration as flow


def worker_result(output, skill):
    expanded = False
    answers = []
    cost = 0.0
    for line in output.splitlines():
        if not line.startswith("{"):
            continue
        item = json.loads(line)
        if item.get("type") != "message_end":
            continue
        message = item["message"]
        if message["role"] == "user":
            expanded = f'<skill name="{skill}"' in str(message["content"])
        if message["role"] != "assistant":
            continue
        charge = message.get("usage", {}).get("cost", {}).get("total")
        if (
            not isinstance(charge, (float, int))
            or not math.isfinite(charge)
            or charge < 0
        ):
            cost = None
        elif cost is not None:
            cost += charge
        if message.get("stopReason") != "stop":
            return None, cost
        answers.extend(
            c["text"].strip() for c in message["content"] if c["type"] == "text"
        )
    if not expanded or len(answers) != 1 or not answers[0] or "<|tool" in answers[0]:
        return None, cost
    return answers[0].removeprefix("```json").removesuffix("```").strip(), cost


def delegate(task, label, skill, assignment, validate, model="gemma-4-31b-it"):
    if skill not in ("execute-task", "review-project", "plan-project"):
        raise ValueError("Choose a supported skill")
    if flow.dashboard()["cost"] >= flow.CAP - 1:
        raise RuntimeError("Stop and reconcile the remaining project budget.")
    with flow.database() as db:
        job = db.execute(
            "INSERT INTO jobs(task,label,model,skill,started,state) VALUES(?,?,?,?,?,?)",
            (task, label, model, skill, int(time.time()), "Running"),
        ).lastrowid
    cost = None
    state = "Rejected"
    try:
        path = Path.home() / ".agents" / "skills" / skill / "SKILL.md"
        args = [
            "oppi",
            "--model",
            "adaption/" + model,
            "--no-tools",
            "--no-context-files",
            "--no-mcp",
            "--no-skills",
            "--skill",
            str(path),
            "--no-session",
            "--no-prompt-templates",
            "--mode",
            "json",
            "--system-prompt",
            "Bounded text assignment. Use the supplied skill on the supplied synthetic brief only. No tools, file access or delegation. Output only the requested JSON. Local coordinator handles execution.",
            "-p",
            "/skill:" + skill + " " + assignment,
        ]
        with tempfile.TemporaryDirectory(prefix="relay-") as tmp:
            try:
                result = subprocess.run(
                    args,
                    cwd=tmp,
                    capture_output=True,
                    text=True,
                    timeout=100,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                state = "Interrupted"
                raise RuntimeError("Oppi timed out after 100s, usage unknown") from None
        answer, cost = worker_result(result.stdout, skill)
        if result.returncode or not answer:
            raise RuntimeError("No usable response with the required skill")
        data = json.loads(answer)
        if not validate(data):
            raise ValueError("Worker output did not satisfy its assignment")
        state = "Returned"
        return data
    finally:
        with flow.database() as db:
            db.execute("UPDATE jobs SET state=?,cost=? WHERE id=?", (state, cost, job))


def execute(args):
    cmd = list(args) if args[0] == "node" else [sys.executable, *args]
    try:
        result = subprocess.run(cmd, cwd=flow.ROOT, timeout=120, check=False)
    except subprocess.TimeoutExpired:
        print("Check timed out after 120 seconds", file=sys.stderr)
        return False
    return result.returncode == 0


def check(task):
    revision = flow.revision(task)
    if not revision:
        raise ValueError("Missing checkpoint inputs")
    with flow.database() as db:
        run = db.execute(
            "INSERT INTO runs(task,revision,started) VALUES(?,?,?)",
            (task, revision, int(time.time())),
        ).lastrowid
    results = {}
    for title, args in flow.CHECKS[task].items():
        results[title] = execute(args)
        if not results[title]:
            break
    with flow.database() as db:
        db.execute("UPDATE runs SET checks=? WHERE id=?", (json.dumps(results), run))
    print("Run", run, revision[:10], results)
    if not all(results.values()) or flow.revision(task) != revision:
        raise SystemExit(1)


def valid_report(data):
    return (
        isinstance(data, dict)
        and data.get("verdict") in ("pass", "fail")
        and isinstance(data.get("reason"), str)
        and 10 <= len(data["reason"].strip()) <= 350
    )


def archive_brief(data):
    summary = data["summary"]
    mapping = {row["topic"]: row["section"] for row in data["facts"] if row["urls"]}
    if (
        summary["edition"] != "4.0 archive for 5.0 preview"
        or summary["confirmed_5_0_facts"] != 0
        or len(mapping) != 17
    ):
        raise ValueError("Expected 17 archived topics and zero live claims")
    return (
        "Evaluate an archival inventory before tuning. The product is a historical demonstration. "
        "Only HackNiche 4.0 supplies facts. Require 17 distinct cited 4.0 topics, documented gaps, "
        "and ZERO confirmed HackNiche 5.0 facts. The future edition has no approved data. "
        "Require 60 known route decisions measured with the unchanged router, and separately 60 "
        "unscored synthetic conversations. The independent local replay matched. "
        "Evaluate data separation and coverage, not answer accuracy. Evidence: "
        + json.dumps(
            {"summary": summary, "4.0_sections": mapping, "gaps": data["gaps"]}
        )
    )


def review(task, run):
    replay = (
        ("03_verification/check_ops.py",)
        if task == "OPS"
        else ("baseline.py", "replay")
    )
    if not execute(replay):
        report = {
            "verdict": "fail",
            "reason": "Independent local replay failed.",
            "replay": False,
        }
    else:
        if task == "OPS":
            coverage = "Independent localhost test exercised stage detail navigation, failed refresh recovery, keyboard and 320 px reflow. Unit checks exercised rejection of stale or missing checks, missing signoff, invalid worker responses and forged reviews. Assess gate decision logic only. The trusted CLI stores reviewer identity, evidence and revision, and operator signs off separately. Code excerpt: "
            source = (flow.ROOT / "orchestration.py").read_text()
            coverage += source[source.index("def phase(") : source.index("CHECKS =")]
        else:
            coverage = archive_brief(
                json.loads((flow.ROOT / "03_verification/evidence.json").read_text())
            )
        prompt = (
            "Independent review. Evaluate only the stated scope using supplied evidence. "
            "Do not claim to run tools. Reject a material contradiction with a concrete counterexample. "
            'Return just one JSON object {"verdict":"pass" or "fail","reason":"one specific sentence under 220 characters"}. '
            + coverage
        )
        report = delegate(
            task, "Independent review", "review-project", prompt, valid_report
        )
        report["replay"] = True
    report.update(
        run=run["id"],
        revision=run["revision"],
        role="review-project",
        reviewer="Oppi verifier",
    )
    with flow.database() as db:
        db.execute(
            "UPDATE runs SET review=? WHERE id=? AND review IS NULL",
            (json.dumps(report), run["id"]),
        )
    print(report["verdict"], report["reason"])
    if report["verdict"] != "pass":
        raise SystemExit(1)


def signoff(task, run):
    path = flow.STORE / f"{task}-{run['id']}.zip"
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as z:
        for name in flow.FILES[task]:
            z.write(flow.ROOT / name, name)
    with flow.database() as db:
        db.execute("BEGIN IMMEDIATE")
        if (
            flow.latest(db, task)["id"] != run["id"]
            or flow.revision(task) != run["revision"]
        ):
            raise ValueError("Run changed during signoff")
        db.execute("UPDATE runs SET approved=1 WHERE id=?", (run["id"],))
    print("Verified", task, "snapshot", path.name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["status", "check", "review", "signoff"])
    parser.add_argument("task", nargs="?", choices=flow.CHECKS)
    parser.add_argument("run", nargs="?", type=int)
    args = parser.parse_args()
    tasks = flow.dashboard()["tasks"]
    if args.action == "status":
        for item in tasks:
            print(item["id"], item["state"], item["run"], item["next"])
        return
    if not args.task:
        parser.error("Choose a checkpoint")
    item = next(t for t in tasks if t["id"] == args.task)
    if args.action == "check" and item["state"] not in {"Waiting", "Running"}:
        return check(args.task)
    with flow.database() as db:
        run = flow.latest(db, args.task)
    if not run or args.run != run["id"] or item["run"] != args.run:
        parser.error("Use the latest run number from status")
    if args.action == "review" and item["state"] == "Needs review":
        return review(args.task, run)
    if args.action == "signoff" and item["state"] == "Needs signoff":
        return signoff(args.task, run)
    parser.error(item["next"])


if __name__ == "__main__":
    os.umask(0o077)
    main()
