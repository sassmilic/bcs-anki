"""Progress tracking and resume functionality."""

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import ProgressState

logger = logging.getLogger(__name__)


def get_progress_file_path(input_file: str) -> Path:
    """Get the progress file path for an input file.

    Args:
        input_file: Path to the input words file

    Returns:
        Path to the corresponding progress file
    """
    input_path = Path(input_file)
    # Create hash of full path for uniqueness
    path_hash = hashlib.md5(str(input_path.absolute()).encode()).hexdigest()[:8]
    progress_filename = f".progress_{input_path.stem}_{path_hash}.json"
    return input_path.parent / progress_filename


class ProgressTracker:
    """Tracks processing progress for resume functionality."""

    def __init__(self, input_file: str, words: list[str]):
        """Initialize the progress tracker.

        Args:
            input_file: Path to the input words file
            words: List of all words to process
        """
        self.input_file = input_file
        self.words = words
        self.progress_file = get_progress_file_path(input_file)
        self.state: Optional[ProgressState] = None

    def load_progress(self) -> Optional[ProgressState]:
        """Load existing progress from file.

        Returns:
            ProgressState if found, None otherwise
        """
        if not self.progress_file.exists():
            return None

        try:
            with open(self.progress_file) as f:
                data = json.load(f)

            state = ProgressState.from_dict(data)

            # Verify it's for the same input file
            if state.input_file != self.input_file:
                logger.warning(
                    f"Progress file is for different input: {state.input_file}"
                )
                return None

            self.state = state
            return state

        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Error loading progress file: {e}")
            return None

    def init_fresh(self) -> ProgressState:
        """Initialize fresh progress state.

        Returns:
            New ProgressState
        """
        self.state = ProgressState(
            input_file=self.input_file,
            total_words=len(self.words),
            completed_words=[],
            failed_words=[],
            last_updated=datetime.now(),
        )
        self._save()
        return self.state

    def get_remaining_words(self) -> list[str]:
        """Get list of words that still need processing.

        Returns:
            List of unprocessed words
        """
        if not self.state:
            return self.words

        completed_set = set(self.state.completed_words)
        failed_set = set(self.state.failed_words)
        processed = completed_set | failed_set

        return [w for w in self.words if w not in processed]

    def mark_completed(self, word: str) -> None:
        """Mark a word as successfully completed.

        Args:
            word: The completed word
        """
        if not self.state:
            self.init_fresh()

        if self.state and word not in self.state.completed_words:
            self.state.completed_words.append(word)
            self.state.last_updated = datetime.now()
            self._save()
            logger.debug(f"Marked '{word}' as completed")

    def mark_failed(self, word: str) -> None:
        """Mark a word as failed.

        Args:
            word: The failed word
        """
        if not self.state:
            self.init_fresh()

        if self.state and word not in self.state.failed_words:
            self.state.failed_words.append(word)
            self.state.last_updated = datetime.now()
            self._save()
            logger.debug(f"Marked '{word}' as failed")

    def _save(self) -> None:
        """Save progress to file."""
        if not self.state:
            return

        with open(self.progress_file, "w") as f:
            json.dump(self.state.to_dict(), f, indent=2)

    def clear(self) -> None:
        """Clear progress file."""
        if self.progress_file.exists():
            self.progress_file.unlink()
            logger.info("Cleared progress file")
        self.state = None

    def get_summary(self) -> dict:
        """Get a summary of current progress.

        Returns:
            Dictionary with progress summary
        """
        if not self.state:
            return {
                "status": "not_started",
                "total": len(self.words),
                "completed": 0,
                "failed": 0,
                "remaining": len(self.words),
            }

        return {
            "status": "in_progress" if self.get_remaining_words() else "complete",
            "total": self.state.total_words,
            "completed": len(self.state.completed_words),
            "failed": len(self.state.failed_words),
            "remaining": len(self.get_remaining_words()),
            "last_updated": self.state.last_updated.isoformat(),
        }


def read_words_file(file_path: str) -> list[str]:
    """Read words from input file.

    Args:
        file_path: Path to the input file

    Returns:
        List of words (deduplicated, empty lines removed)
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {file_path}")

    words = []
    seen = set()

    with open(path, encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            word = line.strip()
            if not word:
                continue

            if word in seen:
                logger.warning(f"Duplicate word on line {line_num}: '{word}'")
                continue

            seen.add(word)
            words.append(word)

    logger.info(f"Read {len(words)} unique words from {file_path}")
    return words
