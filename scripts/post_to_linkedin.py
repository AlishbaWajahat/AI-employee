"""Post content to LinkedIn using Playwright with a persistent browser session.

Usage:
    # One-time login (opens browser for manual login):
    python scripts/post_to_linkedin.py --login

    # Post content (uses saved session):
    python scripts/post_to_linkedin.py --content "Your post text here" \
        --screenshot-dir Vault/Screenshots

    # Dry run (logs but doesn't post):
    python scripts/post_to_linkedin.py --content "Test" --dry-run
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv


# Load .env from project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_PROFILE_DIR = str(PROJECT_ROOT / ".playwright-data" / "linkedin")
DEFAULT_SCREENSHOT_DIR = str(PROJECT_ROOT / "Vault" / "Screenshots")


def parse_args():
    parser = argparse.ArgumentParser(description="Post to LinkedIn via Playwright")
    parser.add_argument("--content", type=str, help="Post content text")
    parser.add_argument(
        "--screenshot-dir",
        type=str,
        default=DEFAULT_SCREENSHOT_DIR,
        help="Directory to save screenshot proof",
    )
    parser.add_argument(
        "--profile-dir",
        type=str,
        default=DEFAULT_PROFILE_DIR,
        help="Playwright persistent profile directory",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Log what would be posted without actually posting",
    )
    parser.add_argument(
        "--login",
        action="store_true",
        default=False,
        help="Open headed browser for manual LinkedIn login (one-time setup)",
    )
    return parser.parse_args()


def output_json(data: dict):
    """Print JSON result to stdout for the orchestrator to parse."""
    print(json.dumps(data), flush=True)


def bootstrap_login(profile_dir: str):
    """Open a headed browser for manual LinkedIn login.

    The session cookies are saved to the persistent profile directory
    so future runs can skip the login step.
    """
    from playwright.sync_api import sync_playwright

    Path(profile_dir).mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=profile_dir,
            headless=False,
            channel="chromium",
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto("https://www.linkedin.com/login")
        print("Browser opened. Please log in to LinkedIn manually.", flush=True)
        print("Press Enter in this terminal when done...", flush=True)
        input()
        context.close()

    print("Session saved. You can now post with --content.", flush=True)
    sys.exit(0)


def check_logged_in(page) -> bool:
    """Check if the current page shows a logged-in LinkedIn state."""
    try:
        page.wait_for_selector('text="Start a post"', timeout=8000)
        return True
    except Exception:
        # Fallback: check if we're on the feed URL
        return "/feed" in page.url and "/login" not in page.url


def attempt_login(page, email: str, password: str):
    """Attempt automated login with credentials from env vars."""
    page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
    page.wait_for_timeout(5000)

    # Click email field by coordinates and type (LinkedIn uses hidden duplicate inputs)
    page.mouse.click(640, 415)
    page.wait_for_timeout(500)
    page.keyboard.type(email, delay=30)

    # Click password field
    page.mouse.click(640, 500)
    page.wait_for_timeout(500)
    page.keyboard.type(password, delay=30)

    # Click Sign in button
    page.mouse.click(640, 655)
    page.wait_for_timeout(10000)

    # Check for common login issues
    if "challenge" in page.url or "checkpoint" in page.url:
        output_json({
            "status": "error",
            "error": "LinkedIn security challenge detected. Run with --login for manual login.",
            "code": 3,
        })
        sys.exit(3)

    if "/feed" not in page.url and "/mynetwork" not in page.url:
        output_json({
            "status": "error",
            "error": f"Login may have failed. Current URL: {page.url}",
            "code": 2,
        })
        sys.exit(2)


def post_to_linkedin(content: str, profile_dir: str, screenshot_dir: str):
    """Navigate to LinkedIn, create a post, and take a screenshot."""
    from playwright.sync_api import sync_playwright

    Path(profile_dir).mkdir(parents=True, exist_ok=True)
    Path(screenshot_dir).mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=profile_dir,
            headless=True,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
            viewport={"width": 1280, "height": 900},
        )
        page = context.pages[0] if context.pages else context.new_page()

        # Navigate to feed
        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
        page.wait_for_timeout(3000)

        # Check if logged in
        if not check_logged_in(page):
            email = os.getenv("LINKEDIN_EMAIL", "")
            password = os.getenv("LINKEDIN_PASSWORD", "")
            if email and password:
                attempt_login(page, email, password)
                page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
                page.wait_for_timeout(3000)
                if not check_logged_in(page):
                    output_json({
                        "status": "error",
                        "error": "Could not verify login. Run with --login for manual login.",
                        "code": 2,
                    })
                    context.close()
                    sys.exit(2)
            else:
                output_json({
                    "status": "error",
                    "error": "Not logged in and no credentials in .env. Run with --login first.",
                    "code": 2,
                })
                context.close()
                sys.exit(2)

        # Click "Start a post" to open the post modal
        start_post = page.locator('text="Start a post"')
        start_post.first.click()
        page.wait_for_timeout(3000)

        # Type into the post editor
        editor = page.locator('div.ql-editor[contenteditable="true"]')
        if editor.count() == 0:
            editor = page.locator('[role="textbox"][aria-label*="share"]')
        if editor.count() == 0:
            editor = page.locator('[role="textbox"]')
        if editor.count() == 0:
            editor = page.locator('[contenteditable="true"]')

        editor.first.click()
        editor.first.fill(content)
        page.wait_for_timeout(2000)

        # Click the Post button
        post_btn = page.locator('button.share-actions__primary-action:has-text("Post")')
        if post_btn.count() == 0:
            post_btn = page.locator('button:has-text("Post"):not(:has-text("Start"))')

        post_btn.first.click()
        page.wait_for_timeout(8000)

        # Take screenshot as proof
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        screenshot_path = str(Path(screenshot_dir) / f"linkedin_post_{timestamp}.png")
        page.screenshot(path=screenshot_path, full_page=False, timeout=15000)

        context.close()

    return screenshot_path


def main():
    args = parse_args()

    # Login mode
    if args.login:
        bootstrap_login(args.profile_dir)
        return

    # Require content
    if not args.content:
        print("Error: --content is required (unless using --login)", file=sys.stderr)
        sys.exit(1)

    # Check DRY_RUN from env or flag
    dry_run = args.dry_run or os.getenv("DRY_RUN", "false").lower() == "true"

    if dry_run:
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        dry_run_path = str(
            Path(args.screenshot_dir) / f"linkedin_DRYRUN_{timestamp}.txt"
        )
        Path(args.screenshot_dir).mkdir(parents=True, exist_ok=True)
        Path(dry_run_path).write_text(
            f"[DRY RUN] Would have posted to LinkedIn at {timestamp}:\n\n{args.content}\n"
        )
        output_json({
            "status": "dry_run",
            "content_length": len(args.content),
            "saved_to": dry_run_path,
            "timestamp": timestamp,
        })
        sys.exit(0)

    # Live posting
    try:
        screenshot_path = post_to_linkedin(
            content=args.content,
            profile_dir=args.profile_dir,
            screenshot_dir=args.screenshot_dir,
        )
        output_json({
            "status": "posted",
            "screenshot": screenshot_path,
            "content_length": len(args.content),
            "timestamp": datetime.now().isoformat(),
        })
    except Exception as e:
        output_json({
            "status": "error",
            "error": str(e),
            "code": 1,
        })
        sys.exit(1)


if __name__ == "__main__":
    main()
