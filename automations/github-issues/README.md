# GitHub issue automation (Cursor)

## One-time setup in Cursor

1. Create a Cursor automation **NationalArmchairLeague GitHub issues** with repo `github.com/jeffreyrdubois/NationalArmchairLeague` (use the **NationalArmchairLeague** Cloud Agent environment).
2. **Trigger:** Webhook only. Paste [`prompt.md`](./prompt.md).
3. **Tools:** Match **JDuBoisNet GitHub issues** — enable **GitHub issue comments** (and labels if offered), not only pull request creation. Issue runs must post on the issue before any PR; the VM `gh` CLI often uses the Cursor app and **cannot** comment (`Resource not accessible by integration`).
4. Save, then copy the webhook URL and API key into GitHub secrets (below).

## GitHub repository secrets

| Secret | Value |
| --- | --- |
| `CURSOR_ISSUE_WEBHOOK_URL` | Webhook URL from the automation |
| `CURSOR_ISSUE_WEBHOOK_API_KEY` | Key starting with `crsr_` only (no `Bearer`, no trailing newline) |

Workflow: `.github/workflows/cursor-issue-webhook.yml` → Cursor → issue comments + PR + squash merge.

Disable any legacy Grok issue webhook so events are not duplicated.

**Troubleshooting:** Webhook `200` but no `Cursor: Looking into this` → [JDN app-repo doc](https://github.com/jeffreyrdubois/JDuBoisNet/blob/main/docs/cursor-issue-automation-app-repos.md) § GitHub issue write access.