"""Tests for CSV generation."""

import tempfile
from pathlib import Path

import pytest

from bcs_anki.csv_generator import (
    ANKI_HEADER,
    AnkiCSVWriter,
    count_cards,
    validate_csv,
)
from bcs_anki.models import (
    Aspect,
    ExampleSentence,
    Gender,
    GrammaticalInfo,
    ImageCard,
    ImageGenerationResult,
    PartOfSpeech,
    SentencesCard,
    WordCards,
    WordDefinition,
)


@pytest.fixture
def sample_word_cards():
    """Create sample WordCards for testing."""
    definition = WordDefinition(
        canonical_form="jabuka",
        grammatical_info=GrammaticalInfo(
            part_of_speech=PartOfSpeech.NOUN,
            gender=Gender.FEMININE,
        ),
        definition="voće okruglog oblika, obično crvene, zelene ili žute boje",
    )

    sentences = SentencesCard(
        sentences=[
            ExampleSentence(
                sentence="Jabuka je pala sa drveta.",
                word_forms=["Jabuka"],
            ),
            ExampleSentence(
                sentence="Kupio sam kilogram jabuka.",
                word_forms=["jabuka"],
            ),
            ExampleSentence(
                sentence="Ova jabuka je vrlo slatka.",
                word_forms=["jabuka"],
            ),
        ]
    )

    image_card = ImageCard(
        image_filename="jabuka_abc123.png",
        canonical_form="jabuka",
    )

    image_result = ImageGenerationResult(
        filename="jabuka_abc123.png",
        filepath="/tmp/jabuka_abc123.png",
        source="stock",
    )

    return WordCards(
        original_word="jabuka",
        canonical_form="jabuka",
        definition_card=definition,
        sentences_card=sentences,
        image_card=image_card,
        image_result=image_result,
    )


class TestAnkiCSVWriter:
    """Tests for AnkiCSVWriter."""

    def test_writes_header(self):
        """Test that the header is written correctly."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            path = f.name

        try:
            with AnkiCSVWriter(path) as writer:
                pass  # Just initialize

            content = Path(path).read_text()
            assert "#separator:Tab" in content
            assert "#html:true" in content
            assert "#notetype column:1" in content
            assert "#tags column:4" in content
        finally:
            Path(path).unlink()

    def test_writes_cards(self, sample_word_cards):
        """Test that cards are written correctly."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            path = f.name

        try:
            with AnkiCSVWriter(path, tags="bcs test") as writer:
                writer.write_word_cards(sample_word_cards)

            content = Path(path).read_text()

            # Check for Cloze cards
            assert "Cloze" in content
            assert "{{c1::jabuka}}" in content

            # Check for Basic card
            assert "Basic (and reversed card)" in content
            assert '<img src="jabuka_abc123.png">' in content

            # Check tags
            assert "bcs test" in content
        finally:
            Path(path).unlink()

    def test_appends_to_existing(self, sample_word_cards):
        """Test that new cards are appended to existing file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            path = f.name

        try:
            # Write first card
            with AnkiCSVWriter(path) as writer:
                writer.write_word_cards(sample_word_cards)

            # Modify and write second card
            sample_word_cards.canonical_form = "kruška"
            sample_word_cards.image_card.canonical_form = "kruška"

            with AnkiCSVWriter(path) as writer:
                writer.write_word_cards(sample_word_cards)

            content = Path(path).read_text()

            # Should only have one header section
            assert content.count("#separator:Tab") == 1

            # Should have cards for both words
            assert "jabuka" in content
            assert "kruška" in content
        finally:
            Path(path).unlink()


class TestValidateCSV:
    """Tests for CSV validation."""

    def test_valid_csv(self, sample_word_cards):
        """Test validation of a valid CSV file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            path = f.name

        try:
            with AnkiCSVWriter(path) as writer:
                writer.write_word_cards(sample_word_cards)

            is_valid, errors = validate_csv(path)
            assert is_valid
            assert len(errors) == 0
        finally:
            Path(path).unlink()

    def test_missing_file(self):
        """Test validation of non-existent file."""
        is_valid, errors = validate_csv("/nonexistent/path.csv")
        assert not is_valid
        assert "does not exist" in errors[0]

    def test_missing_headers(self):
        """Test detection of missing headers."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("Cloze\t{{c1::test}}\t\ttags\n")
            path = f.name

        try:
            is_valid, errors = validate_csv(path)
            assert not is_valid
            assert any("Missing required header" in e for e in errors)
        finally:
            Path(path).unlink()


class TestCountCards:
    """Tests for card counting."""

    def test_count_cards(self, sample_word_cards):
        """Test counting cards in a CSV file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            path = f.name

        try:
            with AnkiCSVWriter(path) as writer:
                writer.write_word_cards(sample_word_cards)

            counts = count_cards(path)
            assert counts["total"] == 3
            assert counts["cloze"] == 2
            assert counts["basic_reversed"] == 1
        finally:
            Path(path).unlink()

    def test_empty_file(self):
        """Test counting cards in an empty file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            path = f.name

        try:
            counts = count_cards(path)
            assert counts["total"] == 0
        finally:
            Path(path).unlink()
