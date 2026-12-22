"""Shared test fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from homespeaker.settings import Settings

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """An empty working directory with none of the settings' variables set.

    Without this a developer's real `.env` or shell variables would leak into
    the tests and make them pass or fail depending on the machine.
    """
    for field in Settings.model_fields.values():
        assert field.alias is not None
        monkeypatch.delenv(field.alias, raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path
