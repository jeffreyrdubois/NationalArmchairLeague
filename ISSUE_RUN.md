# Issue run instructions

Read once at the start. Do not re-read mid-run. On an issue run, do not read all of `AGENTS.md` unless this file points there.

**One** issue per run. No second PR.

**Merge rule.** When the issue lacks `NeedsJeffrey` and the PR matches scope, **you** squash-merge in the **same run** after CI `check` is green.

**NeedsJeffrey (rare).** Apply only before merge when: ambiguous product intent, missing credential, infra outside this repo, or after **two** CI fix-up pushes. Open the PR first, then label.

Every comment must end with `<!-- nal-cursor -->` on its own line.

**Started** (before other work):

1. `Cursor: Looking into this` with sentinel.
2. `gh api -X POST repos/jeffreyrdubois/NationalArmchairLeague/issues/<n>/labels -f "labels[]=IssueRunInProgress"`

Remove `IssueRunInProgress` on exit.

**Watchdog (`watchdog_retry: true`).** Do not duplicate Started. Continue existing `cursor/issue-<n>-*` or open PR.

**Follow-ups.** Status-only replies without file edits. Green + in scope → merge. Max two fix-up pushes.

**Read budget (first run).** Only paths the issue names (`app/…`, `tests/…`, templates, `MANUAL.md` section if docs).

**Local gate** (before push):

```
pip install -r requirements.txt
python -c "from app.main import app"
python tests/test_pick_editing.py
```

Run additional tests from [`.github/workflows/ci.yml`](.github/workflows/ci.yml) when you touch those areas; full CI is authoritative on the PR.

**Work.** Branch `cursor/issue-<n>-<slug>`. One behavior per issue.

**CI.** Prefer `subscribe_github_ci`. `gh pr create` / `gh pr merge --squash` when needed.

**Close out.** Remove `IssueRunInProgress`. Footer with sentinel:

    issue: #<n> | PR: <url|none> | merged: yes/no | NeedsJeffrey: yes/no