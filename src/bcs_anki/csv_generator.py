"""CSV generation for Anki import."""

import csv
import logging
from pathlib import Path
from typing import TextIO

from .models import NoteType, WordCards

logger = logging.getLogger(__name__)

# Anki CSV header comments
ANKI_HEADER = """#separator:Tab
#html:true
#notetype column:1
#tags column:4
"""


class AnkiCSVWriter:
    """Writes flashcard data to Anki-compatible CSV format."""

    def __init__(self, output_path: str, tags: str = "bcs naski"):
        """Initialize the CSV writer.

        Args:
            output_path: Path to the output CSV file
            tags: Tags to add to all cards
        """
        self.output_path = Path(output_path)
        self.tags = tags
        self._file: TextIO | None = None
        self._writer: csv.writer | None = None
        self._initialized = False

    def _ensure_initialized(self) -> None:
        """Ensure the CSV file is initialized with headers."""
        if self._initialized:
            return

        # Create parent directories if needed
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

        # Check if file exists and has content
        file_exists = self.output_path.exists() and self.output_path.stat().st_size > 0

        if file_exists:
            # File exists, open in append mode without writing headers
            self._file = open(self.output_path, "a", newline="", encoding="utf-8")
        else:
            # New file, write headers
            self._file = open(self.output_path, "w", newline="", encoding="utf-8")
            self._file.write(ANKI_HEADER)

        self._writer = csv.writer(self._file, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        self._initialized = True

    def write_word_cards(self, cards: WordCards) -> None:
        """Write all cards for a word to the CSV.

        Args:
            cards: WordCards containing definition, sentences, and image cards
        """
        self._ensure_initialized()
        if not self._writer or not self._file:
            raise RuntimeError("CSV writer not initialized")

        # Write definition card (Cloze)
        self._writer.writerow(
            [
                NoteType.CLOZE.value,
                cards.definition_card.format_cloze(),
                "",  # Empty field for Cloze
                self.tags,
            ]
        )

        # Write sentences card (Cloze)
        self._writer.writerow(
            [
                NoteType.CLOZE.value,
                cards.sentences_card.format_cloze(),
                "",  # Empty field for Cloze
                self.tags,
            ]
        )

        # Write image card (Basic and reversed)
        self._writer.writerow(
            [
                NoteType.BASIC_REVERSED.value,
                cards.image_card.format_front(),
                cards.image_card.format_back(),
                self.tags,
            ]
        )

        # Flush to ensure data is written
        self._file.flush()
        logger.info(f"Wrote 3 cards for '{cards.canonical_form}' to CSV")

    def close(self) -> None:
        """Close the CSV file."""
        if self._file:
            self._file.close()
            self._file = None
            self._writer = None
            self._initialized = False

    def __enter__(self) -> "AnkiCSVWriter":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        self.close()


def validate_csv(csv_path: str) -> tuple[bool, list[str]]:
    """Validate an Anki CSV file for correct format.

    Args:
        csv_path: Path to the CSV file to validate

    Returns:
        Tuple of (is_valid, list of error messages)
    """
    errors: list[str] = []
    path = Path(csv_path)

    if not path.exists():
        return False, ["File does not exist"]

    with open(path, encoding="utf-8") as f:
        content = f.read()

    lines = content.split("\n")

    # Check for required headers
    required_headers = ["#separator:Tab", "#html:true", "#notetype column:1", "#tags column:4"]

    header_lines = [line for line in lines[:10] if line.startswith("#")]
    for required in required_headers:
        if required not in header_lines:
            errors.append(f"Missing required header: {required}")

    # Find where data starts (after header comments)
    data_start = 0
    for i, line in enumerate(lines):
        if line and not line.startswith("#"):
            data_start = i
            break

    # Validate data rows
    data_lines = [line for line in lines[data_start:] if line.strip()]

    valid_note_types = {NoteType.CLOZE.value, NoteType.BASIC_REVERSED.value}

    for i, line in enumerate(data_lines, start=data_start + 1):
        fields = line.split("\t")

        if len(fields) < 4:
            errors.append(f"Line {i}: Expected at least 4 tab-separated fields, got {len(fields)}")
            continue

        note_type = fields[0]
        if note_type not in valid_note_types:
            errors.append(f"Line {i}: Invalid note type '{note_type}'")

        # Check for cloze deletions in Cloze cards
        if note_type == NoteType.CLOZE.value:
            content = fields[1]
            if "{{c1::" not in content:
                errors.append(f"Line {i}: Cloze card missing cloze deletion {{{{c1::...}}}}")

        # Check for image tag in Basic cards
        if note_type == NoteType.BASIC_REVERSED.value:
            front = fields[1]
            if "<img src=" not in front:
                errors.append(f"Line {i}: Basic card missing image tag")

    is_valid = len(errors) == 0
    return is_valid, errors


def count_cards(csv_path: str) -> dict[str, int]:
    """Count cards in a CSV file by type.

    Args:
        csv_path: Path to the CSV file

    Returns:
        Dictionary with card counts
    """
    counts = {
        "total": 0,
        "cloze": 0,
        "basic_reversed": 0,
    }

    path = Path(csv_path)
    if not path.exists():
        return counts

    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            counts["total"] += 1
            if line.startswith(NoteType.CLOZE.value):
                counts["cloze"] += 1
            elif line.startswith(NoteType.BASIC_REVERSED.value):
                counts["basic_reversed"] += 1

    return counts
