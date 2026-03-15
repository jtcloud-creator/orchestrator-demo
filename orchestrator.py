#!/usr/bin/env python3
import os
import time
import json
import logging
from pathlib import Path
from typing import Dict, List

import requests
from github import Github

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("orchestrator")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
REPO_NAME = os.getenv("ORCHESTRATOR_GIT_REPO")  # e.g., owner/repo
STATE_FILE = Path("/var/orchestrator/state.json")
WORKER_URLS = {
    # worker_name: url
    "worker1": os.getenv("WORKER1_URL", "http://localhost:8001/task"),
    "worker2": os.getenv("WORKER2_URL", "http://localhost:8002/task"),
    "worker3": os.getenv("WORKER3_URL", "http://localhost:8003/task"),
}

# Load or init state
try:
    STATE = json.loads(STATE_FILE.read_text())
except Exception:
    STATE = {"assigned": {}, "pending": []}

def save_state():
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(STATE, indent=2))

# GitHub client
gh = Github(GITHUB_TOKEN)
repo = gh.get_repo(REPO_NAME)

def get_pending_issues() -> List[Dict]:
    pending = []
    for issue in repo.get_issues(state="open"):
        labels = [lbl.name for lbl in issue.labels]
        if "status: pending" in labels:
            pending.append({"id": issue.number, "issue": issue, "labels": labels})
    return pending


def dispatch_issue(issue_info):
    issue = issue_info["issue"]
    # Simple round‑robin assignment
    worker = next((n for n in WORKER_URLS if n not in STATE["assigned"]))
    if not worker:
        log.info("No free worker, skipping issue %s", issue.number)
        return

    payload = {
        "issue_id": issue.number,
        "title": issue.title,
        "body": issue.body,
        "labels": issue_info["labels"],
    }
    try:
        r = requests.post(WORKER_URLS[worker], json=payload, timeout=10)
        r.raise_for_status()
    except Exception as e:
        log.error("Failed to dispatch to %s: %s", worker, e)
        return

    # Update state
    STATE["assigned"][issue.number] = worker
    issue.edit(state="closed", labels=[l for l in issue_info["labels"] if l != "status: pending"],)
    issue.create_comment(f"🔄 Assigned to {worker}")
    log.info("Issue %s assigned to %s", issue.number, worker)
    save_state()


def main():
    while True:
        pending = get_pending_issues()
        for pi in pending:
            dispatch_issue(pi)
        time.sleep(30)  # 30‑second polling loop

if __name__ == "__main__":
    main()
