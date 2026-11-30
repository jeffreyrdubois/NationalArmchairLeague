#!/usr/bin/env python3
"""Re-trigger Cursor once when an issue run stalled without a PR (app repos)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

REPO = os.environ.get("GITHUB_REPOSITORY", "jeffreyrdubois/NationalArmchairLeague")
OWNER, NAME = REPO.split("/", 1)
ISSUE_BRANCH_PREFIX = os.environ.get("ISSUE_BRANCH_PREFIX", "cursor/issue-")
SENTINELS = tuple(
    s.strip()
    for s in os.environ.get("ISSUE_RUN_SENTINELS", "<!-- nal-cursor -->").split("|")
    if s.strip()
)

LABEL_IN_PROGRESS = "IssueRunInProgress"
LABEL_WATCHDOG_FIRED = "IssueRunWatchdogFired"

CLOSE_OUT_RE = re.compile(r"issue:\s*#(?P<num>\d+)\s*\|\s*PR:", re.IGNORECASE)
STARTED_RE = re.compile(r"Cursor:\s*Looking into this", re.IGNORECASE)


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


STALL_MINUTES = env_int("ISSUE_RUN_STALL_MINUTES", 45)
IN_PROGRESS_GRACE_MINUTES = env_int("ISSUE_RUN_IN_PROGRESS_GRACE_MINUTES", 120)
WATCHDOG_COOLDOWN_HOURS = env_int("ISSUE_RUN_WATCHDOG_COOLDOWN_HOURS", 24)
DRY_RUN = os.environ.get("DRY_RUN", "").strip().lower() in ("1", "true", "yes")


def run_gh(args: list[str]) -> str:
    result = subprocess.run(["gh", *args], check=True, capture_output=True, text=True)
    return result.stdout


def parse_github_ts(iso: str) -> datetime:
    if iso.endswith("Z"):
        iso = iso[:-1] + "+00:00"
    return datetime.fromisoformat(iso).astimezone(timezone.utc)


def minutes_since(ts: datetime) -> float:
    return (datetime.now(timezone.utc) - ts).total_seconds() / 60.0


def has_sentinel(body: str) -> bool:
    return any(marker in body for marker in SENTINELS)


def ensure_labels() -> None:
    specs = [
        (LABEL_IN_PROGRESS, "1d76db", "Cursor issue run in progress"),
        (LABEL_WATCHDOG_FIRED, "fbca04", "Watchdog already nudged this issue once"),
        ("NeedsJeffrey", "b60205", "Blocked on Jeffrey before merge"),
    ]
    for label_name, color, description in specs:
        try:
            run_gh(
                [
                    "api",
                    "-X",
                    "POST",
                    f"repos/{REPO}/labels",
                    "-f",
                    f"name={label_name}",
                    "-f",
                    f"color={color}",
                    "-f",
                    f"description={description}",
                ]
            )
        except subprocess.CalledProcessError:
            pass


def list_open_issue_numbers() -> list[int]:
    out = run_gh(
        ["issue", "list", "--repo", REPO, "--state", "open", "--limit", "100", "--json", "number"]
    )
    return [int(row["number"]) for row in json.loads(out or "[]")]


def issue_comments(issue_number: int) -> list[dict[str, Any]]:
    out = run_gh(["api", f"repos/{REPO}/issues/{issue_number}/comments", "--paginate"])
    return json.loads(out or "[]")


def issue_labels(issue_number: int) -> list[str]:
    out = run_gh(["api", f"repos/{REPO}/issues/{issue_number}", "--jq", ".labels[].name"])
    return [line.strip() for line in out.splitlines() if line.strip()]


def has_open_pr(issue_number: int) -> bool:
    query = (
        "query($owner: String!, $name: String!, $n: Int!) {"
        " repository(owner: $owner, name: $name) {"
        " issue(number: $n) { linkedPullRequests(states: OPEN, first: 1) { totalCount } }"
        " } }"
    )
    try:
        out = run_gh(
            [
                "api",
                "graphql",
                "-f",
                f"query={query}",
                "-f",
                f"owner={OWNER}",
                "-f",
                f"name={NAME}",
                "-F",
                f"n={issue_number}",
            ]
        )
        count = (
            json.loads(out)
            .get("data", {})
            .get("repository", {})
            .get("issue", {})
            .get("linkedPullRequests", {})
            .get("totalCount", 0)
        )
        return int(count) > 0
    except (subprocess.CalledProcessError, json.JSONDecodeError, TypeError, KeyError):
        return False


def has_issue_branch(issue_number: int) -> bool:
    prefix = f"{ISSUE_BRANCH_PREFIX}{issue_number}-"
    try:
        out = run_gh(
            ["api", f"repos/{REPO}/git/matching-refs/heads/{prefix}", "--jq", "length"]
        )
        return int(out.strip() or "0") > 0
    except subprocess.CalledProcessError:
        return False


def triage_timestamps(comments: list[dict[str, Any]]) -> dict[str, datetime | None]:
    started: datetime | None = None
    close_out: datetime | None = None
    for comment in comments:
        body = comment.get("body") or ""
        if not has_sentinel(body):
            continue
        created = comment.get("created_at")
        if not created:
            continue
        ts = parse_github_ts(created)
        if CLOSE_OUT_RE.search(body):
            if close_out is None or ts > close_out:
                close_out = ts
        if STARTED_RE.search(body):
            if started is None or ts > started:
                started = ts
    return {"started": started, "close_out": close_out}


def last_watchdog_comment_at(comments: list[dict[str, Any]]) -> datetime | None:
    best: datetime | None = None
    for comment in comments:
        if "watchdog_retry" not in (comment.get("body") or ""):
            continue
        created = comment.get("created_at")
        if not created:
            continue
        ts = parse_github_ts(created)
        if best is None or ts > best:
            best = ts
    return best


def post_webhook(context: str) -> None:
    url = os.environ.get("WEBHOOK_URL", "").strip()
    secret = os.environ.get("WEBHOOK_SECRET", os.environ.get("WEBHOOK_API_KEY", "")).strip()
    if not url or not secret:
        raise SystemExit("Missing CURSOR_ISSUE_WEBHOOK_URL or CURSOR_ISSUE_WEBHOOK_API_KEY")
    request = urllib.request.Request(
        url,
        data=json.dumps({"context": context}).encode(),
        headers={"content-type": "application/json", "authorization": f"Bearer {secret}"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        print(response.status, response.read().decode()[:300])


def process_issue(issue_number: int) -> None:
    meta = json.loads(run_gh(["api", f"repos/{REPO}/issues/{issue_number}"]))
    title = meta.get("title") or ""
    url = meta.get("html_url") or ""
    labels = issue_labels(issue_number)
    comments = issue_comments(issue_number)
    triage = triage_timestamps(comments)

    if triage["close_out"] is not None:
        print(f"#{issue_number}: skip (close-out)")
        return
    if triage["started"] is None:
        print(f"#{issue_number}: skip (no started comment)")
        return

    if LABEL_WATCHDOG_FIRED in labels:
        last = last_watchdog_comment_at(comments)
        if last and (datetime.now(timezone.utc) - last).total_seconds() / 3600.0 < WATCHDOG_COOLDOWN_HOURS:
            print(f"#{issue_number}: skip (watchdog cooldown)")
            return

    if has_open_pr(issue_number) or has_issue_branch(issue_number):
        print(f"#{issue_number}: skip (PR or branch exists)")
        return

    age = minutes_since(triage["started"])
    limit = IN_PROGRESS_GRACE_MINUTES if LABEL_IN_PROGRESS in labels else STALL_MINUTES
    if age < limit:
        print(f"#{issue_number}: skip ({age:.0f}m < {limit}m)")
        return

    context = "\n".join(
        [
            "event: issue_watchdog",
            "action: stalled_retry",
            "watchdog_retry: true",
            f"issue: {issue_number}",
            f"title: {title}",
            f"url: {url}",
            "",
            "Earlier run posted started but no PR/branch. Read ISSUE_RUN.md.",
            "Do not open a second PR if one exists.",
        ]
    )
    sentinel = SENTINELS[0] if SENTINELS else ""
    body = (
        "Issue-run watchdog: re-triggering Cursor once.\n\n`watchdog_retry: true`\n\n" f"{sentinel}"
    )
    if DRY_RUN:
        print(f"DRY_RUN #{issue_number}")
        return
    post_webhook(context)
    run_gh(
        [
            "api",
            "-X",
            "POST",
            f"repos/{REPO}/issues/{issue_number}/comments",
            "-f",
            f"body={body}",
        ]
    )
    run_gh(
        [
            "api",
            "-X",
            "POST",
            f"repos/{REPO}/issues/{issue_number}/labels",
            "-f",
            f"labels[]={LABEL_WATCHDOG_FIRED}",
        ]
    )


def main() -> None:
    ensure_labels()
    for number in list_open_issue_numbers():
        try:
            process_issue(number)
        except (subprocess.CalledProcessError, urllib.error.URLError) as err:
            print(f"#{number}: {err}", file=sys.stderr)


if __name__ == "__main__":
    main()