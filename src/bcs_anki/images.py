"""Image generation and fetching for flashcards."""

import hashlib
import logging
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import httpx
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from .config import Settings
from .models import ImageGenerationResult

logger = logging.getLogger(__name__)


def generate_image_filename(word: str, content_hash: Optional[str] = None) -> str:
    """Generate a unique filename for an image.

    Args:
        word: The word the image represents
        content_hash: Optional hash to include for uniqueness

    Returns:
        Filename in format: word_hash.png
    """
    # Sanitize word for filename
    safe_word = "".join(c if c.isalnum() or c in "-_" else "_" for c in word.lower())
    safe_word = safe_word[:50]  # Limit length

    # Generate hash
    if content_hash:
        short_hash = content_hash[:6]
    else:
        # Generate hash from word and some randomness
        import time

        hash_input = f"{word}{time.time()}"
        short_hash = hashlib.md5(hash_input.encode()).hexdigest()[:6]

    return f"{safe_word}_{short_hash}.png"


class ImageGenerator:
    """Handles AI image generation using OpenAI's DALL-E."""

    def __init__(self, settings: Settings):
        """Initialize the image generator.

        Args:
            settings: Application settings
        """
        self.settings = settings
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.image_generation_model
        self.size = settings.image_size
        self.output_dir = Path(settings.temp_image_folder)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def generate(self, word: str, prompt: str) -> ImageGenerationResult:
        """Generate an image using DALL-E.

        Args:
            word: The word being visualized
            prompt: The detailed image prompt

        Returns:
            ImageGenerationResult with file information
        """
        logger.info(f"Generating AI image for '{word}' with prompt: {prompt[:100]}...")

        response = self.client.images.generate(
            model=self.model,
            prompt=prompt,
            size=self.size,
            quality="standard",
            n=1,
        )

        image_url = response.data[0].url
        if not image_url:
            raise ValueError("No image URL returned from API")

        # Download the image
        with httpx.Client() as client:
            img_response = client.get(image_url)
            img_response.raise_for_status()
            image_data = img_response.content

        # Generate filename with hash of image content
        content_hash = hashlib.md5(image_data).hexdigest()
        filename = generate_image_filename(word, content_hash)
        filepath = self.output_dir / filename

        # Save the image
        with open(filepath, "wb") as f:
            f.write(image_data)

        logger.info(f"Saved AI-generated image to {filepath}")

        return ImageGenerationResult(
            filename=filename,
            filepath=str(filepath),
            prompt=prompt,
            source="ai",
        )


class StockImageFetcher:
    """Handles fetching stock images from various APIs."""

    def __init__(self, settings: Settings):
        """Initialize the stock image fetcher.

        Args:
            settings: Application settings
        """
        self.settings = settings
        self.api = settings.stock_image_api.lower()
        self.api_key = settings.stock_image_api_key
        self.output_dir = Path(settings.temp_image_folder)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def fetch(self, word: str, search_term: str) -> Optional[ImageGenerationResult]:
        """Fetch a stock image for the given search term.

        Args:
            word: The original BCS word
            search_term: The English search term

        Returns:
            ImageGenerationResult if successful, None if no suitable image found
        """
        logger.info(f"Fetching stock image for '{word}' (search: '{search_term}')")

        if self.api == "unsplash":
            return self._fetch_unsplash(word, search_term)
        elif self.api == "pexels":
            return self._fetch_pexels(word, search_term)
        elif self.api == "pixabay":
            return self._fetch_pixabay(word, search_term)
        else:
            logger.warning(f"Unknown stock image API: {self.api}")
            return None

    def _fetch_unsplash(self, word: str, search_term: str) -> Optional[ImageGenerationResult]:
        """Fetch from Unsplash API."""
        if not self.api_key:
            logger.warning("Unsplash API key not configured")
            return None

        url = "https://api.unsplash.com/search/photos"
        params = {
            "query": search_term,
            "per_page": 1,
            "orientation": "squarish",
        }
        headers = {"Authorization": f"Client-ID {self.api_key}"}

        with httpx.Client() as client:
            response = client.get(url, params=params, headers=headers)
            response.raise_for_status()
            data = response.json()

        if not data.get("results"):
            logger.info(f"No Unsplash results for '{search_term}'")
            return None

        image_data = data["results"][0]
        image_url = image_data["urls"]["regular"]
        source_url = image_data["links"]["html"]

        return self._download_and_save(word, image_url, source_url)

    def _fetch_pexels(self, word: str, search_term: str) -> Optional[ImageGenerationResult]:
        """Fetch from Pexels API."""
        if not self.api_key:
            logger.warning("Pexels API key not configured")
            return None

        url = "https://api.pexels.com/v1/search"
        params = {
            "query": search_term,
            "per_page": 1,
        }
        headers = {"Authorization": self.api_key}

        with httpx.Client() as client:
            response = client.get(url, params=params, headers=headers)
            response.raise_for_status()
            data = response.json()

        if not data.get("photos"):
            logger.info(f"No Pexels results for '{search_term}'")
            return None

        photo = data["photos"][0]
        image_url = photo["src"]["large"]
        source_url = photo["url"]

        return self._download_and_save(word, image_url, source_url)

    def _fetch_pixabay(self, word: str, search_term: str) -> Optional[ImageGenerationResult]:
        """Fetch from Pixabay API."""
        if not self.api_key:
            logger.warning("Pixabay API key not configured")
            return None

        url = "https://pixabay.com/api/"
        params = {
            "key": self.api_key,
            "q": search_term,
            "per_page": 3,
            "image_type": "photo",
        }

        with httpx.Client() as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

        if not data.get("hits"):
            logger.info(f"No Pixabay results for '{search_term}'")
            return None

        hit = data["hits"][0]
        image_url = hit["largeImageURL"]
        source_url = hit["pageURL"]

        return self._download_and_save(word, image_url, source_url)

    def _download_and_save(
        self, word: str, image_url: str, source_url: str
    ) -> ImageGenerationResult:
        """Download an image and save it locally.

        Args:
            word: The BCS word
            image_url: URL to download the image from
            source_url: Attribution URL

        Returns:
            ImageGenerationResult with file information
        """
        with httpx.Client() as client:
            response = client.get(image_url)
            response.raise_for_status()
            image_data = response.content

        # Generate filename
        content_hash = hashlib.md5(image_data).hexdigest()
        filename = generate_image_filename(word, content_hash)
        filepath = self.output_dir / filename

        # Save the image
        with open(filepath, "wb") as f:
            f.write(image_data)

        logger.info(f"Saved stock image to {filepath}")

        return ImageGenerationResult(
            filename=filename,
            filepath=str(filepath),
            prompt=None,
            source="stock",
            source_url=source_url,
        )


class ImageService:
    """High-level service for obtaining images for words."""

    def __init__(self, settings: Settings):
        """Initialize the image service.

        Args:
            settings: Application settings
        """
        self.settings = settings
        self.generator = ImageGenerator(settings)
        self.stock_fetcher = StockImageFetcher(settings)

    def get_image(
        self,
        word: str,
        image_type: str,
        english_translation: str,
        ai_prompt: Optional[str] = None,
    ) -> ImageGenerationResult:
        """Get an image for a word, either from stock or AI generation.

        Args:
            word: The BCS word
            image_type: Either "stock" or "ai"
            english_translation: English translation for stock search
            ai_prompt: Prompt for AI generation (required if image_type is "ai")

        Returns:
            ImageGenerationResult with the image
        """
        if image_type == "stock":
            # Try stock image first
            result = self.stock_fetcher.fetch(word, english_translation)
            if result:
                return result
            # Fall back to AI if stock fails
            logger.info(f"Stock image not found for '{word}', falling back to AI generation")

        # AI generation
        if not ai_prompt:
            ai_prompt = f"A clear, memorable visual representation of the concept '{english_translation}'"

        return self.generator.generate(word, ai_prompt)

    def copy_to_anki_media(self, source_path: str, anki_media_folder: str) -> bool:
        """Copy an image to the Anki media folder.

        Args:
            source_path: Path to the source image
            anki_media_folder: Path to Anki's collection.media folder

        Returns:
            True if successful
        """
        import shutil

        source = Path(source_path)
        dest_folder = Path(anki_media_folder)

        if not source.exists():
            logger.error(f"Source image not found: {source_path}")
            return False

        if not dest_folder.exists():
            logger.error(f"Anki media folder not found: {anki_media_folder}")
            return False

        dest = dest_folder / source.name
        shutil.copy2(source, dest)
        logger.info(f"Copied {source.name} to Anki media folder")
        return True
