"""Dialect conversion for BCS (ekavian to ijekavian)."""

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class ConversionResult:
    """Result of dialect conversion."""

    original: str
    converted: str
    was_converted: bool
    conversions_made: list[tuple[str, str]]  # List of (original, replacement) pairs


# Common ekavian to ijekavian word mappings
# These are exceptions or words that don't follow simple rules
EKAVIAN_TO_IJEKAVIAN_WORDS: dict[str, str] = {
    # Common words with e -> ije
    "mleko": "mlijeko",
    "reka": "rijeka",
    "vreme": "vrijeme",
    "vera": "vjera",
    "mesto": "mjesto",
    "pesma": "pjesma",
    "zvezda": "zvijezda",
    "cvet": "cvijet",
    "sneg": "snijeg",
    "belo": "bijelo",
    "bela": "bijela",
    "beli": "bijeli",
    "dete": "dijete",
    "deca": "djeca",
    "lepo": "lijepo",
    "lepa": "lijepa",
    "lepi": "lijepi",
    "lep": "lijep",
    "svet": "svijet",
    "sveća": "svijeća",
    "vek": "vijek",
    "vetar": "vjetar",
    "lek": "lijek",
    "levo": "lijevo",
    "smeh": "smijeh",
    "greh": "grijeh",
    "oreh": "orah",  # Exception: not ijekavian conversion
    "telo": "tijelo",
    "delo": "djelo",
    "sedeti": "sjediti",
    "sesti": "sjesti",
    "sedeo": "sjedio",
    "sedela": "sjedila",
    "hteti": "htjeti",
    "voleti": "voljeti",
    "leteti": "letjeti",
    "videti": "vidjeti",
    "živeti": "živjeti",
    "trpeti": "trpjeti",
    "smeti": "smjeti",
    "mera": "mjera",
    "vera": "vjera",
    "pena": "pjena",
    "sena": "sijena",
    "sreda": "srijeda",
    "cena": "cijena",
    "stena": "stijena",
    "promena": "promjena",
    "nedelja": "nedjelja",
    "koleno": "koljeno",
    "seme": "sjeme",
    "BreG": "brijeg",
    "breg": "brijeg",
    "drvo": "drvo",  # No change - doesn't have yat
    "preki": "prijeki",
    "reč": "riječ",
    "rečnik": "rječnik",
    "rečenica": "rečenica",  # Exception
    "secati": "sjećati",
    "sećanje": "sjećanje",
    "secanje": "sjećanje",
    "osećaj": "osjećaj",
    "besan": "bijesan",
    "besna": "bijesna",
    "bes": "bijes",
    "devojka": "djevojka",
    "devica": "djevica",
    "dever": "djever",
    "medved": "medvjed",
    "pred": "pred",  # No change
    "preko": "preko",  # No change
    "pre": "prije",
    "posle": "poslije",
    "ovde": "ovdje",
    "onde": "ondje",
    "gde": "gdje",
    "negde": "negdje",
    "svuda": "svuda",  # No change
    "nigde": "nigdje",
    "zena": "žena",  # Just a note - zena doesn't have yat
    "senica": "sjenica",
    "pesnicki": "pjesnički",
    "pesnik": "pjesnik",
    "pevati": "pjevati",
    "pevač": "pjevač",
    "pevanje": "pjevanje",
    "svet": "svijet",
    "svetlo": "svjetlo",
    "svetlost": "svjetlost",
    "poslednji": "posljednji",
    "potreba": "potreba",  # No change - tre- stays tre-
    "sreća": "sreća",  # No change
    "sredina": "sredina",  # No change - different etymology
    "strela": "strijela",
    "rep": "rep",  # No change - not yat
    "repa": "repa",  # No change
    "leti": "ljeti",
    "leto": "ljeto",
    "letnji": "ljetni",
    "letovanje": "ljetovanje",
    "cvece": "cvijeće",
    "mlecni": "mliječni",
    "mlečni": "mliječni",
    "slepac": "slijepac",
    "slep": "slijep",
    "slepa": "slijepa",
    "slepo": "slijepo",
}

# Patterns for e -> ije conversion (long yat)
# These patterns help identify where 'e' should become 'ije'
LONG_YAT_PATTERNS: list[tuple[str, str]] = [
    # Verb infinitives ending in -eti -> -jeti
    (r"(\w+)eti$", r"\1jeti"),
    # Nouns/adjectives with -e- in root becoming -ije-
    (r"^sn(e)g", "snijeg"),
    (r"^cv(e)t", "cvijet"),
    (r"^sv(e)t", "svijet"),
]

# Patterns for e -> je conversion (short yat)
SHORT_YAT_PATTERNS: list[tuple[str, str]] = [
    # Past participles
    (r"(\w+)eo$", r"\1io"),  # e.g., video -> vidio, but this is ijekavian form
    (r"(\w+)ela$", r"\1jela"),
    (r"(\w+)eli$", r"\1jeli"),
    (r"(\w+)ele$", r"\1jele"),
]


def is_likely_ekavian(word: str) -> bool:
    """Check if a word is likely in ekavian dialect.

    Args:
        word: The word to check

    Returns:
        True if the word appears to be ekavian
    """
    word_lower = word.lower()

    # Check if it's in our known ekavian words
    if word_lower in EKAVIAN_TO_IJEKAVIAN_WORDS:
        return True

    # Check for common ekavian patterns
    ekavian_patterns = [
        r"^mleko",
        r"^reka",
        r"^vreme",
        r"belo$",
        r"lepo$",
        r"dete$",
        r"sneg$",
        r"cvet$",
        r"pesm",
        r"zvezd",
        r"svet$",
        r"^pre[^d]",  # pre- prefix but not pred
        r"gde$",
        r"ovde$",
        r"onde$",
        r"negde$",
        r"nigde$",
    ]

    for pattern in ekavian_patterns:
        if re.search(pattern, word_lower):
            return True

    return False


def convert_ekavian_to_ijekavian(word: str) -> ConversionResult:
    """Convert a word from ekavian to ijekavian dialect.

    Args:
        word: The word to convert

    Returns:
        ConversionResult with original and converted forms
    """
    word_lower = word.lower()
    conversions: list[tuple[str, str]] = []

    # First check dictionary of known words
    if word_lower in EKAVIAN_TO_IJEKAVIAN_WORDS:
        converted = EKAVIAN_TO_IJEKAVIAN_WORDS[word_lower]
        # Preserve original capitalization
        if word[0].isupper():
            converted = converted[0].upper() + converted[1:]
        if word.isupper():
            converted = converted.upper()

        return ConversionResult(
            original=word,
            converted=converted,
            was_converted=True,
            conversions_made=[(word, converted)],
        )

    # If not in dictionary and doesn't look ekavian, return unchanged
    if not is_likely_ekavian(word):
        return ConversionResult(
            original=word,
            converted=word,
            was_converted=False,
            conversions_made=[],
        )

    # Try pattern-based conversion (simplified)
    converted = word
    converted_lower = word_lower

    # Simple replacements for common patterns
    simple_replacements = [
        ("mleko", "mlijeko"),
        ("reka", "rijeka"),
        ("vreme", "vrijeme"),
        ("pesm", "pjesm"),
        ("zvezd", "zvijezd"),
        ("cvet", "cvijet"),
        ("sneg", "snijeg"),
        ("svet", "svijet"),
    ]

    for ek, ij in simple_replacements:
        if ek in converted_lower:
            # Find position and preserve case
            idx = converted_lower.find(ek)
            original_segment = converted[idx : idx + len(ek)]
            new_segment = ij
            # Try to preserve case pattern
            if original_segment[0].isupper():
                new_segment = new_segment[0].upper() + new_segment[1:]
            converted = converted[:idx] + new_segment + converted[idx + len(ek) :]
            converted_lower = converted.lower()
            conversions.append((original_segment, new_segment))

    # Handle pre- -> prije- (but not pred)
    if converted_lower.startswith("pre") and not converted_lower.startswith("pred"):
        if len(converted_lower) > 3 and converted_lower[3] not in "dtp":
            old_prefix = converted[:3]
            new_prefix = "prije" if converted[0].islower() else "Prije"
            converted = new_prefix + converted[3:]
            conversions.append((old_prefix, new_prefix))

    # Handle location adverbs
    adverb_replacements = [
        ("gde", "gdje"),
        ("ovde", "ovdje"),
        ("onde", "ondje"),
        ("negde", "negdje"),
        ("nigde", "nigdje"),
    ]

    for ek, ij in adverb_replacements:
        if converted_lower == ek:
            converted = ij if converted[0].islower() else ij.capitalize()
            conversions.append((word, converted))

    was_converted = converted.lower() != word_lower

    return ConversionResult(
        original=word,
        converted=converted,
        was_converted=was_converted,
        conversions_made=conversions,
    )


def normalize_to_ijekavian(text: str) -> tuple[str, list[ConversionResult]]:
    """Normalize a text to ijekavian dialect.

    Args:
        text: Text that may contain ekavian words

    Returns:
        Tuple of (normalized text, list of conversion results)
    """
    words = re.findall(r"\b[\w]+\b", text)
    all_conversions: list[ConversionResult] = []
    result = text

    for word in words:
        conversion = convert_ekavian_to_ijekavian(word)
        if conversion.was_converted:
            all_conversions.append(conversion)
            # Replace in text (case-sensitive)
            result = result.replace(word, conversion.converted)

    return result, all_conversions


def get_canonical_form_hints(word: str) -> dict[str, str]:
    """Get hints for canonical form based on word ending.

    Args:
        word: The input word

    Returns:
        Dictionary with hints about the word's grammatical properties
    """
    hints = {}
    word_lower = word.lower()

    # Verb detection (infinitives end in -ti or -ći)
    if word_lower.endswith(("ti", "ći")):
        hints["likely_pos"] = "verb"
        hints["canonical_note"] = "Already in infinitive form"

    # Noun endings (common patterns)
    elif word_lower.endswith(("ost", "stvo", "nje", "anje", "enje")):
        hints["likely_pos"] = "noun"
        hints["canonical_note"] = "Abstract noun, likely feminine or neuter"

    elif word_lower.endswith("a") and not word_lower.endswith(("ta", "sta")):
        hints["likely_pos"] = "noun_or_adj"
        hints["canonical_note"] = "Could be feminine noun or adjective"

    elif word_lower.endswith(("ak", "ik", "ar", "er")):
        hints["likely_pos"] = "noun"
        hints["canonical_note"] = "Likely masculine noun"

    # Adjective endings
    elif word_lower.endswith(("ski", "ški", "čki", "ni", "an", "en")):
        hints["likely_pos"] = "adjective"
        hints["canonical_note"] = "Likely adjective"

    return hints
