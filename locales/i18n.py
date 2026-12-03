"""Dynamic RU/KY localization manager with Qt signal notification."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

LOCALES_DIR = Path(__file__).resolve().parent


class I18nManager(QObject):
    """Loads JSON translation dictionaries and notifies UI on language change."""

    language_changed = Signal(str)

    def __init__(self, default_lang: str = "ru") -> None:
        super().__init__()
        self._translations: dict[str, dict[str, Any]] = {}
        self._load_all()
        self._lang = default_lang if default_lang in self._translations else "ru"

    def _load_all(self) -> None:
        for code in ("ru", "ky"):
            path = LOCALES_DIR / f"{code}.json"
            if path.exists():
                self._translations[code] = json.loads(path.read_text(encoding="utf-8"))
            else:
                self._translations[code] = {}

    @property
    def lang(self) -> str:
        return self._lang

    def set_language(self, lang: str) -> None:
        if lang not in self._translations:
            return
        if lang != self._lang:
            self._lang = lang
            self.language_changed.emit(lang)

    def t(self, key: str, **kwargs: Any) -> str:
        """Translate a dotted key like 'nav.dashboard', falling back to Russian or key."""
        value = self._resolve(self._translations.get(self._lang, {}), key)
        if value is None and self._lang != "ru":
            value = self._resolve(self._translations.get("ru", {}), key)
        if value is None:
            return key
        text = str(value)
        if kwargs:
            try:
                return text.format(**kwargs)
            except (KeyError, ValueError):
                return text
        return text

    @staticmethod
    def _resolve(mapping: dict[str, Any], key: str) -> Any:
        node: Any = mapping
        for part in key.split("."):
            if isinstance(node, dict) and part in node:
                node = node[part]
            else:
                return None
        return node


i18n = I18nManager()


def tr(key: str, **kwargs: Any) -> str:
    """Shortcut for translating keys using the global i18n instance."""
    return i18n.t(key, **kwargs)
