#!/usr/bin/env python3
"""Forward qualifying GitHub issue events to the Cursor automation webhook."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

RESUME_PHRASES = (
    "resume",
    "continue",
    "migration ran",
    "ran the migration",
    "fix the ci",
    "fix ci",
    "ci failed",
    "conflicts",
    "conflict",
    "please fix",
    "update applied",
)

STATUS_EXACT = {
    "any update",
    "any updates",
    "is ci green",
    "is the ci green",
    "ci green",
    "is ci red",
    "is the ci red",
    "ci status",
    "whats the status",
    "what is the status",
    "how is it going",
    "any progress",
    "still working",
    "status",
    "status check",
    "checking in",
}

STATUS_CONTAINS = (
    "any update",
    "any updates",
    "is ci green",
    "is the ci green",
    "ci status",
    "whats the status",
    "what is the status",
    "how is it going",
    "any progress",
    "checking in",
    "still working",
)

STATUS_FILLER = {
    "a", "an", "the", "this", "that", "it", "is", "are", "was", "be",
    "i", "we", "you", "me", "my", "our", "your", "do", "does",
    "just", "still", "there", "yet", "on", "for", "to", "of", "and", "or", "so",
    "hi", "hey", "hello", "thanks", "thank", "please",
    "if", "whether", "when", "have", "has", "had",
    "see", "saw", "look", "looking",
    "moment", "today", "now", "quick", "all", "good", "ok", "okay",
    "wondering", "checking", "in", "check",
    "issue", "pr", "ci", "status", "update", "updates",
    "any", "what", "whats", "how", "going", "progress", "working",
    "jeffrey", "grok", "cursor",
    "can", "could", "would", "will", "let", "know", "need", "anything", "else",
    "from", "before", "with", "about", "again",
}

COMMENT_LIMIT = 8000
STATUS_MAX_CHARS = 240
SENTINELS = ("<!-- nal-cursor -->", "<!-- nal-grok -->")


def normalize(text: str) -> str:
    lowered = text.lower().replace("'", "")
    cleaned = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in lowered)
    return " ".join(cleaned.split())


def is_status_only(body_text: str) -> bool:
    normalized = normalize(body_text)
    if not normalized:
        return False
    if normalized in STATUS_EXACT:
        return True
    if len(body_text) > STATUS_MAX_CHARS:
        return False
    if not any(phrase in normalized for phrase in STATUS_CONTAINS):
        return False
    remainder = normalized
    for phrase in sorted(STATUS_CONTAINS, key=len, reverse=True):
        remainder = remainder.replace(phrase, " ")
    words = [word for word in remainder.split() if word not in STATUS_FILLER]
    return not words


def skip_reason(event: dict) -> str | None:
    if event.get("action") != "created" or "comment" not in event:
        return None
    if event.get("issue", {}).get("pull_request"):
        return "Skipped: pull request conversation comment"

    comment = event.get("comment", {})
    if (comment.get("user") or {}).get("type") == "Bot":
        return "Skipped: bot comment"

    body_text = (comment.get("body") or "").strip()
    if any(marker in body_text for marker in SENTINELS):
        return "Skipped: sentinel comment"

    labels = [lbl.get("name", "") for lbl in (event.get("issue") or {}).get("labels", [])]
    lower = body_text.lower()
    has_resume = any(phrase in lower for phrase in RESUME_PHRASES)
    if "NeedsJeffrey" in labels and not has_resume:
        return "Skipped: NeedsJeffrey present and no resume phrase in comment"
    if len(body_text) < 40 and not has_resume:
        return f"Skipped: short comment ({len(body_text)} chars) with no resume phrase"
    if not has_resume and is_status_only(body_text):
        return "Skipped: status-only comment"
    return None


def build_context(event: dict) -> str:
    issue = event.get("issue") or {}
    title = " ".join((issue.get("title") or "").split())
    lines = [
        "event: issue_comment" if "comment" in event else "event: issues",
        f"action: {event.get('action') or ''}",
        f"issue: {issue.get('number')}",
        f"title: {title}",
        f"url: {issue.get('html_url') or ''}",
    ]
    labels = [lbl.get("name", "") for lbl in issue.get("labels", []) if lbl.get("name")]
    if labels:
        lines.append("labels: " + ", ".join(labels))
    comment = event.get("comment")
    if comment:
        author = (comment.get("user") or {}).get("login") or ""
        lines.append(f"comment_author: {author}")
        lines.append(f"comment_url: {comment.get('html_url') or ''}")
        body = comment.get("body") or ""
        if len(body) > COMMENT_LIMIT:
            body = body[:COMMENT_LIMIT] + "\n[comment truncated; read comment_url]"
        lines.append("comment:")
        lines.append(body)
    lines.append("Read ISSUE_RUN.md in the repository, then this issue with gh. No other issue is in scope.")
    return "\n".join(lines)


def main() -> None:
    url = os.environ.get("WEBHOOK_URL", "").strip()
    api_key = os.environ.get("WEBHOOK_API_KEY", "").strip()
    if not url or not api_key:
        print("::error::Missing CURSOR_ISSUE_WEBHOOK_URL or CURSOR_ISSUE_WEBHOOK_API_KEY", file=sys.stderr)
        sys.exit(1)
    if any(ch in api_key for ch in "\n\r"):
        print("::error::CURSOR_ISSUE_WEBHOOK_API_KEY must not contain line breaks", file=sys.stderr)
        sys.exit(1)

    with open(os.environ["GITHUB_EVENT_PATH"], "r", encoding="utf-8") as handle:
        event = json.load(handle)

    reason = skip_reason(event)
    if reason:
        print(reason)
        return

    payload = json.dumps({"context": build_context(event)}).encode()
    request = urllib.request.Request(
        url,
        data=payload,
        headers={
            "content-type": "application/json",
            "authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            print(response.status, response.read().decode()[:300])
    except urllib.error.HTTPError as error:
        print(error.status, error.read().decode()[:1000])
        raise


if __name__ == "__main__":
    main()