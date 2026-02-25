"""Base Watcher - Template for all AI Employee watchers.

All watchers inherit from this class and implement check_for_updates()
and create_action_file() to monitor external sources and create
actionable .md files in the Needs_Action folder.
"""

import time
import logging
from pathlib import Path
from abc import ABC, abstractmethod
from datetime import datetime


class BaseWatcher(ABC):
    def __init__(self, vault_path: str, check_interval: int = 60):
        self.vault_path = Path(vault_path)
        self.needs_action = self.vault_path / "Needs_Action"
        self.inbox = self.vault_path / "Inbox"
        self.logs_dir = self.vault_path / "Logs"
        self.check_interval = check_interval
        self.logger = logging.getLogger(self.__class__.__name__)

        # Ensure required directories exist
        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    @abstractmethod
    def check_for_updates(self) -> list:
        """Return list of new items to process."""
        pass

    @abstractmethod
    def create_action_file(self, item) -> Path:
        """Create .md file in Needs_Action folder."""
        pass

    def log_action(self, action_type: str, details: str):
        """Append an action entry to today's log file."""
        today = datetime.now().strftime("%Y-%m-%d")
        log_file = self.logs_dir / f"{today}.log"
        timestamp = datetime.now().isoformat()
        entry = f"[{timestamp}] [{self.__class__.__name__}] {action_type}: {details}\n"
        with open(log_file, "a") as f:
            f.write(entry)
        self.logger.info(entry.strip())

    def run(self):
        """Main loop: poll for updates and create action files."""
        self.logger.info(f"Starting {self.__class__.__name__}")
        self.log_action("START", f"{self.__class__.__name__} started")
        while True:
            try:
                items = self.check_for_updates()
                for item in items:
                    filepath = self.create_action_file(item)
                    self.log_action("ACTION_CREATED", str(filepath))
            except KeyboardInterrupt:
                self.logger.info("Watcher stopped by user.")
                self.log_action("STOP", "Stopped by user")
                break
            except Exception as e:
                self.logger.error(f"Error: {e}")
                self.log_action("ERROR", str(e))
            time.sleep(self.check_interval)
