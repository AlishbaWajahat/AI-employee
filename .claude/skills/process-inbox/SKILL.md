---
name: process-inbox
description: |
  Process items in the AI Employee's Needs_Action folder. Reads pending action files,
  analyzes their content, determines next steps, and updates the Dashboard. Use when
  there are new items to triage, categorize, or act upon in the vault.
user_invocable: true
---

# Process Inbox Skill

Triage and process items from the AI Employee's `Vault/Needs_Action` folder.

## Workflow

1. **Scan** the `Vault/Needs_Action/` folder for pending `.md` files
2. **Read** each action file and parse its YAML frontmatter
3. **Analyze** the content to determine:
   - Priority level (urgent/high/normal/low)
   - Required actions
   - Whether human approval is needed
4. **Act** based on the item type:
   - `file_drop`: Review file, categorize, suggest next steps
   - `email`: Draft reply, flag for review
   - `task`: Create plan in `/Plans`
5. **Update** the item's status in its frontmatter
6. **Move** completed items to `Vault/Done/`
7. **Update** `Vault/Dashboard.md` with current stats

## Rules (from Company_Handbook.md)

Before processing, read `Vault/Company_Handbook.md` to understand:
- Permission boundaries (what can be auto-approved vs needs human approval)
- Priority classification rules
- File naming conventions
- Communication tone guidelines

## Processing Steps

### For each file in Needs_Action:

```
1. Read the file
2. Check frontmatter for `type`, `priority`, `status`
3. If status is "pending":
   a. Analyze content
   b. Determine required actions
   c. If action needs approval → create file in Vault/Pending_Approval/
   d. If action is within auto-approve bounds → execute and move to Vault/Done/
   e. Update frontmatter status to "processed" or "awaiting_approval"
4. Update Dashboard.md with activity
```

## Updating Dashboard

After processing, update `Vault/Dashboard.md`:
- Update "Pending Actions" section with remaining Needs_Action count
- Add entries to "Recent Activity" table
- Update "Quick Stats" numbers

## Example

Processing a file_drop item:

```markdown
## Recent Activity
| Timestamp           | Action                          | Status    |
| ------------------- | ------------------------------- | --------- |
| 2026-02-23 10:30:00 | Processed file_drop: invoice.pdf | Completed |
```

## Important

- Always read `Company_Handbook.md` first to know the rules
- Never auto-approve actions that require human review per the handbook
- Always log actions to `Vault/Logs/`
- If unsure about an action, create an approval request rather than acting
