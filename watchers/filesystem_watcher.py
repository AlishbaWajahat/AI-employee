"""File System Watcher - Monitors Drop_Folder and Post_This for new files.

Watches two folders:
- Vault/Drop_Folder: General file drops → copies to Inbox, creates action in Needs_Action
- Vault/Post_This: LinkedIn post ideas → creates linkedin_post action in Needs_Action

Usage:
    python -m watchers.filesystem_watcher [--vault-path /path/to/Vault]
"""

import argparse
import logging
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer
from watchdog.observers.polling import PollingObserver


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("FileSystemWatcher")


class DropFolderHandler(FileSystemEventHandler):
    """Handles new files appearing in the Drop_Folder."""

    def __init__(self, vault_path: str):
        super().__init__()
        self.vault_path = Path(vault_path)
        self.needs_action = self.vault_path / "Needs_Action"
        self.inbox = self.vault_path / "Inbox"
        self.logs_dir = self.vault_path / "Logs"

        # Ensure directories exist
        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def on_created(self, event):
        if event.is_directory:
            return

        source = Path(event.src_path)

        # Skip hidden files and .gitkeep
        if source.name.startswith("."):
            return

        logger.info(f"New file detected: {source.name}")
        self._process_file(source)

    def _process_file(self, source: Path):
        """Copy file to Inbox and create action file in Needs_Action."""
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        safe_name = source.stem.replace(" ", "_")

        # Copy original file to Inbox
        inbox_dest = self.inbox / f"{timestamp}_{source.name}"
        try:
            shutil.copy2(source, inbox_dest)
            logger.info(f"Copied to Inbox: {inbox_dest.name}")
        except Exception as e:
            logger.error(f"Failed to copy file to Inbox: {e}")
            return

        # Create action metadata file in Needs_Action
        action_filename = f"FILE_{safe_name}_{timestamp}.md"
        action_path = self.needs_action / action_filename

        file_size = source.stat().st_size
        file_ext = source.suffix.lower()

        # Determine file type category
        type_map = {
            ".pdf": "document",
            ".doc": "document",
            ".docx": "document",
            ".txt": "text",
            ".csv": "data",
            ".xlsx": "data",
            ".xls": "data",
            ".png": "image",
            ".jpg": "image",
            ".jpeg": "image",
            ".gif": "image",
        }
        file_category = type_map.get(file_ext, "other")

        content = f"""---
type: file_drop
source: Drop_Folder
original_name: {source.name}
file_type: {file_category}
extension: {file_ext}
size_bytes: {file_size}
inbox_copy: {inbox_dest.name}
received: {datetime.now().isoformat()}
priority: normal
status: pending
---

## New File Dropped for Processing

**File:** {source.name}
**Size:** {self._format_size(file_size)}
**Type:** {file_category} ({file_ext})
**Received:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## Suggested Actions
- [ ] Review file contents
- [ ] Categorize and file appropriately
- [ ] Extract relevant data if applicable
- [ ] Move to /Done when processed
"""
        action_path.write_text(content)
        logger.info(f"Action file created: {action_filename}")

        # Log the event
        self._log_event(source.name, action_filename)

    def _format_size(self, size_bytes: int) -> str:
        """Format file size in human-readable form."""
        for unit in ["B", "KB", "MB", "GB"]:
            if size_bytes < 1024:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024
        return f"{size_bytes:.1f} TB"

    def _log_event(self, original_name: str, action_file: str):
        """Log the file drop event."""
        today = datetime.now().strftime("%Y-%m-%d")
        log_file = self.logs_dir / f"{today}.log"
        timestamp = datetime.now().isoformat()
        entry = f"[{timestamp}] [FileSystemWatcher] FILE_DROP: {original_name} -> {action_file}\n"
        with open(log_file, "a") as f:
            f.write(entry)


class PostThisHandler(FileSystemEventHandler):
    """Handles new files appearing in the Post_This folder.

    Reads the file content as a rough post idea and creates a linkedin_post
    action in Needs_Action for Claude to generate and publish.
    """

    def __init__(self, vault_path: str):
        super().__init__()
        self.vault_path = Path(vault_path)
        self.needs_action = self.vault_path / "Needs_Action"
        self.logs_dir = self.vault_path / "Logs"

        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def on_created(self, event):
        if event.is_directory:
            return

        source = Path(event.src_path)

        # Skip hidden files, .gitkeep, and non-.md files
        if source.name.startswith("."):
            return
        if source.suffix.lower() != ".md":
            logger.info(f"Skipping non-.md file in Post_This: {source.name}")
            return

        logger.info(f"New post idea detected: {source.name}")
        self._process_post(source)

    def _process_post(self, source: Path):
        """Read the post idea and create a linkedin_post action file."""
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        safe_name = source.stem.replace(" ", "_")

        # Read the raw post idea
        try:
            raw_content = source.read_text(encoding="utf-8").strip()
        except Exception as e:
            logger.error(f"Failed to read post file: {e}")
            return

        if not raw_content:
            logger.warning(f"Empty post file: {source.name}")
            return

        # Create action file in Needs_Action
        action_filename = f"LINKEDIN_{safe_name}_{timestamp}.md"
        action_path = self.needs_action / action_filename

        content = f"""---
type: linkedin_post
source: Post_This
original_name: {source.name}
platform: linkedin
received: {datetime.now().isoformat()}
priority: high
status: pending
---

## LinkedIn Post Request

**Source:** {source.name}
**Received:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## User's Idea

{raw_content}

## Instructions

Generate a professional, authentic LinkedIn post from the idea above, then publish it.
"""
        action_path.write_text(content)
        logger.info(f"LinkedIn action created: {action_filename}")

        # Log the event
        today = datetime.now().strftime("%Y-%m-%d")
        log_file = self.logs_dir / f"{today}.log"
        ts = datetime.now().isoformat()
        entry = f"[{ts}] [FileSystemWatcher] POST_THIS: {source.name} -> {action_filename}\n"
        with open(log_file, "a") as f:
            f.write(entry)


def main():
    parser = argparse.ArgumentParser(description="AI Employee File System Watcher")
    parser.add_argument(
        "--vault-path",
        type=str,
        default=None,
        help="Path to the Obsidian vault (default: auto-detect Vault/ in project)",
    )
    args = parser.parse_args()

    # Auto-detect vault path
    if args.vault_path:
        vault_path = Path(args.vault_path)
    else:
        # Look for Vault/ relative to this script's project root
        project_root = Path(__file__).parent.parent
        vault_path = project_root / "Vault"

    if not vault_path.exists():
        logger.error(f"Vault path not found: {vault_path}")
        sys.exit(1)

    drop_folder = vault_path / "Drop_Folder"
    drop_folder.mkdir(parents=True, exist_ok=True)
    post_this = vault_path / "Post_This"
    post_this.mkdir(parents=True, exist_ok=True)

    logger.info(f"Vault path: {vault_path}")
    logger.info(f"Monitoring: {drop_folder}")
    logger.info(f"Monitoring: {post_this}")
    logger.info("Waiting for new files...")

    drop_handler = DropFolderHandler(str(vault_path))
    post_handler = PostThisHandler(str(vault_path))

    # Use PollingObserver for cross-platform compatibility (WSL2, network drives)
    observer = PollingObserver(timeout=2)
    observer.schedule(drop_handler, str(drop_folder), recursive=False)
    observer.schedule(post_handler, str(post_this), recursive=False)
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Shutting down File System Watcher...")
        observer.stop()
    observer.join()
    logger.info("File System Watcher stopped.")


if __name__ == "__main__":
    main()
