"""LLM integration for generating definitions, sentences, and image prompts."""

import json
import logging
from typing import Optional

from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from .config import Settings
from .models import (
    Aspect,
    ExampleSentence,
    Gender,
    GrammaticalInfo,
    PartOfSpeech,
    SentencesCard,
    WordDefinition,
)

logger = logging.getLogger(__name__)

# System prompts for different tasks
DEFINITION_SYSTEM_PROMPT = """Ti si stručnjak za bosanski/hrvatski/srpski jezik (ijekavski dijalekt).
Tvoj zadatak je da generišeš definicije riječi i gramatičke informacije.

PRAVILA:
1. Sve definicije MORAJU biti na ijekavskom dijalektu (npr. "mlijeko" ne "mleko", "vrijeme" ne "vreme")
2. Definicija treba biti jasna, koncizna i obuhvatiti sva glavna značenja riječi
3. Za gramatičke informacije koristi sljedeće termine:
   - Vrste riječi: imenica, glagol, pridjev, prilog, izraz, fraza
   - Rod: muški rod, ženski rod, srednji rod
   - Vid glagola: svršeni, nesvršeni, dvovidni

Odgovori ISKLJUČIVO u JSON formatu."""

SENTENCES_SYSTEM_PROMPT = """Ti si stručnjak za bosanski/hrvatski/srpski jezik (ijekavski dijalekt).
Tvoj zadatak je da generišeš primjere rečenica koje pokazuju upotrebu riječi.

PRAVILA:
1. Sve rečenice MORAJU biti na ijekavskom dijalektu
2. Generiši TAČNO 3 rečenice
3. Rečenice treba da:
   - Pokazuju različita značenja riječi (ako ih ima više)
   - Koriste različite gramatičke oblike riječi (padeži, lica, vremena)
   - Budu prirodne i realistične - kakve bi izvorni govornik koristio
4. Za svaku rečenicu navedi koje oblike ciljne riječi sadrži

Odgovori ISKLJUČIVO u JSON formatu."""

IMAGE_DECISION_SYSTEM_PROMPT = """You are an expert at categorizing words for visual representation.
Your task is to decide whether a word should be represented by a stock photo or an AI-generated image.

RULES for STOCK PHOTO:
- Concrete, physical objects that can be photographed clearly
- Common items, animals, plants, places
- Examples: apple, chair, dog, house, mountain, car

RULES for AI GENERATION:
- Abstract concepts, emotions, or states
- Verbs and actions (especially complex ones)
- Idioms, phrases, or expressions
- Metaphorical or figurative meanings
- Words that require creative interpretation
- Examples: enthusiasm, to behave, "on the tip of one's tongue", dreamer

Respond ONLY with a JSON object."""

IMAGE_PROMPT_SYSTEM_PROMPT = """You are an expert at creating detailed image generation prompts.
Your task is to create a prompt for DALL-E that visually captures the essence of a word or phrase.

RULES:
1. The prompt should be detailed and specific
2. Choose an appropriate visual style based on the word type:
   - Verbs/actions: Consider comic strip, sequential art, or dynamic illustration
   - Abstract nouns: Consider abstract art, surrealist, or conceptual illustration
   - Emotions: Consider expressive, painterly, or symbolic styles
   - Idioms/phrases: Consider creative visual metaphors
3. The image should be memorable and help learners remember the word
4. NEVER include text in the image
5. Avoid ambiguous or confusing compositions
6. Consider cultural context for BCS/Balkan words

Respond ONLY with a JSON object containing the prompt."""


class LLMClient:
    """Client for LLM-based text generation."""

    def __init__(self, settings: Settings):
        """Initialize the LLM client.

        Args:
            settings: Application settings
        """
        self.settings = settings
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.llm_model

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _call_llm(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.7,
    ) -> str:
        """Make a call to the LLM.

        Args:
            system_prompt: System prompt for the model
            user_prompt: User prompt with the specific request
            temperature: Sampling temperature

        Returns:
            The model's response text
        """
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content or ""

    def generate_definition(self, word: str) -> WordDefinition:
        """Generate a definition for a word.

        Args:
            word: The word to define (should be in ijekavian)

        Returns:
            WordDefinition with canonical form, grammatical info, and definition
        """
        user_prompt = f"""Generiši definiciju za riječ: "{word}"

Odgovori u sljedećem JSON formatu:
{{
    "canonical_form": "kanonski oblik riječi (infinitiv za glagole, nominativ jednine za imenice, muški rod jednine za pridjeve)",
    "part_of_speech": "imenica|glagol|pridjev|prilog|izraz|fraza",
    "gender": "muški rod|ženski rod|srednji rod|null",
    "aspect": "svršeni|nesvršeni|dvovidni|null",
    "definition": "definicija na ijekavskom dijalektu, bez navođenja kanonskog oblika"
}}"""

        response = self._call_llm(DEFINITION_SYSTEM_PROMPT, user_prompt, temperature=0.3)
        data = json.loads(response)

        # Parse part of speech
        pos_mapping = {
            "imenica": PartOfSpeech.NOUN,
            "glagol": PartOfSpeech.VERB,
            "pridjev": PartOfSpeech.ADJECTIVE,
            "prilog": PartOfSpeech.ADVERB,
            "izraz": PartOfSpeech.PHRASE,
            "fraza": PartOfSpeech.IDIOM,
        }
        pos = pos_mapping.get(data.get("part_of_speech", "").lower(), PartOfSpeech.NOUN)

        # Parse gender
        gender_mapping = {
            "muški rod": Gender.MASCULINE,
            "ženski rod": Gender.FEMININE,
            "srednji rod": Gender.NEUTER,
        }
        gender = gender_mapping.get(data.get("gender")) if data.get("gender") else None

        # Parse aspect
        aspect_mapping = {
            "svršeni": Aspect.PERFECTIVE,
            "nesvršeni": Aspect.IMPERFECTIVE,
            "dvovidni": Aspect.BIASPECTUAL,
        }
        aspect = aspect_mapping.get(data.get("aspect")) if data.get("aspect") else None

        grammatical_info = GrammaticalInfo(
            part_of_speech=pos,
            gender=gender,
            aspect=aspect,
        )

        return WordDefinition(
            canonical_form=data.get("canonical_form", word),
            grammatical_info=grammatical_info,
            definition=data.get("definition", ""),
        )

    def generate_sentences(self, word: str, definition: WordDefinition) -> SentencesCard:
        """Generate example sentences for a word.

        Args:
            word: The word to create sentences for
            definition: The word's definition for context

        Returns:
            SentencesCard with three example sentences
        """
        user_prompt = f"""Generiši 3 primjera rečenica za riječ: "{word}"

Kontekst:
- Kanonski oblik: {definition.canonical_form}
- Vrsta riječi: {definition.grammatical_info.format()}
- Definicija: {definition.definition}

Odgovori u sljedećem JSON formatu:
{{
    "sentences": [
        {{
            "sentence": "Prva rečenica sa riječju u nekom obliku.",
            "word_forms": ["oblik1"]
        }},
        {{
            "sentence": "Druga rečenica sa riječju u drugom obliku.",
            "word_forms": ["oblik2"]
        }},
        {{
            "sentence": "Treća rečenica sa riječju u trećem obliku.",
            "word_forms": ["oblik3"]
        }}
    ]
}}

VAŽNO: word_forms treba sadržavati TAČAN oblik riječi kako se pojavljuje u rečenici."""

        response = self._call_llm(SENTENCES_SYSTEM_PROMPT, user_prompt, temperature=0.7)
        data = json.loads(response)

        sentences = []
        for sent_data in data.get("sentences", [])[:3]:
            sentences.append(
                ExampleSentence(
                    sentence=sent_data.get("sentence", ""),
                    word_forms=sent_data.get("word_forms", []),
                )
            )

        # Ensure we have exactly 3 sentences
        while len(sentences) < 3:
            sentences.append(
                ExampleSentence(
                    sentence=f"Primjer rečenice sa riječi {word}.",
                    word_forms=[word],
                )
            )

        return SentencesCard(sentences=sentences[:3])

    def decide_image_type(self, word: str, definition: WordDefinition) -> tuple[str, str]:
        """Decide whether to use stock image or AI generation.

        Args:
            word: The word to visualize
            definition: The word's definition for context

        Returns:
            Tuple of (image_type, english_translation)
            image_type is either "stock" or "ai"
        """
        user_prompt = f"""Decide how to visually represent this word:

Word: {word}
Canonical form: {definition.canonical_form}
Part of speech: {definition.grammatical_info.format()}
Definition (in BCS): {definition.definition}

Respond with a JSON object:
{{
    "image_type": "stock" or "ai",
    "english_translation": "English translation of the word for stock image search",
    "reasoning": "Brief explanation of your decision"
}}"""

        response = self._call_llm(IMAGE_DECISION_SYSTEM_PROMPT, user_prompt, temperature=0.2)
        data = json.loads(response)

        image_type = data.get("image_type", "ai")
        english_translation = data.get("english_translation", word)

        logger.info(
            f"Image type decision for '{word}': {image_type} "
            f"(translation: {english_translation}, reason: {data.get('reasoning', 'N/A')})"
        )

        return image_type, english_translation

    def generate_image_prompt(self, word: str, definition: WordDefinition) -> str:
        """Generate a detailed image prompt for AI image generation.

        Args:
            word: The word to visualize
            definition: The word's definition for context

        Returns:
            Detailed image prompt for DALL-E
        """
        user_prompt = f"""Create a detailed image generation prompt for this word:

Word: {word}
Canonical form: {definition.canonical_form}
Part of speech: {definition.grammatical_info.format()}
Definition (in BCS): {definition.definition}

The image should visually capture the essence of this word in a memorable way.
Consider the cultural context - this is a Balkan/South Slavic word.

Respond with a JSON object:
{{
    "prompt": "Detailed image prompt for DALL-E (in English)",
    "style": "Chosen visual style",
    "rationale": "Why this approach will help learners remember the word"
}}"""

        response = self._call_llm(IMAGE_PROMPT_SYSTEM_PROMPT, user_prompt, temperature=0.8)
        data = json.loads(response)

        prompt = data.get("prompt", f"A visual representation of the concept '{word}'")

        logger.info(
            f"Generated image prompt for '{word}': style={data.get('style', 'N/A')}, "
            f"rationale={data.get('rationale', 'N/A')}"
        )

        return prompt

    def translate_to_english(self, word: str) -> str:
        """Translate a BCS word to English.

        Args:
            word: The BCS word to translate

        Returns:
            English translation
        """
        user_prompt = f"""Translate this BCS (Bosnian/Croatian/Serbian) word to English:

Word: {word}

Respond with a JSON object:
{{
    "translation": "English translation (just the word or short phrase, no explanation)"
}}"""

        response = self._call_llm(
            "You are a BCS-English translator. Respond only with JSON.",
            user_prompt,
            temperature=0.1,
        )
        data = json.loads(response)
        return data.get("translation", word)
