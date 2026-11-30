# GitHub issue automation (Cursor)

1. Create a Cursor automation **NationalArmchairLeague GitHub issues** with repo `github.com/jeffreyrdubois/NationalArmchairLeague`.
2. Trigger: **Webhook**. Paste [`prompt.md`](./prompt.md).
3. Set GitHub secrets:
   - `CURSOR_ISSUE_WEBHOOK_URL`
   - `CURSOR_ISSUE_WEBHOOK_API_KEY`

Workflow: `.github/workflows/cursor-issue-webhook.yml` → Cursor → PR + squash merge.

Disable any legacy Grok issue webhook so events are not duplicated.