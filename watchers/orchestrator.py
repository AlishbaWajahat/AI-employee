"""Orchestrator - Polls Needs_Action and invokes Claude Code to process items.

Bridges the gap between file watchers creating action items and Claude Code
processing them. Polls Vault/Needs_Action/ for .md files with status: pending,
then invokes `claude -p` non-interactively to trigger the process-inbox workflow.

Usage:
    python -m watchers.orchestrator [--vault-path /path/to/Vault] [--interval 10]
"""

import argparse
import json
import logging
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("Orchestrator")

# Timeout for a single Claude CLI invocation (5 minutes)
CLAUDE_TIMEOUT_SECONDS = 300


def parse_frontmatter_field(filepath: Path, field: str) -> str | None:
    """Extract a field from YAML frontmatter without PyYAML.

    Reads lines between the opening and closing '---' markers and looks
    for a '<field>: <value>' line. Returns the value or None.
    """
    try:
        text = filepath.read_text(encoding="utf-8")
    except Exception:
        return None

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None

    for line in lines[1:]:
        if line.strip() == "---":
            break
        if line.strip().startswith(f"{field}:"):
            return line.split(":", 1)[1].strip()
    return None


def find_pending_items(needs_action_dir: Path) -> list[Path]:
    """Return .md files in Needs_Action that have status: pending."""
    pending = []
    for md_file in sorted(needs_action_dir.glob("*.md")):
        if md_file.name.startswith("."):
            continue
        status = parse_frontmatter_field(md_file, "status")
        if status == "pending":
            pending.append(md_file)
    return pending


# Base tools for vault operations
BASE_TOOLS = [
    "Read", "Write", "Edit", "Glob", "Grep",
    "Bash(mv:*)", "Bash(cp:*)", "Bash(ls:*)",
]

# LinkedIn actions also need to run the posting script
LINKEDIN_TOOLS = BASE_TOOLS + ["Bash(.venv/bin/python:*)"]


def _build_default_prompt(relative_path: str) -> str:
    """Prompt for general action items (file_drop, task, etc.)."""
    return (
        f'Process this pending action item: {relative_path}\n\n'
        f'Steps:\n'
        f'1. Read Vault/Company_Handbook.md for the rules of engagement.\n'
        f'2. Read the action file above and its referenced inbox file.\n'
        f'3. Analyse the content and determine the appropriate action.\n'
        f'4. Execute the action (categorise, summarise, create a plan, etc.).\n'
        f'5. Update the action file frontmatter: set status to "completed".\n'
        f'6. Move the action file from Vault/Needs_Action/ to Vault/Done/.\n'
        f'7. Update Vault/Dashboard.md — refresh Pending Actions, Recent '
        f'Activity, and Quick Stats sections by scanning vault folders.\n'
        f'8. Append a completion entry to Vault/Logs/ for today.\n'
    )


def _build_linkedin_prompt(relative_path: str) -> str:
    """Prompt for linkedin_post actions — generate content then post."""
    return (
        f'Process this LinkedIn posting action: {relative_path}\n\n'
        f'Steps:\n'
        f'1. Read Vault/Company_Handbook.md for the rules.\n'
        f'2. Read the action file to get the user\'s rough post idea '
        f'(in the "User\'s Idea" section).\n'
        f'3. Generate a professional, engaging LinkedIn post from that idea:\n'
        f'   - Write in first person, authentic voice\n'
        f'   - Keep it concise but impactful (150-300 words)\n'
        f'   - Include relevant hashtags at the end\n'
        f'   - Make it sound like a real person, not AI-generated\n'
        f'4. Run the posting script with the generated content:\n'
        f'   .venv/bin/python scripts/post_to_linkedin.py '
        f'--content "<your_generated_post>" '
        f'--screenshot-dir Vault/Screenshots\n'
        f'5. Check the script output (JSON). If status is "posted" or '
        f'"dry_run", proceed. If "error", log it and stop.\n'
        f'6. Update the action file frontmatter: set status to "completed", '
        f'add the generated post content to the file body.\n'
        f'7. Move the action file from Vault/Needs_Action/ to Vault/Done/.\n'
        f'8. Update Vault/Dashboard.md — add a LinkedIn posting entry to '
        f'Recent Activity and refresh Quick Stats.\n'
        f'9. Append a completion entry to Vault/Logs/ for today.\n'
    )


def invoke_claude(item_path: Path, project_root: Path, logs_dir: Path) -> bool:
    """Invoke Claude Code CLI to process a single Needs_Action item.

    Detects the action type from frontmatter and uses a type-specific prompt.
    Uses --allowedTools for permissions and --output-format json for parsing.

    Returns True on success, False on failure/timeout.
    """
    relative_path = item_path.relative_to(project_root)
    action_type = parse_frontmatter_field(item_path, "type") or "unknown"

    # Select prompt and tools based on action type
    if action_type == "linkedin_post":
        prompt = _build_linkedin_prompt(str(relative_path))
        allowed_tools = LINKEDIN_TOOLS
        budget = "1.00"
    else:
        prompt = _build_default_prompt(str(relative_path))
        allowed_tools = BASE_TOOLS
        budget = "0.50"

    cmd = [
        "claude",
        "-p",
        "--output-format", "json",
        "--max-budget-usd", budget,
        "--allowedTools", ",".join(allowed_tools),
    ]

    logger.info(f"Invoking Claude for: {item_path.name} (type={action_type})")
    try:
        result = subprocess.run(
            cmd,
            input=prompt,
            cwd=str(project_root),
            capture_output=True,
            text=True,
            timeout=CLAUDE_TIMEOUT_SECONDS,
        )

        # Try to parse JSON output for structured logging
        claude_result = None
        if result.stdout.strip():
            try:
                claude_result = json.loads(result.stdout)
            except json.JSONDecodeError:
                pass

        if result.returncode == 0:
            cost = ""
            if claude_result and "total_cost_usd" in claude_result:
                cost = f" (cost: ${claude_result['total_cost_usd']:.4f})"
            logger.info(
                f"Claude completed successfully for: {item_path.name}{cost}"
            )

            # Log the result summary
            if claude_result and "result" in claude_result:
                summary = claude_result["result"][:300]
                logger.info(f"Claude summary: {summary}")
                log_event(
                    logs_dir, "CLAUDE_RESULT",
                    f"{item_path.name}: {summary[:150]}",
                )

            return True
        else:
            error_msg = ""
            if claude_result and "result" in claude_result:
                error_msg = claude_result["result"][:300]
            elif result.stderr:
                error_msg = result.stderr[-300:]
            logger.error(
                f"Claude exited with code {result.returncode} "
                f"for: {item_path.name} — {error_msg}"
            )
            return False
    except subprocess.TimeoutExpired:
        logger.error(
            f"Claude timed out after {CLAUDE_TIMEOUT_SECONDS}s for: {item_path.name}"
        )
        return False
    except FileNotFoundError:
        logger.error(
            "Claude CLI not found. Ensure 'claude' is installed and on PATH."
        )
        return False
    except Exception as e:
        logger.error(f"Unexpected error invoking Claude: {e}")
        return False


def log_event(logs_dir: Path, event_type: str, details: str):
    """Append an event to today's log file."""
    today = datetime.now().strftime("%Y-%m-%d")
    log_file = logs_dir / f"{today}.log"
    timestamp = datetime.now().isoformat()
    entry = f"[{timestamp}] [Orchestrator] {event_type}: {details}\n"
    with open(log_file, "a") as f:
        f.write(entry)


def run_loop(vault_path: Path, project_root: Path, interval: int):
    """Main orchestrator polling loop."""
    needs_action_dir = vault_path / "Needs_Action"
    logs_dir = vault_path / "Logs"
    needs_action_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    # Track files we've already dispatched to avoid re-processing
    dispatched: set[str] = set()
    # Track retry counts per item to prevent infinite loops
    retry_counts: dict[str, int] = {}
    max_retries = 3

    logger.info(f"Orchestrator started — polling every {interval}s")
    logger.info(f"Watching: {needs_action_dir}")
    log_event(logs_dir, "START", "Orchestrator started")

    try:
        while True:
            pending = find_pending_items(needs_action_dir)

            for item in pending:
                if item.name in dispatched:
                    continue

                # Check retry limit
                attempts = retry_counts.get(item.name, 0)
                if attempts >= max_retries:
                    if item.name not in dispatched:
                        logger.error(
                            f"Max retries ({max_retries}) exceeded for: "
                            f"{item.name} — skipping"
                        )
                        log_event(
                            logs_dir, "ABANDONED",
                            f"{item.name} after {max_retries} failed attempts",
                        )
                        dispatched.add(item.name)  # stop retrying
                    continue

                logger.info(f"New pending item found: {item.name}")
                log_event(logs_dir, "DISPATCH", f"Processing {item.name}")

                success = invoke_claude(item, project_root, logs_dir)

                if success:
                    dispatched.add(item.name)
                    retry_counts.pop(item.name, None)
                    log_event(logs_dir, "COMPLETE", f"Finished {item.name}")
                else:
                    retry_counts[item.name] = attempts + 1
                    log_event(
                        logs_dir, "FAILED",
                        f"Failed {item.name} — attempt "
                        f"{retry_counts[item.name]}/{max_retries}",
                    )

            # Clean up dispatched set: remove entries whose files no longer exist
            # or whose status is no longer pending (already processed)
            still_present = {f.name for f in needs_action_dir.glob("*.md")}
            dispatched = dispatched & still_present

            time.sleep(interval)

    except KeyboardInterrupt:
        logger.info("Orchestrator stopped by user.")
        log_event(logs_dir, "STOP", "Stopped by user")


def main():
    parser = argparse.ArgumentParser(
        description="AI Employee Orchestrator — auto-triggers Claude Code for pending items"
    )
    parser.add_argument(
        "--vault-path",
        type=str,
        default=None,
        help="Path to the Obsidian vault (default: auto-detect Vault/ in project)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=10,
        help="Polling interval in seconds (default: 10)",
    )
    args = parser.parse_args()

    # Determine project root (parent of watchers/)
    project_root = Path(__file__).resolve().parent.parent

    # Auto-detect vault path
    if args.vault_path:
        vault_path = Path(args.vault_path)
    else:
        vault_path = project_root / "Vault"

    if not vault_path.exists():
        logger.error(f"Vault path not found: {vault_path}")
        sys.exit(1)

    run_loop(vault_path, project_root, args.interval)


if __name__ == "__main__":
    main()
