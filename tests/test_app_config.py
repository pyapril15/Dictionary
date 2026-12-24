"""Unit tests for AppConfig path resolution, initialization, and singleton identity."""

import sys
from pathlib import Path

import pytest

from src.app_logic.app_config import (
    AppConfig,
    ConfigurationNotInitializedError,
    _ConfigManager,
    resolve_runtime_dir,
)
from src.utils.meta import SingletonMeta
from src.version import __version__


@pytest.fixture(autouse=True)
def reset_config_singleton() -> None:
    SingletonMeta.reset_instance(_ConfigManager)
    SingletonMeta.reset_instance(AppConfig)
    yield
    SingletonMeta.reset_instance(_ConfigManager)
    SingletonMeta.reset_instance(AppConfig)


def test_app_config_and_config_manager_share_singleton_instance() -> None:
    config_one = AppConfig()
    config_two = _ConfigManager()

    assert config_one is config_two
    instances = SingletonMeta.get_cached_instances()
    matching = [key for key in instances if key in (AppConfig, _ConfigManager)]
    assert len(matching) == 1


def test_version_matches_central_module() -> None:
    config = AppConfig()
    assert config.app_version == __version__
    assert config.default_theme == "light"


def test_runtime_dir_dev_mode(tmp_path: Path) -> None:
    assert resolve_runtime_dir(tmp_path, is_frozen=False) == tmp_path


def test_runtime_dir_frozen_uses_localappdata(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    custom_local = tmp_path / "LocalAppData"
    monkeypatch.setenv("LOCALAPPDATA", str(custom_local))

    result = resolve_runtime_dir(tmp_path, is_frozen=True)
    assert result == custom_local / "DictionaryApp"


def test_runtime_dir_frozen_falls_back_to_home_when_localappdata_unset(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))

    result = resolve_runtime_dir(Path("C:/unused"), is_frozen=True)
    assert result == tmp_path / "DictionaryApp"


def test_runtime_properties_require_ensure_structure() -> None:
    config = AppConfig()

    with pytest.raises(ConfigurationNotInitializedError):
        _ = config.runtime_dir
    with pytest.raises(ConfigurationNotInitializedError):
        _ = config.data_dir
    with pytest.raises(ConfigurationNotInitializedError):
        _ = config.logs_dir
    with pytest.raises(ConfigurationNotInitializedError):
        _ = config.dictionary_file
    with pytest.raises(ConfigurationNotInitializedError):
        _ = config.all_log_files


def test_ensure_structure_creates_dirs_and_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    config = AppConfig()
    config.ensure_structure()

    assert config.runtime_dir == tmp_path / "DictionaryApp"
    assert config.data_dir.is_dir()
    assert config.logs_dir.is_dir()
    assert config.dictionary_file.exists()
    assert config.dictionary_file.read_text(encoding="utf-8") == "{}"
    for log_path in config.all_log_files.values():
        assert log_path.exists()
