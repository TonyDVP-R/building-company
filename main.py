"""Entry point for KUT Construction Information System desktop application."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from config import load_db_config, load_ui_preferences
from database.init_db import initialize_database, is_database_initialized, test_connection
from database.repository import ConstructionRepository
from locales.i18n import i18n
from ui.db_settings_dialog import DBSettingsDialog
from ui.main_window import MainWindow
from ui.styles import build_stylesheet


def _ensure_database_ready() -> bool:
    """Verify MySQL connectivity and auto-initialize schema/seed data on first run."""
    cfg = load_db_config()
    ok_server, _ = test_connection(cfg, check_db=False)

    if ok_server:
        if is_database_initialized(cfg):
            return True
        try:
            initialize_database(cfg, seed=True)
            return True
        except Exception:  # noqa: BLE001
            pass

    dlg = DBSettingsDialog(require_ready=True)
    if dlg.exec() and dlg.db_ready:
        return True
    return False


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("KUT Construction System")

    lang, theme = load_ui_preferences()
    i18n.set_language(lang)
    app.setStyleSheet(build_stylesheet(theme))

    if not _ensure_database_ready():
        return 0

    repo = ConstructionRepository(load_db_config())
    window = MainWindow(repo)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
