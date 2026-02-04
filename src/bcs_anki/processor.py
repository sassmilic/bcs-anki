"""Main processor for word card generation."""

import logging
import time
from typing import Optional

from .config import Settings
from .csv_generator import AnkiCSVWriter
from .dialect import convert_ekavian_to_ijekavian
from .images import ImageService
from .llm import LLMClient
from .logging_config import log_image_prompt, log_word_processing
from .models import ImageCard, ProcessingResult, WordCards
from .progress import ProgressTracker

logger = logging.getLogger(__name__)


class WordProcessor:
    """Processes words and generates flashcards."""

    def __init__(self, settings: Settings):
        """Initialize the word processor.

        Args:
            settings: Application settings
        """
        self.settings = settings
        self.llm = LLMClient(settings)
        self.image_service = ImageService(settings)

    def process_word(self, word: str) -> ProcessingResult:
        """Process a single word and generate all cards.

        Args:
            word: The word to process

        Returns:
            ProcessingResult with generated cards or error
        """
        try:
            # Step 1: Dialect normalization
            log_word_processing(word, "dialect check")
            conversion = convert_ekavian_to_ijekavian(word)
            if conversion.was_converted:
                logger.info(
                    f"Converted '{word}' to ijekavian: '{conversion.converted}'"
                )
                word = conversion.converted

            # Step 2: Generate definition
            log_word_processing(word, "generating definition")
            definition = self.llm.generate_definition(word)
            log_word_processing(
                word,
                "definition generated",
                details=f"canonical: {definition.canonical_form}",
            )

            # Step 3: Generate sentences
            log_word_processing(word, "generating sentences")
            sentences = self.llm.generate_sentences(word, definition)
            log_word_processing(word, "sentences generated")

            # Step 4: Decide image type
            log_word_processing(word, "deciding image type")
            image_type, english_translation = self.llm.decide_image_type(word, definition)

            # Step 5: Generate image prompt if needed
            ai_prompt: Optional[str] = None
            if image_type == "ai":
                log_word_processing(word, "generating image prompt")
                ai_prompt = self.llm.generate_image_prompt(word, definition)
                log_image_prompt(word, ai_prompt)

            # Step 6: Get image
            log_word_processing(word, f"getting image ({image_type})")
            image_result = self.image_service.get_image(
                word=definition.canonical_form,
                image_type=image_type,
                english_translation=english_translation,
                ai_prompt=ai_prompt,
            )
            log_word_processing(
                word,
                "image obtained",
                details=f"file: {image_result.filename}",
            )

            # Step 7: Create image card
            image_card = ImageCard(
                image_filename=image_result.filename,
                canonical_form=definition.canonical_form,
            )

            # Assemble all cards
            cards = WordCards(
                original_word=word,
                canonical_form=definition.canonical_form,
                definition_card=definition,
                sentences_card=sentences,
                image_card=image_card,
                image_result=image_result,
            )

            log_word_processing(word, "complete", details="all cards generated")
            return ProcessingResult(word=word, success=True, cards=cards)

        except Exception as e:
            logger.exception(f"Error processing word '{word}'")
            log_word_processing(word, "failed", success=False, details=str(e))
            return ProcessingResult(word=word, success=False, error=str(e))


def process_words(
    words: list[str],
    settings: Settings,
    output_path: str,
    progress_tracker: ProgressTracker,
    dry_run: bool = False,
) -> tuple[int, int, list[str]]:
    """Process a list of words and generate flashcards.

    Args:
        words: List of words to process
        settings: Application settings
        output_path: Path to output CSV file
        progress_tracker: Progress tracker for resume functionality
        dry_run: If True, don't make API calls

    Returns:
        Tuple of (successful_count, failed_count, failed_words)
    """
    processor = WordProcessor(settings)
    successful = 0
    failed = 0
    failed_words: list[str] = []

    # Get words that still need processing
    remaining_words = progress_tracker.get_remaining_words()

    if not remaining_words:
        logger.info("All words already processed!")
        return 0, 0, []

    logger.info(f"Processing {len(remaining_words)} words...")

    with AnkiCSVWriter(output_path, tags=settings.tags) as csv_writer:
        for i, word in enumerate(remaining_words, 1):
            logger.info(f"[{i}/{len(remaining_words)}] Processing: {word}")

            if dry_run:
                logger.info(f"  [DRY RUN] Would process: {word}")
                continue

            result = processor.process_word(word)

            if result.success and result.cards:
                csv_writer.write_word_cards(result.cards)
                progress_tracker.mark_completed(word)
                successful += 1
            else:
                progress_tracker.mark_failed(word)
                failed += 1
                failed_words.append(word)
                logger.error(f"  Failed: {result.error}")

            # Rate limiting
            if i < len(remaining_words):
                time.sleep(settings.rate_limit_delay_seconds)

    return successful, failed, failed_words


def copy_images_to_anki(
    temp_folder: str,
    anki_media_folder: str,
) -> tuple[int, int]:
    """Copy all images from temp folder to Anki media folder.

    Args:
        temp_folder: Path to temporary images folder
        anki_media_folder: Path to Anki's collection.media folder

    Returns:
        Tuple of (copied_count, failed_count)
    """
    import shutil
    from pathlib import Path

    source_dir = Path(temp_folder)
    dest_dir = Path(anki_media_folder)

    if not source_dir.exists():
        logger.error(f"Source folder not found: {temp_folder}")
        return 0, 0

    if not dest_dir.exists():
        logger.error(f"Anki media folder not found: {anki_media_folder}")
        return 0, 0

    copied = 0
    failed = 0

    for image_file in source_dir.glob("*.png"):
        try:
            dest_path = dest_dir / image_file.name
            shutil.copy2(image_file, dest_path)
            copied += 1
            logger.debug(f"Copied: {image_file.name}")
        except Exception as e:
            failed += 1
            logger.error(f"Failed to copy {image_file.name}: {e}")

    logger.info(f"Copied {copied} images to Anki media folder")
    if failed:
        logger.warning(f"Failed to copy {failed} images")

    return copied, failed
