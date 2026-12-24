"""Unit tests for Dictionary lookup normalization, caching, atomic writes, and recovery."""

import json
import logging
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from src.app_logic import dictionary as dictionary_module
from src.app_logic.dictionary import Dictionary, _DictionaryService, normalize_word
from src.utils.meta import SingletonMeta


class FakeLog:
    """Minimal logger bundle satisfying Dictionary dependencies."""

    def __init__(self) -> None:
        self.app = logging.getLogger("test.app")
        self.dictionary = logging.getLogger("test.dictionary")
        self.logic = logging.getLogger("test.logic")
        self.update = logging.getLogger("test.update")
        self.config = logging.getLogger("test.config")


class FakeConfig:
    """Minimal config pointing dictionary_file at a pytest tmp_path."""

    def __init__(self, cache_file: Path) -> None:
        self.dictionary_file = cache_file


class FakeLemma:
    def __init__(self, name: str, antonyms: list[str] | None = None) -> None:
        self._name = name
        self._antonyms = antonyms or []

    def name(self) -> str:
        return self._name

    def antonyms(self) -> list["FakeLemma"]:
        return [FakeLemma(item) for item in self._antonyms]


class FakeSynset:
    def __init__(
        self,
        definition: str,
        examples: list[str],
        pos: str = "n",
        lemmas: list[FakeLemma] | None = None,
    ) -> None:
        self._definition = definition
        self._examples = examples
        self._pos = pos
        self._lemmas = lemmas or []

    def definition(self) -> str:
        return self._definition

    def examples(self) -> list[str]:
        return self._examples

    def pos(self) -> str:
        return self._pos

    def lemmas(self) -> list[FakeLemma]:
        return self._lemmas


def _fake_wordnet(synsets_fn=None, ensure_loaded_fn=None) -> SimpleNamespace:
    """Create a stub WordNet object without triggering NLTK's LazyCorpusLoader."""
    return SimpleNamespace(
        ensure_loaded=ensure_loaded_fn or (lambda: None),
        synsets=synsets_fn or (lambda word: []),
    )


@pytest.fixture(autouse=True)
def reset_dictionary_singletons() -> None:
    SingletonMeta.reset_instance(_DictionaryService)
    SingletonMeta.reset_instance(Dictionary)
    yield
    SingletonMeta.reset_instance(_DictionaryService)
    SingletonMeta.reset_instance(Dictionary)


def test_normalize_word_strips_and_lowercases() -> None:
    assert normalize_word("  HeLLo \n") == "hello"


def test_load_corrupted_json_recovers_to_empty_object(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cache_file = tmp_path / "dictionary.json"
    cache_file.write_text("{not valid json", encoding="utf-8")

    monkeypatch.setattr(dictionary_module, "wn", _fake_wordnet())
    service = Dictionary(FakeConfig(cache_file), FakeLog())

    assert service.words() == []
    assert json.loads(cache_file.read_text(encoding="utf-8")) == {}


def test_load_cache_normalizes_mixed_case_keys(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cache_file = tmp_path / "dictionary.json"
    cache_file.write_text(
        json.dumps({"  Tree ": [{"definition": "woody plant", "examples": []}]}),
        encoding="utf-8",
    )

    monkeypatch.setattr(dictionary_module, "wn", _fake_wordnet())
    service = Dictionary(FakeConfig(cache_file), FakeLog())

    assert service.words() == ["tree"]
    assert service.fetch("TREE") == [{"definition": "woody plant", "examples": []}]


def test_add_to_cache_persists_atomically_with_normalized_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cache_file = tmp_path / "dictionary.json"
    cache_file.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(dictionary_module, "wn", _fake_wordnet())
    service = Dictionary(FakeConfig(cache_file), FakeLog())

    entries = [{"definition": "a greeting", "examples": ["hello there"]}]
    service.add("  Hello ", entries)

    persisted = json.loads(cache_file.read_text(encoding="utf-8"))
    assert persisted == {"hello": entries}
    assert list(tmp_path.glob("*.tmp")) == []


def test_fetch_returns_cache_hit_without_calling_wordnet(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cache_file = tmp_path / "dictionary.json"
    cached_entries = [{"definition": "cached def", "examples": []}]
    cache_file.write_text(json.dumps({"apple": cached_entries}), encoding="utf-8")

    synsets_mock = MagicMock()
    monkeypatch.setattr(dictionary_module, "wn", _fake_wordnet(synsets_fn=synsets_mock))

    service = Dictionary(FakeConfig(cache_file), FakeLog())
    result = service.fetch("  APPLE ")

    assert result == cached_entries
    synsets_mock.assert_not_called()


def test_fetch_and_fetch_extended_parse_mocked_synsets(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cache_file = tmp_path / "dictionary.json"
    cache_file.write_text("{}", encoding="utf-8")

    fake_synset = FakeSynset(
        definition="feeling pleasure",
        examples=["a happy day"],
        pos="a",
        lemmas=[
            FakeLemma("happy", antonyms=["sad"]),
            FakeLemma("glad", antonyms=["unhappy"]),
        ],
    )
    monkeypatch.setattr(
        dictionary_module, "wn", _fake_wordnet(synsets_fn=lambda word: [fake_synset])
    )

    service = Dictionary(FakeConfig(cache_file), FakeLog())

    basic = service.fetch("Happy")
    assert basic == [{"definition": "feeling pleasure", "examples": ["a happy day"]}]

    extended = service.fetch_extended("Happy")
    assert extended == [
        {
            "definition": "feeling pleasure",
            "examples": ["a happy day"],
            "part_of_speech": "adjective",
            "synonyms": ["glad"],
            "antonyms": ["sad", "unhappy"],
        }
    ]


def test_fetch_returns_none_when_offline_and_corpus_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cache_file = tmp_path / "dictionary.json"
    cache_file.write_text("{}", encoding="utf-8")

    def raise_lookup() -> None:
        raise LookupError("wordnet missing")

    monkeypatch.setattr(
        dictionary_module, "wn", _fake_wordnet(ensure_loaded_fn=raise_lookup)
    )
    monkeypatch.setattr(dictionary_module.nltk, "download", lambda *args, **kwargs: False)

    service = Dictionary(FakeConfig(cache_file), FakeLog())
    assert service.fetch("test") is None
    assert service.fetch_extended("test") is None


def test_atomic_write_cleans_up_temp_file_on_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    target = tmp_path / "dictionary.json"

    def fail_replace(src: Path, dst: Path) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(dictionary_module.os, "replace", fail_replace)

    with pytest.raises(OSError, match="disk full"):
        dictionary_module._atomic_write_json(target, {"word": []})

    assert list(tmp_path.glob("*.tmp")) == []
    assert not target.exists()


def test_fake_simple_namespace_compatibility(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cache_file = tmp_path / "dictionary.json"
    cache_file.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(
        dictionary_module,
        "wn",
        _fake_wordnet(
            synsets_fn=lambda word: [
                SimpleNamespace(definition=lambda: "d", examples=lambda: ["e"])
            ]
        ),
    )
    service = Dictionary(FakeConfig(cache_file), FakeLog())
    assert service.fetch("word") == [{"definition": "d", "examples": ["e"]}]
