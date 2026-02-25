---
name: linkedin-poster
description: |
  Generate and post LinkedIn content from rough ideas. Reads the user's post idea
  from a Needs_Action file, writes a professional LinkedIn post, then publishes it
  via the posting script. Use when processing linkedin_post action items.
user_invocable: true
---

# LinkedIn Poster Skill

Generate a professional LinkedIn post from a user's rough idea and publish it.

## Workflow

1. **Read** the action file from `Vault/Needs_Action/LINKEDIN_*.md`
2. **Extract** the user's idea from the "User's Idea" section
3. **Generate** a polished LinkedIn post:
   - First person, authentic voice
   - Concise but impactful (150-300 words)
   - Natural paragraphs, not bullet-heavy
   - Include 3-5 relevant hashtags at the end
   - Sound like a real person sharing genuine experience
4. **Post** via the script:
   ```bash
   .venv/bin/python scripts/post_to_linkedin.py \
     --content "<generated_post>" \
     --screenshot-dir Vault/Screenshots
   ```
5. **Check** script output (JSON on stdout):
   - `"status": "posted"` — success, screenshot saved
   - `"status": "dry_run"` — DRY_RUN mode, content logged but not posted
   - `"status": "error"` — something went wrong, check `error` field
6. **Update** action file: set `status: completed`, add generated post to body
7. **Move** action file to `Vault/Done/`
8. **Update** `Vault/Dashboard.md` with posting activity
9. **Log** to `Vault/Logs/`

## Post Style Guidelines

- Write as if you're the user sharing their own experience
- Open with a hook or personal insight
- Keep paragraphs short (2-3 sentences max)
- End with a call to action or reflection
- Hashtags go on the last line, separated by spaces
- Do NOT use phrases like "I'm excited to announce" or "Thrilled to share" — be original

## Script Reference

```
scripts/post_to_linkedin.py

Options:
  --content TEXT          Post content to publish
  --screenshot-dir DIR    Where to save screenshot proof (default: Vault/Screenshots)
  --dry-run               Log without posting
  --login                 Open browser for manual login (one-time setup)
```

## DRY_RUN Behavior

When `DRY_RUN=true` in `.env`, the script saves what would be posted to a text file
in Screenshots/ and returns `"status": "dry_run"`. The action should still be marked
as completed and moved to Done — the dry run itself is a successful processing.

## Error Handling

- Exit code 2 (session expired): Log error, do NOT retry — user must run `--login`
- Exit code 3 (captcha/challenge): Log error, do NOT retry — user must run `--login`
- Exit code 1 (general error): Log error, the orchestrator may retry

## Important

- Always read `Company_Handbook.md` first
- The posting script reads credentials from `.env` (never hardcode them)
- Screenshots are saved as proof of posting
- Log every action to `Vault/Logs/`
