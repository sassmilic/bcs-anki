"""Logging configuration for BCS-Anki."""

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


class ImagePromptFilter(logging.Filter):
    """Filter to capture image prompts for the dedicated log."""

    def __init__(self, prompt_log_path: Optional[str] = None):
        """Initialize the filter.

        Args:
            prompt_log_path: Path to the image prompts log file
        """
        super().__init__()
        self.prompt_log_path = prompt_log_path
        self.prompts: list[dict] = []

    def filter(self, record: logging.LogRecord) -> bool:
        """Filter log records and capture image prompts.

        Args:
            record: The log record

        Returns:
            True (always passes the record through)
        """
        # Check if this is an image prompt log
        if hasattr(record, "image_prompt"):
            self.prompts.append(
                {
                    "timestamp": datetime.now().isoformat(),
                    "word": getattr(record, "word", "unknown"),
                    "prompt": record.image_prompt,
                }
            )
            if self.prompt_log_path:
                self._write_prompt_to_file(record)

        return True

    def _write_prompt_to_file(self, record: logging.LogRecord) -> None:
        """Write an image prompt to the dedicated log file."""
        if not self.prompt_log_path:
            return

        path = Path(self.prompt_log_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "a", encoding="utf-8") as f:
            f.write(f"\n{'='*60}\n")
            f.write(f"Timestamp: {datetime.now().isoformat()}\n")
            f.write(f"Word: {getattr(record, 'word', 'unknown')}\n")
            f.write(f"Prompt:\n{record.image_prompt}\n")


def setup_logging(
    log_file: str,
    verbose: bool = False,
    prompt_log_path: Optional[str] = None,
) -> ImagePromptFilter:
    """Set up logging for the application.

    Args:
        log_file: Path to the main log file
        verbose: Whether to enable verbose console output
        prompt_log_path: Optional path for image prompts log

    Returns:
        ImagePromptFilter instance for accessing captured prompts
    """
    # Create log directory if needed
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)

    # Clear existing handlers
    root_logger.handlers = []

    # File handler - detailed logging
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_format = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(file_format)

    # Console handler - less verbose by default
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(logging.DEBUG if verbose else logging.INFO)
    console_format = logging.Formatter("%(levelname)-8s | %(message)s")
    console_handler.setFormatter(console_format)

    # Image prompt filter
    prompt_filter = ImagePromptFilter(prompt_log_path)
    root_logger.addFilter(prompt_filter)

    # Add handlers
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    # Suppress verbose logging from third-party libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)

    return prompt_filter


def log_image_prompt(word: str, prompt: str) -> None:
    """Log an image generation prompt.

    Args:
        word: The word being visualized
        prompt: The generated image prompt
    """
    logger = logging.getLogger("bcs_anki.images")
    logger.info(
        "Generated image prompt",
        extra={"word": word, "image_prompt": prompt},
    )


def log_api_call(
    api_name: str,
    endpoint: str,
    word: str,
    success: bool,
    duration_ms: Optional[float] = None,
    error: Optional[str] = None,
) -> None:
    """Log an API call for debugging.

    Args:
        api_name: Name of the API (e.g., "OpenAI", "Unsplash")
        endpoint: The API endpoint called
        word: The word being processed
        success: Whether the call succeeded
        duration_ms: Duration in milliseconds
        error: Error message if failed
    """
    logger = logging.getLogger("bcs_anki.api")

    status = "SUCCESS" if success else "FAILED"
    duration_str = f" ({duration_ms:.0f}ms)" if duration_ms else ""

    msg = f"[{api_name}] {endpoint} for '{word}': {status}{duration_str}"
    if error:
        msg += f" - {error}"

    if success:
        logger.debug(msg)
    else:
        logger.error(msg)


def log_word_processing(
    word: str,
    stage: str,
    success: bool = True,
    details: Optional[str] = None,
) -> None:
    """Log word processing progress.

    Args:
        word: The word being processed
        stage: Processing stage (e.g., "definition", "sentences", "image")
        success: Whether the stage succeeded
        details: Additional details
    """
    logger = logging.getLogger("bcs_anki.processing")

    status = "✓" if success else "✗"
    msg = f"[{word}] {stage}: {status}"
    if details:
        msg += f" - {details}"

    if success:
        logger.info(msg)
    else:
        logger.error(msg)
