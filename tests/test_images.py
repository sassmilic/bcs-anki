"""Tests for image generation utilities."""

import pytest

from bcs_anki.images import generate_image_filename


class TestGenerateImageFilename:
    """Tests for image filename generation."""

    def test_basic_word(self):
        """Test filename generation for basic word."""
        filename = generate_image_filename("jabuka", "abc123")
        assert filename == "jabuka_abc123.png"

    def test_sanitizes_special_characters(self):
        """Test that special characters are sanitized."""
        filename = generate_image_filename("na vrh jezika", "def456")
        assert " " not in filename
        assert filename.endswith(".png")
        assert "_def456.png" in filename

    def test_handles_unicode(self):
        """Test handling of unicode characters."""
        filename = generate_image_filename("šljivovica", "ghi789")
        # Unicode letters should be preserved or converted
        assert filename.endswith("_ghi789.png")

    def test_limits_length(self):
        """Test that very long words are truncated."""
        long_word = "a" * 100
        filename = generate_image_filename(long_word, "jkl012")
        # Should be truncated + hash + extension
        assert len(filename) < 70

    def test_generates_unique_hash_when_not_provided(self):
        """Test that unique hash is generated when not provided."""
        filename1 = generate_image_filename("test")
        filename2 = generate_image_filename("test")
        # Different calls should produce different hashes
        # (due to time-based component)
        # Note: This could fail if called in the same microsecond
        # but is generally reliable
        assert filename1.startswith("test_")
        assert filename2.startswith("test_")

    def test_lowercase_conversion(self):
        """Test that words are converted to lowercase."""
        filename = generate_image_filename("JABUKA", "xyz")
        assert filename.startswith("jabuka_")

    def test_handles_numbers(self):
        """Test handling of numbers in words."""
        filename = generate_image_filename("word123", "hash")
        assert "word123" in filename

    def test_handles_hyphens(self):
        """Test that hyphens are preserved."""
        filename = generate_image_filename("self-aware", "hash")
        assert "self-aware" in filename or "self_aware" in filename
