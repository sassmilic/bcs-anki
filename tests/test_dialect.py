"""Tests for dialect conversion (ekavian to ijekavian)."""

import pytest

from bcs_anki.dialect import (
    convert_ekavian_to_ijekavian,
    get_canonical_form_hints,
    is_likely_ekavian,
    normalize_to_ijekavian,
)


class TestIsLikelyEkavian:
    """Tests for ekavian detection."""

    def test_common_ekavian_words(self):
        """Test detection of common ekavian words."""
        ekavian_words = ["mleko", "reka", "vreme", "pesma", "zvezda"]
        for word in ekavian_words:
            assert is_likely_ekavian(word), f"'{word}' should be detected as ekavian"

    def test_ijekavian_words(self):
        """Test that ijekavian words are not detected as ekavian."""
        ijekavian_words = ["mlijeko", "rijeka", "vrijeme", "pjesma", "zvijezda"]
        for word in ijekavian_words:
            assert not is_likely_ekavian(word), f"'{word}' should not be detected as ekavian"

    def test_neutral_words(self):
        """Test words that are the same in both dialects."""
        neutral_words = ["kuća", "auto", "telefon", "kompjuter"]
        for word in neutral_words:
            assert not is_likely_ekavian(word), f"'{word}' should not be detected as ekavian"


class TestConvertEkavianToIjekavian:
    """Tests for ekavian to ijekavian conversion."""

    def test_simple_conversions(self):
        """Test simple word conversions."""
        conversions = [
            ("mleko", "mlijeko"),
            ("reka", "rijeka"),
            ("vreme", "vrijeme"),
            ("pesma", "pjesma"),
            ("sneg", "snijeg"),
            ("cvet", "cvijet"),
        ]
        for ekavian, expected in conversions:
            result = convert_ekavian_to_ijekavian(ekavian)
            assert result.converted == expected, f"'{ekavian}' should convert to '{expected}'"
            assert result.was_converted

    def test_preserves_capitalization(self):
        """Test that capitalization is preserved."""
        result = convert_ekavian_to_ijekavian("Mleko")
        assert result.converted == "Mlijeko"
        assert result.converted[0].isupper()

    def test_no_conversion_needed(self):
        """Test words that don't need conversion."""
        words = ["kuća", "auto", "mlijeko", "rijeka"]
        for word in words:
            result = convert_ekavian_to_ijekavian(word)
            assert result.converted == word
            assert not result.was_converted

    def test_location_adverbs(self):
        """Test conversion of location adverbs."""
        conversions = [
            ("gde", "gdje"),
            ("ovde", "ovdje"),
            ("onde", "ondje"),
            ("negde", "negdje"),
            ("nigde", "nigdje"),
        ]
        for ekavian, expected in conversions:
            result = convert_ekavian_to_ijekavian(ekavian)
            assert result.converted == expected


class TestNormalizeToIjekavian:
    """Tests for text normalization."""

    def test_normalize_sentence(self):
        """Test normalizing a sentence with ekavian words."""
        text = "Mleko je belo."
        normalized, conversions = normalize_to_ijekavian(text)
        assert "mlijeko" in normalized.lower()
        assert "bijelo" in normalized.lower()
        assert len(conversions) >= 2

    def test_preserves_non_ekavian(self):
        """Test that non-ekavian text is preserved."""
        text = "Kuća je velika."
        normalized, conversions = normalize_to_ijekavian(text)
        assert normalized == text
        assert len(conversions) == 0


class TestGetCanonicalFormHints:
    """Tests for canonical form hints."""

    def test_verb_detection(self):
        """Test detection of verbs (infinitives)."""
        hints = get_canonical_form_hints("govoriti")
        assert hints.get("likely_pos") == "verb"

        hints = get_canonical_form_hints("reći")
        assert hints.get("likely_pos") == "verb"

    def test_noun_patterns(self):
        """Test detection of noun patterns."""
        # Abstract nouns
        hints = get_canonical_form_hints("hrabrost")
        assert hints.get("likely_pos") == "noun"

        hints = get_canonical_form_hints("učenje")
        assert hints.get("likely_pos") == "noun"

    def test_adjective_patterns(self):
        """Test detection of adjective patterns."""
        hints = get_canonical_form_hints("hrvatski")
        assert hints.get("likely_pos") == "adjective"
