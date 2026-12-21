"""Test that the translations cover the languages supported by Home Assistant."""

import json
import os
from pathlib import Path
from typing import Any

import pytest

from homeassistant.generated.languages import LANGUAGES


def _translations_dir() -> Path:
    """Return the translations directory of the integration."""
    root = Path(__file__).resolve().parent
    while not (root / "custom_components").is_dir():
        root = root.parent
    return next((root / "custom_components").glob("*/translations"))


TRANSLATIONS = _translations_dir()
FILES = sorted(TRANSLATIONS.glob("*.json"))


def _keys(data: Any, prefix: str = "") -> set[str]:
    """Return the dotted keys of all strings in a translation file."""
    if not isinstance(data, dict):
        return {prefix}
    keys: set[str] = set()
    for key, value in data.items():
        keys |= _keys(value, f"{prefix}.{key}" if prefix else key)
    return keys


def test_all_languages_present() -> None:
    """Test that there is a translation for every supported language."""
    present = {file.stem for file in FILES}
    missing = sorted(set(LANGUAGES) - present)
    assert not missing, f"Missing translations: {', '.join(missing)}"


def test_no_unsupported_languages() -> None:
    """Test that there are no translations for unsupported languages."""
    if os.environ.get("HOME_ASSISTANT") == "minimum":
        pytest.skip("Languages added in newer Home Assistant versions are allowed")
    unsupported = sorted({file.stem for file in FILES} - set(LANGUAGES))
    assert not unsupported, f"Unsupported languages: {', '.join(unsupported)}"


@pytest.mark.parametrize("file", FILES, ids=lambda file: file.stem)
def test_same_keys_as_english(file: Path) -> None:
    """Test that a translation has the same keys as the English translation."""
    english = _keys(json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8")))
    keys = _keys(json.loads(file.read_text(encoding="utf-8")))
    assert not english - keys, f"Missing keys: {', '.join(sorted(english - keys))}"
    assert not keys - english, f"Extra keys: {', '.join(sorted(keys - english))}"
