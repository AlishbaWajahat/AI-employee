# AI Employee Project

Personal AI Employee - an autonomous Digital FTE powered by Claude Code and Obsidian.

## Project Structure

```
AI-employee/
├── CLAUDE.md                 # This file - project context for Claude Code
├── Vault/                    # Obsidian vault (knowledge base + dashboard)
│   ├── Dashboard.md          # Real-time system status
│   ├── Company_Handbook.md   # Rules of engagement
│   ├── Inbox/                # Raw incoming files
│   ├── Needs_Action/         # Items requiring processing
│   ├── Plans/                # Action plans
│   ├── Pending_Approval/     # Awaiting human approval
│   ├── Approved/             # Approved items
│   ├── Rejected/             # Rejected items
│   ├── Done/                 # Completed items
│   ├── Logs/                 # Daily action logs
│   ├── Briefings/            # Reports and briefings
│   ├── Drop_Folder/          # Monitored by File System Watcher
│   ├── Post_This/            # Drop .md files here to post on LinkedIn
│   └── Screenshots/          # Screenshot proof of social media posts
├── watchers/                 # Python watcher scripts
│   ├── base_watcher.py       # Abstract base class for watchers
│   ├── filesystem_watcher.py # File System Watcher (monitors Drop_Folder + Post_This)
│   └── orchestrator.py       # Orchestrator (auto-triggers Claude Code for pending items)
├── scripts/                  # Standalone automation scripts
│   └── post_to_linkedin.py   # Playwright-based LinkedIn poster
├── .claude/skills/           # Claude Code Agent Skills
│   ├── process-inbox/        # Triage and process Needs_Action items
│   ├── vault-manager/        # Manage vault structure and workflows
│   ├── linkedin-poster/      # Generate and post LinkedIn content
│   └── browsing-with-playwright/ # Browser automation
├── ecosystem.config.cjs      # PM2 process manager config
└── pyproject.toml            # Python project config (uv)
```

## Key Workflows

1. **File Drop → Processing:** Drop file in `Vault/Drop_Folder/` → Watcher creates action in `Needs_Action/` → Orchestrator detects pending item → invokes Claude Code CLI → Claude processes → moves to `Done/`
2. **LinkedIn Post:** Drop `.md` with rough idea in `Vault/Post_This/` → Watcher creates `linkedin_post` action → Orchestrator invokes Claude → Claude generates polished post → posts via Playwright → screenshot proof saved
3. **Approval Flow:** Sensitive actions → `Pending_Approval/` → Human moves to `Approved/` or `Rejected/`
4. **Dashboard Updates:** After any vault change, update `Vault/Dashboard.md`

## Running the System

### With PM2 (recommended)

```bash
# Start all processes
pm2 start ecosystem.config.cjs

# Check status
pm2 status

# View logs
pm2 logs

# Restart all
pm2 restart all

# Stop all
pm2 stop all

# Enable auto-start on boot
pm2 startup
pm2 save
```

### Manual (for development)

```bash
# Terminal 1: File Watcher (monitors Drop_Folder + Post_This)
.venv/bin/python -m watchers.filesystem_watcher

# Terminal 2: Orchestrator (auto-triggers Claude Code for pending items)
.venv/bin/python -m watchers.orchestrator
```

### LinkedIn Setup (one-time)

```bash
# Bootstrap LinkedIn login session (opens browser)
.venv/bin/python scripts/post_to_linkedin.py --login
```

## Rules

- Always read `Vault/Company_Handbook.md` before taking actions
- Never auto-approve sensitive actions (payments, external sends)
- Log all actions to `Vault/Logs/`
- Update `Vault/Dashboard.md` after state changes
