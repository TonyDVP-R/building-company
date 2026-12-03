"""Main application window with sidebar navigation, RU/KY switcher, and theme toggle."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from config import load_ui_preferences, save_ui_preferences
from database.repository import ConstructionRepository
from locales.i18n import i18n, tr
from ui.dashboard_view import DashboardView
from ui.db_settings_dialog import DBSettingsDialog
from ui.materials_view import MaterialsView
from ui.reports_view import ReportsView
from ui.sites_view import SitesView
from ui.staff_equipment_view import StaffEquipmentView
from ui.stages_view import StagesView
from ui.styles import build_stylesheet


class MainWindow(QMainWindow):
    """Main desktop shell for KUT Construction Information System."""

    def __init__(self, repo: ConstructionRepository) -> None:
        super().__init__()
        self.repo = repo
        lang, theme = load_ui_preferences()
        self._theme = theme
        i18n.set_language(lang)

        self.resize(1340, 820)
        self.setMinimumSize(1080, 680)

        self._nav_keys = [
            "dashboard",
            "sites",
            "stages",
            "materials",
            "staff_equipment",
            "reports",
        ]
        self._nav_buttons: list[QPushButton] = []

        self._build_ui()
        self._apply_theme(self._theme)
        i18n.language_changed.connect(self._on_language_changed)

        self.retranslate_ui()
        self._switch_page(0)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Left Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(235)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(14, 20, 14, 16)
        sb_layout.setSpacing(6)

        self.brand_title = QLabel()
        self.brand_title.setObjectName("BrandTitle")
        self.brand_subtitle = QLabel()
        self.brand_subtitle.setObjectName("BrandSubtitle")
        sb_layout.addWidget(self.brand_title)
        sb_layout.addWidget(self.brand_subtitle)
        sb_layout.addSpacing(18)

        for idx, _key in enumerate(self._nav_keys):
            btn = QPushButton()
            btn.setProperty("nav", True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, i=idx: self._switch_page(i))
            self._nav_buttons.append(btn)
            sb_layout.addWidget(btn)

        sb_layout.addStretch()

        self.db_btn = QPushButton()
        self.db_btn.setProperty("nav", True)
        self.db_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.db_btn.clicked.connect(self._open_db_settings)
        sb_layout.addWidget(self.db_btn)

        root.addWidget(sidebar)

        # Right area: Header + Stacked Pages
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        header = QFrame()
        header.setObjectName("HeaderBar")
        header.setMinimumHeight(72)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(20, 12, 20, 12)
        h_layout.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.page_title = QLabel()
        self.page_title.setObjectName("PageTitle")
        self.page_subtitle = QLabel()
        self.page_subtitle.setObjectName("PageSubtitle")
        title_col.addWidget(self.page_title)
        title_col.addWidget(self.page_subtitle)
        h_layout.addLayout(title_col, stretch=1)

        self.refresh_btn = QPushButton()
        self.refresh_btn.clicked.connect(self._refresh_current_page)
        h_layout.addWidget(self.refresh_btn)

        self.theme_btn = QPushButton()
        self.theme_btn.clicked.connect(self._toggle_theme)
        h_layout.addWidget(self.theme_btn)

        self.lang_lbl = QLabel()
        self.lang_lbl.setObjectName("PageSubtitle")
        h_layout.addWidget(self.lang_lbl)

        self.btn_ru = QPushButton("RU")
        self.btn_ru.setProperty("lang_btn", True)
        self.btn_ru.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_ru.clicked.connect(lambda: self._set_language("ru"))

        self.btn_ky = QPushButton("KY")
        self.btn_ky.setProperty("lang_btn", True)
        self.btn_ky.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_ky.clicked.connect(lambda: self._set_language("ky"))

        h_layout.addWidget(self.btn_ru)
        h_layout.addWidget(self.btn_ky)

        right_col.addWidget(header)

        # Views stack
        self.stack = QStackedWidget()
        self.dashboard_view = DashboardView(self.repo)
        self.sites_view = SitesView(self.repo)
        self.stages_view = StagesView(self.repo)
        self.materials_view = MaterialsView(self.repo)
        self.staff_view = StaffEquipmentView(self.repo)
        self.reports_view = ReportsView(self.repo)

        self._views = [
            self.dashboard_view,
            self.sites_view,
            self.stages_view,
            self.materials_view,
            self.staff_view,
            self.reports_view,
        ]
        for view in self._views:
            self.stack.addWidget(view)

        right_col.addWidget(self.stack, stretch=1)
        root.addLayout(right_col, stretch=1)

        # Status bar
        status_bar = QStatusBar()
        self.setStatusBar(status_bar)
        self.db_status_lbl = QLabel()
        status_bar.addPermanentWidget(self.db_status_lbl)

    def _switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for idx, btn in enumerate(self._nav_buttons):
            btn.setProperty("active", idx == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._update_page_header()
        self._refresh_current_page()

    def _refresh_current_page(self) -> None:
        current = self.stack.currentWidget()
        if hasattr(current, "refresh_data"):
            current.refresh_data()

    def _update_page_header(self) -> None:
        idx = self.stack.currentIndex()
        header_map = [
            ("dashboard.title", "dashboard.subtitle"),
            ("sites.title", "sites.subtitle"),
            ("stages.title", "stages.subtitle"),
            ("materials.title", "materials.subtitle"),
            ("staff.title", "staff.subtitle"),
            ("reports.title", "reports.subtitle"),
        ]
        if 0 <= idx < len(header_map):
            t_key, sub_key = header_map[idx]
            self.page_title.setText(tr(t_key))
            self.page_subtitle.setText(tr(sub_key))

    def _set_language(self, lang: str) -> None:
        i18n.set_language(lang)
        save_ui_preferences(lang, self._theme)

    def _on_language_changed(self, _lang: str) -> None:
        self.retranslate_ui()

    def _toggle_theme(self) -> None:
        self._theme = "dark" if self._theme == "light" else "light"
        self._apply_theme(self._theme)
        save_ui_preferences(i18n.lang, self._theme)
        self.retranslate_ui()

    def _apply_theme(self, theme: str) -> None:
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(theme))

    def _open_db_settings(self) -> None:
        dlg = DBSettingsDialog(parent=self, require_ready=False)
        if dlg.exec():
            self.repo.set_config(dlg.current_config())
            self._update_db_status()
            self._refresh_current_page()

    def _update_db_status(self) -> None:
        cfg = self.repo.config
        self.db_status_lbl.setText(
            tr("app.db_connected", host=cfg.host, port=cfg.port, database=cfg.database)
        )

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("app.title"))
        self.brand_title.setText(tr("app.brand_title"))
        self.brand_subtitle.setText(tr("app.brand_subtitle"))

        for idx, key in enumerate(self._nav_keys):
            self._nav_buttons[idx].setText(tr(f"nav.{key}"))

        self.db_btn.setText(tr("app.db_settings_btn"))
        self.refresh_btn.setText(tr("app.refresh_btn"))
        self.theme_btn.setText(
            tr("app.theme_dark") if self._theme == "light" else tr("app.theme_light")
        )
        self.lang_lbl.setText(tr("app.language_label"))

        for lang_code, btn in (("ru", self.btn_ru), ("ky", self.btn_ky)):
            btn.setProperty("checked", i18n.lang == lang_code)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        self._update_page_header()
        self._update_db_status()

        for view in self._views:
            if hasattr(view, "retranslate_ui"):
                view.retranslate_ui()
