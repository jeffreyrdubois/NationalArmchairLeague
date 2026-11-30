# GitHub issue automation (Cursor)

1. Create a Cursor automation **NationalArmchairLeague GitHub issues** with repo `github.com/jeffreyrdubois/NationalArmchairLeague`.
2. Trigger: **Webhook**. Paste [`prompt.md`](./prompt.md).
3. Set GitHub secrets:
   - `CURSOR_ISSUE_WEBHOOK_URL` — webhook URL from Cursor
   - `CURSOR_ISSUE_WEBHOOK_API_KEY` — key starting with `crsr_` only (not `Authorization: Bearer`)

Workflow: `.github/workflows/cursor-issue-webhook.yml` → Cursor → PR + squash merge.

Disable any legacy Grok issue webhook so events are not duplicated.