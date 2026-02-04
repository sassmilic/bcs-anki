"""Tests for data models."""

import pytest

from bcs_anki.models import (
    Aspect,
    ExampleSentence,
    Gender,
    GrammaticalInfo,
    ImageCard,
    NoteType,
    PartOfSpeech,
    SentencesCard,
    WordDefinition,
)


class TestGrammaticalInfo:
    """Tests for GrammaticalInfo."""

    def test_format_noun(self):
        """Test formatting noun grammatical info."""
        info = GrammaticalInfo(
            part_of_speech=PartOfSpeech.NOUN,
            gender=Gender.MASCULINE,
        )
        assert info.format() == "imenica, muški rod"

    def test_format_verb(self):
        """Test formatting verb grammatical info."""
        info = GrammaticalInfo(
            part_of_speech=PartOfSpeech.VERB,
            aspect=Aspect.IMPERFECTIVE,
        )
        assert info.format() == "glagol, nesvršeni"

    def test_format_adjective(self):
        """Test formatting adjective grammatical info."""
        info = GrammaticalInfo(part_of_speech=PartOfSpeech.ADJECTIVE)
        assert info.format() == "pridjev"

    def test_format_phrase(self):
        """Test formatting phrase grammatical info."""
        info = GrammaticalInfo(part_of_speech=PartOfSpeech.PHRASE)
        assert info.format() == "izraz"


class TestWordDefinition:
    """Tests for WordDefinition."""

    def test_format_cloze_noun(self):
        """Test formatting noun as cloze card."""
        definition = WordDefinition(
            canonical_form="jabuka",
            grammatical_info=GrammaticalInfo(
                part_of_speech=PartOfSpeech.NOUN,
                gender=Gender.FEMININE,
            ),
            definition="voće okruglog oblika",
        )

        result = definition.format_cloze()
        assert "{{c1::jabuka}}" in result
        assert "(imenica, ženski rod)" in result
        assert "– voće okruglog oblika" in result

    def test_format_cloze_verb(self):
        """Test formatting verb as cloze card."""
        definition = WordDefinition(
            canonical_form="govoriti",
            grammatical_info=GrammaticalInfo(
                part_of_speech=PartOfSpeech.VERB,
                aspect=Aspect.IMPERFECTIVE,
            ),
            definition="izražavati se riječima",
        )

        result = definition.format_cloze()
        assert "{{c1::govoriti}}" in result
        assert "(glagol, nesvršeni)" in result


class TestExampleSentence:
    """Tests for ExampleSentence."""

    def test_format_with_single_cloze(self):
        """Test formatting with single word form."""
        sentence = ExampleSentence(
            sentence="Jabuka je pala sa drveta.",
            word_forms=["Jabuka"],
        )

        result = sentence.format_with_cloze()
        assert "{{c1::Jabuka}}" in result
        assert "je pala sa drveta" in result

    def test_format_with_multiple_forms(self):
        """Test formatting with multiple word forms."""
        sentence = ExampleSentence(
            sentence="Kupio sam jabuku i jabuka je bila slatka.",
            word_forms=["jabuku", "jabuka"],
        )

        result = sentence.format_with_cloze()
        assert "{{c1::jabuku}}" in result
        assert "{{c1::jabuka}}" in result

    def test_preserves_case(self):
        """Test that case is preserved in cloze."""
        sentence = ExampleSentence(
            sentence="JABUKA je velika.",
            word_forms=["JABUKA"],
        )

        result = sentence.format_with_cloze()
        assert "{{c1::JABUKA}}" in result


class TestSentencesCard:
    """Tests for SentencesCard."""

    def test_format_cloze(self):
        """Test formatting multiple sentences as cloze card."""
        card = SentencesCard(
            sentences=[
                ExampleSentence("Prva rečenica.", ["Prva"]),
                ExampleSentence("Druga rečenica.", ["Druga"]),
                ExampleSentence("Treća rečenica.", ["Treća"]),
            ]
        )

        result = card.format_cloze()
        assert "1." in result
        assert "2." in result
        assert "3." in result
        assert "<br>" in result
        assert "{{c1::Prva}}" in result

    def test_exactly_three_sentences(self):
        """Test that output contains exactly 3 numbered sentences."""
        card = SentencesCard(
            sentences=[
                ExampleSentence("A.", ["A"]),
                ExampleSentence("B.", ["B"]),
                ExampleSentence("C.", ["C"]),
            ]
        )

        result = card.format_cloze()
        assert result.count("<br>") == 2  # Two separators for three sentences


class TestImageCard:
    """Tests for ImageCard."""

    def test_format_front(self):
        """Test formatting image card front."""
        card = ImageCard(
            image_filename="test_abc123.png",
            canonical_form="test",
        )

        assert card.format_front() == '<img src="test_abc123.png">'

    def test_format_back(self):
        """Test formatting image card back."""
        card = ImageCard(
            image_filename="jabuka_abc123.png",
            canonical_form="jabuka",
        )

        assert card.format_back() == "jabuka"


class TestNoteType:
    """Tests for NoteType enum."""

    def test_cloze_value(self):
        """Test Cloze note type value."""
        assert NoteType.CLOZE.value == "Cloze"

    def test_basic_reversed_value(self):
        """Test Basic reversed note type value."""
        assert NoteType.BASIC_REVERSED.value == "Basic (and reversed card)"
