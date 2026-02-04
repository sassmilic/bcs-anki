"""Tests for progress tracking."""

import json
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from bcs_anki.progress import (
    ProgressTracker,
    get_progress_file_path,
    read_words_file,
)
from bcs_anki.models import ProgressState


class TestGetProgressFilePath:
    """Tests for progress file path generation."""

    def test_generates_unique_path(self):
        """Test that different input files get different progress paths."""
        path1 = get_progress_file_path("words1.txt")
        path2 = get_progress_file_path("words2.txt")
        assert path1 != path2

    def test_path_format(self):
        """Test the format of generated progress file path."""
        path = get_progress_file_path("test_words.txt")
        assert path.name.startswith(".progress_")
        assert "test_words" in path.name
        assert path.name.endswith(".json")


class TestProgressTracker:
    """Tests for ProgressTracker."""

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for testing."""
        with tempfile.TemporaryDirectory() as d:
            yield Path(d)

    @pytest.fixture
    def words_file(self, temp_dir):
        """Create a temporary words file."""
        path = temp_dir / "words.txt"
        path.write_text("jabuka\nkruška\nšljiva\n")
        return str(path)

    def test_init_fresh(self, words_file):
        """Test initializing fresh progress."""
        words = ["jabuka", "kruška", "šljiva"]
        tracker = ProgressTracker(words_file, words)
        state = tracker.init_fresh()

        assert state.total_words == 3
        assert len(state.completed_words) == 0
        assert len(state.failed_words) == 0

    def test_mark_completed(self, words_file):
        """Test marking words as completed."""
        words = ["jabuka", "kruška", "šljiva"]
        tracker = ProgressTracker(words_file, words)
        tracker.init_fresh()

        tracker.mark_completed("jabuka")
        assert "jabuka" in tracker.state.completed_words

        tracker.mark_completed("kruška")
        assert len(tracker.state.completed_words) == 2

    def test_mark_failed(self, words_file):
        """Test marking words as failed."""
        words = ["jabuka", "kruška", "šljiva"]
        tracker = ProgressTracker(words_file, words)
        tracker.init_fresh()

        tracker.mark_failed("jabuka")
        assert "jabuka" in tracker.state.failed_words

    def test_get_remaining_words(self, words_file):
        """Test getting remaining words to process."""
        words = ["jabuka", "kruška", "šljiva"]
        tracker = ProgressTracker(words_file, words)
        tracker.init_fresh()

        remaining = tracker.get_remaining_words()
        assert len(remaining) == 3

        tracker.mark_completed("jabuka")
        remaining = tracker.get_remaining_words()
        assert len(remaining) == 2
        assert "jabuka" not in remaining

        tracker.mark_failed("kruška")
        remaining = tracker.get_remaining_words()
        assert len(remaining) == 1
        assert "šljiva" in remaining

    def test_save_and_load(self, words_file):
        """Test saving and loading progress."""
        words = ["jabuka", "kruška", "šljiva"]

        # Create and save progress
        tracker1 = ProgressTracker(words_file, words)
        tracker1.init_fresh()
        tracker1.mark_completed("jabuka")
        tracker1.mark_failed("kruška")

        # Load progress in new tracker
        tracker2 = ProgressTracker(words_file, words)
        state = tracker2.load_progress()

        assert state is not None
        assert "jabuka" in state.completed_words
        assert "kruška" in state.failed_words

    def test_clear_progress(self, words_file):
        """Test clearing progress."""
        words = ["jabuka", "kruška"]
        tracker = ProgressTracker(words_file, words)
        tracker.init_fresh()
        tracker.mark_completed("jabuka")

        # Verify progress file exists
        assert tracker.progress_file.exists()

        tracker.clear()

        # Progress file should be deleted
        assert not tracker.progress_file.exists()
        assert tracker.state is None

    def test_get_summary(self, words_file):
        """Test getting progress summary."""
        words = ["jabuka", "kruška", "šljiva"]
        tracker = ProgressTracker(words_file, words)
        tracker.init_fresh()

        tracker.mark_completed("jabuka")
        tracker.mark_failed("kruška")

        summary = tracker.get_summary()
        assert summary["total"] == 3
        assert summary["completed"] == 1
        assert summary["failed"] == 1
        assert summary["remaining"] == 1
        assert summary["status"] == "in_progress"


class TestReadWordsFile:
    """Tests for reading words from file."""

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory."""
        with tempfile.TemporaryDirectory() as d:
            yield Path(d)

    def test_read_simple_file(self, temp_dir):
        """Test reading a simple words file."""
        path = temp_dir / "words.txt"
        path.write_text("jabuka\nkruška\nšljiva\n")

        words = read_words_file(str(path))
        assert words == ["jabuka", "kruška", "šljiva"]

    def test_skips_empty_lines(self, temp_dir):
        """Test that empty lines are skipped."""
        path = temp_dir / "words.txt"
        path.write_text("jabuka\n\nkruška\n\n\nšljiva\n")

        words = read_words_file(str(path))
        assert words == ["jabuka", "kruška", "šljiva"]

    def test_strips_whitespace(self, temp_dir):
        """Test that whitespace is stripped."""
        path = temp_dir / "words.txt"
        path.write_text("  jabuka  \n\tkruška\t\n šljiva \n")

        words = read_words_file(str(path))
        assert words == ["jabuka", "kruška", "šljiva"]

    def test_removes_duplicates(self, temp_dir):
        """Test that duplicates are removed."""
        path = temp_dir / "words.txt"
        path.write_text("jabuka\nkruška\njabuka\nšljiva\nkruška\n")

        words = read_words_file(str(path))
        assert len(words) == 3
        assert words.count("jabuka") == 1

    def test_file_not_found(self):
        """Test error on non-existent file."""
        with pytest.raises(FileNotFoundError):
            read_words_file("/nonexistent/path.txt")

    def test_handles_phrases(self, temp_dir):
        """Test reading multi-word phrases."""
        path = temp_dir / "words.txt"
        path.write_text("na vrh jezika\nu toku\njabuka\n")

        words = read_words_file(str(path))
        assert "na vrh jezika" in words
        assert "u toku" in words


class TestProgressState:
    """Tests for ProgressState model."""

    def test_to_dict(self):
        """Test serializing to dictionary."""
        state = ProgressState(
            input_file="test.txt",
            total_words=10,
            completed_words=["word1", "word2"],
            failed_words=["word3"],
            last_updated=datetime(2024, 1, 15, 10, 30, 0),
        )

        data = state.to_dict()
        assert data["input_file"] == "test.txt"
        assert data["total_words"] == 10
        assert data["completed_words"] == ["word1", "word2"]
        assert data["failed_words"] == ["word3"]
        assert "2024-01-15" in data["last_updated"]

    def test_from_dict(self):
        """Test deserializing from dictionary."""
        data = {
            "input_file": "test.txt",
            "total_words": 10,
            "completed_words": ["word1", "word2"],
            "failed_words": ["word3"],
            "last_updated": "2024-01-15T10:30:00",
        }

        state = ProgressState.from_dict(data)
        assert state.input_file == "test.txt"
        assert state.total_words == 10
        assert len(state.completed_words) == 2
        assert len(state.failed_words) == 1

    def test_roundtrip(self):
        """Test serialization roundtrip."""
        original = ProgressState(
            input_file="test.txt",
            total_words=10,
            completed_words=["word1"],
            failed_words=[],
        )

        data = original.to_dict()
        restored = ProgressState.from_dict(data)

        assert restored.input_file == original.input_file
        assert restored.total_words == original.total_words
        assert restored.completed_words == original.completed_words
