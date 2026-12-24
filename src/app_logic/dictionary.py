"""Word definition lookup service using NLTK WordNet with atomic JSON caching."""

import json
import os
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import nltk
from nltk.corpus import wordnet as wn

from src.app_logic.app_config import AppConfig
from src.app_logic.log import Log
from src.utils.meta import SingletonMeta

PART_OF_SPEECH_LABELS: Dict[str, str] = {
    "n": "noun",
    "v": "verb",
    "a": "adjective",
    "s": "adjective satellite",
    "r": "adverb",
}


def normalize_word(word: str) -> str:
    """Normalize a word for consistent cache and WordNet lookups."""
    return word.strip().lower()


def _atomic_write_json(target_path: Path, payload: Dict[str, Any]) -> None:
    """Write JSON atomically using a temp file in the same directory and os.replace."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        dir=str(target_path.parent),
        prefix=f".{target_path.stem}_",
        suffix=".tmp",
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as temp_file:
            json.dump(payload, temp_file, indent=4, ensure_ascii=False)
            temp_file.flush()
            os.fsync(temp_file.fileno())
        os.replace(temp_path, target_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


class AbstractDictionaryService(ABC):
    """Abstract interface for dictionary lookups and cache management."""

    @abstractmethod
    def fetch_definitions(self, word: str) -> Optional[List[Dict[str, Any]]]:
        """Return definitions and usage examples for ``word``."""

    @abstractmethod
    def fetch_extended(self, word: str) -> Optional[List[Dict[str, Any]]]:
        """Return enriched WordNet entries including POS, synonyms, and antonyms."""

    @abstractmethod
    def load_cached_definitions(self) -> Dict[str, List[Dict[str, Any]]]:
        """Load cached definitions from disk with normalized keys."""

    @abstractmethod
    def save_cached_definitions(self) -> None:
        """Persist the in-memory definitions cache to disk atomically."""

    @abstractmethod
    def add_to_cache(self, word: str, definitions: List[Dict[str, Any]]) -> None:
        """Store normalized ``word`` definitions in cache and persist them."""

    @abstractmethod
    def get_cached_words(self) -> List[str]:
        """Return all normalized cached words."""


class _DictionaryService(AbstractDictionaryService, metaclass=SingletonMeta):
    """Singleton dictionary service backed by WordNet and atomic JSON caching."""

    def __init__(self, config: AppConfig, log: Log) -> None:
        self._config = config
        self._log_app = log.app
        self._log_dictionary = log.dictionary
        self._log_logic = log.logic
        self._definitions_cache: Dict[str, List[Dict[str, Any]]] = {}
        self._wordnet_ready = False

        self._log_app.debug("Initializing DictionaryService.")
        self._initialize_wordnet()
        self.load_cached_definitions()

    def _initialize_wordnet(self) -> bool:
        """Ensure the WordNet corpus is available; log clearly if offline and missing."""
        self._log_dictionary.debug("Checking WordNet availability.")
        try:
            wn.ensure_loaded()
            self._wordnet_ready = True
            self._log_dictionary.info("WordNet corpus is ready.")
            return True
        except LookupError:
            self._log_dictionary.warning("WordNet corpus missing. Attempting download.")
        except Exception as exc:
            self._log_dictionary.error("Unexpected error loading WordNet: %s", exc, exc_info=True)
            self._wordnet_ready = False
            return False

        try:
            downloaded = nltk.download("wordnet", quiet=True)
            if not downloaded:
                self._log_dictionary.error(
                    "WordNet download returned False (offline or blocked network)."
                )
                self._wordnet_ready = False
                return False
            wn.ensure_loaded()
            self._wordnet_ready = True
            self._log_dictionary.info("WordNet corpus downloaded and loaded.")
            return True
        except Exception as exc:
            self._log_dictionary.error(
                "Failed to download/load WordNet (app may be offline): %s",
                exc,
                exc_info=True,
            )
            self._wordnet_ready = False
            return False

    def _ensure_wordnet_ready(self) -> bool:
        if self._wordnet_ready:
            return True
        return self._initialize_wordnet()

    def fetch_definitions(self, word: str) -> Optional[List[Dict[str, Any]]]:
        """Fetch definitions and usage examples for ``word`` (case-insensitive).

        Returns entries matching ``{"definition": str, "examples": list[str]}``
        for backwards compatibility with the UI layer.
        """
        normalized_word = normalize_word(word)
        if not normalized_word:
            self._log_dictionary.warning("Empty word provided for lookup.")
            return None

        if normalized_word in self._definitions_cache:
            self._log_dictionary.debug("Cache hit for '%s'.", normalized_word)
            return self._definitions_cache[normalized_word]

        if not self._ensure_wordnet_ready():
            self._log_dictionary.error(
                "Cannot look up '%s': WordNet corpus is unavailable.", normalized_word
            )
            return None

        self._log_dictionary.debug("Fetching WordNet definitions for '%s'.", normalized_word)
        try:
            synsets = wn.synsets(normalized_word)
            if not synsets:
                self._log_dictionary.info("No definitions found for '%s'.", normalized_word)
                return None

            definitions = [
                {"definition": synset.definition(), "examples": synset.examples()}
                for synset in synsets
            ]
            self._log_dictionary.debug(
                "Found %d definitions for '%s'.", len(definitions), normalized_word
            )
            return definitions
        except Exception as exc:
            self._log_logic.error(
                "Error fetching definitions for '%s': %s", normalized_word, exc, exc_info=True
            )
            return None

    def fetch_extended(self, word: str) -> Optional[List[Dict[str, Any]]]:
        """Fetch enriched WordNet entries with part of speech, synonyms, and antonyms."""
        normalized_word = normalize_word(word)
        if not normalized_word:
            self._log_dictionary.warning("Empty word provided for extended lookup.")
            return None

        if not self._ensure_wordnet_ready():
            self._log_dictionary.error(
                "Cannot perform extended lookup for '%s': WordNet corpus is unavailable.",
                normalized_word,
            )
            return None

        try:
            synsets = wn.synsets(normalized_word)
            if not synsets:
                return None

            entries: List[Dict[str, Any]] = []
            for synset in synsets:
                synonyms: Set[str] = set()
                antonyms: Set[str] = set()
                for lemma in synset.lemmas():
                    lemma_name = lemma.name().replace("_", " ")
                    if normalize_word(lemma_name) != normalized_word:
                        synonyms.add(lemma_name)
                    for antonym in lemma.antonyms():
                        antonyms.add(antonym.name().replace("_", " "))

                pos_code = synset.pos()
                entries.append(
                    {
                        "definition": synset.definition(),
                        "examples": synset.examples(),
                        "part_of_speech": PART_OF_SPEECH_LABELS.get(pos_code, pos_code),
                        "synonyms": sorted(synonyms),
                        "antonyms": sorted(antonyms),
                    }
                )
            return entries
        except Exception as exc:
            self._log_logic.error(
                "Error in extended lookup for '%s': %s", normalized_word, exc, exc_info=True
            )
            return None

    def load_cached_definitions(self) -> Dict[str, List[Dict[str, Any]]]:
        """Load cached definitions from disk, resetting cleanly if missing or corrupted."""
        cache_file = self._config.dictionary_file
        self._log_dictionary.debug("Loading cache from %s.", cache_file)

        if not cache_file.exists():
            self._log_dictionary.warning("Cache file not found; starting with empty cache.")
            self._definitions_cache = {}
            return self._definitions_cache

        try:
            raw_content = cache_file.read_text(encoding="utf-8").strip()
            if not raw_content:
                self._log_dictionary.warning("Cache file is empty; resetting to empty object.")
                self._definitions_cache = {}
                self.save_cached_definitions()
                return self._definitions_cache

            loaded_data = json.loads(raw_content)
            if not isinstance(loaded_data, dict):
                self._log_dictionary.warning(
                    "Cache file root is not a JSON object; resetting to empty cache."
                )
                self._definitions_cache = {}
                self.save_cached_definitions()
                return self._definitions_cache

            self._definitions_cache = {
                normalize_word(key): value
                for key, value in loaded_data.items()
                if isinstance(key, str) and normalize_word(key) and isinstance(value, list)
            }
            self._log_dictionary.info(
                "Loaded cache with %d entries.", len(self._definitions_cache)
            )
        except json.JSONDecodeError as exc:
            self._log_dictionary.warning(
                "Cache file corrupted (%s); resetting to empty cache.", exc
            )
            self._definitions_cache = {}
            self.save_cached_definitions()
        except OSError as exc:
            self._log_logic.error("Error reading cache file: %s", exc, exc_info=True)
            self._definitions_cache = {}

        return self._definitions_cache

    def save_cached_definitions(self) -> None:
        """Persist the definitions cache atomically to disk."""
        cache_file = self._config.dictionary_file
        self._log_dictionary.debug("Saving cache atomically to %s.", cache_file)
        try:
            _atomic_write_json(cache_file, self._definitions_cache)
            self._log_dictionary.info("Cache saved successfully.")
        except OSError as exc:
            self._log_logic.error("Failed to save cache: %s", exc, exc_info=True)

    def add_to_cache(self, word: str, definitions: List[Dict[str, Any]]) -> None:
        """Normalize ``word``, update in-memory cache, and persist atomically."""
        normalized_word = normalize_word(word)
        if not normalized_word or not definitions:
            self._log_dictionary.warning(
                "Attempted to cache empty word or empty definitions."
            )
            return

        self._log_dictionary.debug(
            "Caching '%s' with %d definitions.", normalized_word, len(definitions)
        )
        try:
            self._definitions_cache[normalized_word] = definitions
            self.save_cached_definitions()
            self._log_dictionary.info("'%s' cached successfully.", normalized_word)
        except Exception as exc:
            self._log_logic.error(
                "Failed to cache '%s': %s", normalized_word, exc, exc_info=True
            )

    def get_cached_words(self) -> List[str]:
        """Return a list of all normalized cached words."""
        self._log_dictionary.debug(
            "Retrieving %d cached words.", len(self._definitions_cache)
        )
        return list(self._definitions_cache.keys())


class Dictionary(_DictionaryService):
    """Public facade providing concise aliases for core dictionary operations."""

    def __init__(self, config: AppConfig, log: Log) -> None:
        super().__init__(config, log)

    def fetch(self, word: str) -> Optional[List[Dict[str, Any]]]:
        """Alias for ``fetch_definitions``."""
        return self.fetch_definitions(word)

    def load_cache(self) -> Dict[str, List[Dict[str, Any]]]:
        """Alias for ``load_cached_definitions``."""
        return self.load_cached_definitions()

    def save_cache(self) -> None:
        """Alias for ``save_cached_definitions``."""
        self.save_cached_definitions()

    def add(self, word: str, definitions: List[Dict[str, Any]]) -> None:
        """Alias for ``add_to_cache``."""
        self.add_to_cache(word, definitions)

    def words(self) -> List[str]:
        """Alias for ``get_cached_words``."""
        return self.get_cached_words()
