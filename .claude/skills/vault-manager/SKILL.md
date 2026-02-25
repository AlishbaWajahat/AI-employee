---
name: vault-manager
description: |
  Manage the AI Employee's Obsidian vault. Read and write vault files, update the
  Dashboard, manage folder workflows (Needs_Action -> Done), and maintain the
  knowledge base. Use for any vault read/write operations or status checks.
user_invocable: true
---

# Vault Manager Skill

Manage the AI Employee's Obsidian vault structure, files, and workflows.

## Vault Structure

```
Vault/
├── Dashboard.md          # Real-time status summary (update frequently)
├── Company_Handbook.md   # Rules of engagement (read before acting)
├── Inbox/                # Raw incoming files (copied by watchers)
├── Needs_Action/         # Items requiring processing
├── Plans/                # Action plans created by Claude
├── Pending_Approval/     # Items awaiting human approval
├── Approved/             # Human-approved items ready for execution
├── Rejected/             # Human-rejected items
├── Done/                 # Completed items (archive)
├── Logs/                 # Daily action logs
├── Briefings/            # Generated reports and briefings
└── Drop_Folder/          # Monitored by File System Watcher
```

## Core Operations

### 1. Check Vault Status

Read the current state of all folders and report:
- Count of items in each folder
- Any urgent items in Needs_Action
- Pending approvals waiting for human review

### 2. Update Dashboard

Update `Vault/Dashboard.md` with:
- Current counts for each folder
- System component status
- Recent activity log entries
- Quick stats summary

To update, read the current Dashboard.md, then edit the relevant sections with
current data from scanning the vault folders.

### 3. Move Items Through Workflow

Standard flow: `Needs_Action → Plans → Pending_Approval → Approved → Done`

When moving an item to Done:
1. Update the item's frontmatter `status: completed`
2. Add a completion timestamp
3. Move the file to `Vault/Done/`
4. Update Dashboard.md
5. Log the action to `Vault/Logs/`

### 4. Create Plan Files

When a Needs_Action item requires multi-step processing:

```markdown
# Vault/Plans/PLAN_{description}_{date}.md
---
created: {ISO timestamp}
source: {original Needs_Action file}
status: in_progress
---

## Objective
{What needs to be accomplished}

## Steps
- [ ] Step 1
- [ ] Step 2
- [ ] Step 3 (REQUIRES APPROVAL)

## Notes
{Context and reasoning}
```

### 5. Create Approval Requests

For actions requiring human approval:

```markdown
# Vault/Pending_Approval/APPROVAL_{action}_{date}.md
---
type: approval_request
action: {action type}
source: {original file}
created: {ISO timestamp}
status: pending
---

## Action Details
{What will happen if approved}

## To Approve
Move this file to the `/Approved` folder.

## To Reject
Move this file to the `/Rejected` folder.
```

### 6. Generate Logs

Append to `Vault/Logs/{YYYY-MM-DD}.log`:
```
[{ISO timestamp}] [{component}] {ACTION_TYPE}: {details}
```

## Dashboard Update Template

When updating Dashboard.md, scan the vault folders and update:

```markdown
## Quick Stats
- **Inbox items:** {count files in Inbox/}
- **Needs Action:** {count files in Needs_Action/}
- **Pending Approval:** {count files in Pending_Approval/}
- **Completed Today:** {count files moved to Done/ today}
- **Total Completed:** {count all files in Done/}
```

## Important

- Always read `Company_Handbook.md` before performing actions
- Log every operation to the daily log file
- Update Dashboard.md after any state change
- Never delete files — move them through the workflow to Done/
- Exclude `.gitkeep` files from counts and processing
