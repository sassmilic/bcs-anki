"""Data models for BCS-Anki flashcard generation."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class NoteType(str, Enum):
    """Anki note types used for card generation."""

    CLOZE = "Cloze"
    BASIC_REVERSED = "Basic (and reversed card)"


class CardType(str, Enum):
    """Types of cards generated for each word."""

    DEFINITION = "definition"
    SENTENCES = "sentences"
    IMAGE = "image"


class PartOfSpeech(str, Enum):
    """Parts of speech in BCS."""

    NOUN = "imenica"
    VERB = "glagol"
    ADJECTIVE = "pridjev"
    ADVERB = "prilog"
    PHRASE = "izraz"
    IDIOM = "fraza"


class Gender(str, Enum):
    """Grammatical genders in BCS."""

    MASCULINE = "muški rod"
    FEMININE = "ženski rod"
    NEUTER = "srednji rod"


class Aspect(str, Enum):
    """Verb aspects in BCS."""

    PERFECTIVE = "svršeni"
    IMPERFECTIVE = "nesvršeni"
    BIASPECTUAL = "dvovidni"


@dataclass
class GrammaticalInfo:
    """Grammatical information about a word."""

    part_of_speech: PartOfSpeech
    gender: Optional[Gender] = None
    aspect: Optional[Aspect] = None

    def format(self) -> str:
        """Format grammatical info for display."""
        parts = [self.part_of_speech.value]
        if self.gender:
            parts.append(self.gender.value)
        if self.aspect:
            parts.append(self.aspect.value)
        return ", ".join(parts)


@dataclass
class WordDefinition:
    """Definition data for a word."""

    canonical_form: str
    grammatical_info: GrammaticalInfo
    definition: str

    def format_cloze(self) -> str:
        """Format as a cloze deletion card."""
        return (
            f"{{{{c1::{self.canonical_form}}}}} "
            f"({self.grammatical_info.format()})<br>– {self.definition}"
        )


@dataclass
class ExampleSentence:
    """An example sentence with the target word."""

    sentence: str
    word_forms: list[str] = field(default_factory=list)

    def format_with_cloze(self) -> str:
        """Format the sentence with cloze deletions for all word forms."""
        result = self.sentence
        for form in self.word_forms:
            # Replace each form with cloze deletion (case-insensitive)
            import re

            pattern = re.compile(re.escape(form), re.IGNORECASE)
            result = pattern.sub(f"{{{{c1::{form}}}}}", result)
        return result


@dataclass
class SentencesCard:
    """Three example sentences for a word."""

    sentences: list[ExampleSentence]

    def format_cloze(self) -> str:
        """Format all sentences as a single cloze card."""
        formatted = []
        for i, sentence in enumerate(self.sentences, 1):
            formatted.append(f"{i}. {sentence.format_with_cloze()}")
        return "<br>".join(formatted)


@dataclass
class ImageCard:
    """Image card data."""

    image_filename: str
    canonical_form: str

    def format_front(self) -> str:
        """Format the front of the card (image)."""
        return f'<img src="{self.image_filename}">'

    def format_back(self) -> str:
        """Format the back of the card (word)."""
        return self.canonical_form


@dataclass
class ImageGenerationResult:
    """Result of image generation or fetching."""

    filename: str
    filepath: str
    prompt: Optional[str] = None
    source: str = "ai"  # "ai" or "stock"
    source_url: Optional[str] = None


@dataclass
class WordCards:
    """All generated cards for a single word."""

    original_word: str
    canonical_form: str
    definition_card: WordDefinition
    sentences_card: SentencesCard
    image_card: ImageCard
    image_result: ImageGenerationResult


@dataclass
class ProcessingResult:
    """Result of processing a single word."""

    word: str
    success: bool
    cards: Optional[WordCards] = None
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class ProgressState:
    """State of processing progress for resume functionality."""

    input_file: str
    total_words: int
    completed_words: list[str] = field(default_factory=list)
    failed_words: list[str] = field(default_factory=list)
    last_updated: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "input_file": self.input_file,
            "total_words": self.total_words,
            "completed_words": self.completed_words,
            "failed_words": self.failed_words,
            "last_updated": self.last_updated.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ProgressState":
        """Create from dictionary."""
        return cls(
            input_file=data["input_file"],
            total_words=data["total_words"],
            completed_words=data.get("completed_words", []),
            failed_words=data.get("failed_words", []),
            last_updated=datetime.fromisoformat(data["last_updated"]),
        )
