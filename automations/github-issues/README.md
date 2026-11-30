# GitHub issue automation (Cursor)

## One-time setup in Cursor

1. Create a Cursor automation **NationalArmchairLeague GitHub issues** with repo `github.com/jeffreyrdubois/NationalArmchairLeague` (use the **NationalArmchairLeague** Cloud Agent environment).
2. **Trigger:** Webhook only. Paste [`prompt.md`](./prompt.md).
3. **Tools:** Pull request creation only (no separate “comment on issue” tool — same as JDN).
4. **Cloud Agent environment:** `gh auth status` in issue runs must show **jeffreyrdubois**, not `cursor`. Configure the **NationalArmchairLeague** environment like JDN (user GitHub or `GH_TOKEN` PAT). See JDuBoisNet `docs/cursor-issue-automation-app-repos.md` § GitHub CLI auth.
5. Save, then copy the webhook URL and API key into GitHub secrets (below).

## GitHub repository secrets

| Secret | Value |
| --- | --- |
| `CURSOR_ISSUE_WEBHOOK_URL` | Webhook URL from the automation |
| `CURSOR_ISSUE_WEBHOOK_API_KEY` | Key starting with `crsr_` only (no `Bearer`, no trailing newline) |

Workflow: `.github/workflows/cursor-issue-webhook.yml` → Cursor → issue comments + PR + squash merge.

Disable any legacy Grok issue webhook so events are not duplicated.

**Troubleshooting:** Webhook `200` but no Started comment → environment `gh` auth (not automation tools).