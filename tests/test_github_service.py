"""Unit tests for GitHubUpdateService and UpdateUtility."""

import logging
from typing import Any
from unittest.mock import MagicMock

import pytest
import requests

from src.app_services import github_service
from src.app_services.github_service import (
    GitHubUpdateService,
    UpdateUtility,
    is_newer_version,
)


class FakeLog:
    def __init__(self) -> None:
        self.update = logging.getLogger("test.update")


class FakeConfig:
    def __init__(self, app_version: str = "1.0.0") -> None:
        self.app_version = app_version


def _make_response(payload: Any) -> MagicMock:
    response = MagicMock()
    response.raise_for_status.return_value = None
    response.json.return_value = payload
    return response


def test_is_newer_version_uses_semver() -> None:
    assert is_newer_version("1.10.0", "1.2.0") is True
    assert is_newer_version("v1.10.0", "1.2.0") is True
    assert is_newer_version("1.2.0", "1.10.0") is False
    assert is_newer_version("1.0.0", "1.0.0") is False
    assert is_newer_version("not-a-version", "1.0.0") is False


def test_offline_timeout_is_not_treated_as_discontinued(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_timeout(*args, **kwargs) -> None:
        raise requests.Timeout("timed out")

    monkeypatch.setattr(github_service.requests, "get", raise_timeout)

    service = GitHubUpdateService(FakeLog())
    utility = UpdateUtility(FakeConfig("1.0.0"), FakeLog(), github_service=service)

    assert utility.is_version_discontinued() is False
    callback = MagicMock()
    result = utility.check_for_updates(callback)
    assert result["status"] == "error"
    assert result["update_available"] is False
    callback.assert_not_called()


def test_empty_release_list_is_not_treated_as_discontinued(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(github_service.requests, "get", lambda *a, **kw: _make_response([]))

    service = GitHubUpdateService(FakeLog())
    utility = UpdateUtility(FakeConfig("1.0.0"), FakeLog(), github_service=service)

    assert utility.is_version_discontinued() is False
    callback = MagicMock()
    result = utility.check_for_updates(callback)
    assert result["status"] == "no_releases"
    callback.assert_not_called()


def test_single_http_request_serves_discontinued_and_update_checks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    releases_payload = [
        {
            "tag_name": "v1.10.0",
            "body": "Release notes",
            "assets": [
                {
                    "name": "Dictionary.exe",
                    "browser_download_url": "https://example.com/Dictionary.exe",
                }
            ],
        },
        {
            "tag_name": "v1.2.0",
            "body": "Older release",
            "assets": [],
        },
    ]
    get_mock = MagicMock(return_value=_make_response(releases_payload))
    monkeypatch.setattr(github_service.requests, "get", get_mock)

    service = GitHubUpdateService(FakeLog())
    utility = UpdateUtility(FakeConfig("1.2.0"), FakeLog(), github_service=service)

    assert utility.is_version_discontinued() is False
    callback = MagicMock()
    result = utility.check_for_updates(callback)

    assert get_mock.call_count == 1
    assert result["status"] == "update_available"
    assert result["update_available"] is True
    assert result["latest_version"] == "1.10.0"
    callback.assert_called_once_with(
        releases_payload[0],
        "https://example.com/Dictionary.exe",
        ("1.2.0", "1.10.0"),
    )


def test_discontinued_version_without_download_returns_false(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    releases_payload = [{"tag_name": "v2.0.0", "assets": []}]
    monkeypatch.setattr(
        github_service.requests, "get", lambda *a, **kw: _make_response(releases_payload)
    )

    service = GitHubUpdateService(FakeLog())
    utility = UpdateUtility(FakeConfig("1.0.0"), FakeLog(), github_service=service)

    assert utility.is_version_discontinued() is True
    callback = MagicMock()
    assert utility.update_for_discontinued(callback) is False
    callback.assert_not_called()
