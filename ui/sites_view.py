"""Construction sites management view."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from database.repository import ConstructionRepository
from locales.i18n import tr
from ui.site_dialogs import SITE_STATUSES, SiteCardDialog, SiteFormDialog
from ui.widgets import (
    confirm_delete,
    configure_table,
    format_money,
    get_selected_row_id,
    handle_repo_error,
    make_item,
)


class SitesView(QWidget):
    """CRUD view for residential complexes and construction sites."""

    data_changed = Signal()

    def __init__(self, repo: ConstructionRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self._sites_cache: list[dict[str, Any]] = []
        self._build_ui()
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setMinimumWidth(260)
        self.search_input.textChanged.connect(self.refresh_data)

        self.status_filter = QComboBox()
        self.status_filter.setMinimumWidth(170)
        self.status_filter.currentIndexChanged.connect(self.refresh_data)

        self.add_btn = QPushButton()
        self.add_btn.setProperty("variant", "primary")
        self.add_btn.clicked.connect(self._on_add)

        self.card_btn = QPushButton()
        self.card_btn.clicked.connect(self._on_open_card)

        self.edit_btn = QPushButton()
        self.edit_btn.clicked.connect(self._on_edit)

        self.delete_btn = QPushButton()
        self.delete_btn.setProperty("variant", "danger")
        self.delete_btn.clicked.connect(self._on_delete)

        toolbar.addWidget(self.search_input, stretch=1)
        toolbar.addWidget(self.status_filter)
        toolbar.addWidget(self.add_btn)
        toolbar.addWidget(self.card_btn)
        toolbar.addWidget(self.edit_btn)
        toolbar.addWidget(self.delete_btn)
        root.addLayout(toolbar)

        self.table = QTableWidget(0, 8)
        configure_table(self.table)
        self.table.doubleClicked.connect(self._on_open_card)
        root.addWidget(self.table, stretch=1)

    def retranslate_ui(self) -> None:
        self.search_input.setPlaceholderText(tr("sites.search_placeholder"))
        self.add_btn.setText(tr("sites.add_btn"))
        self.card_btn.setText(tr("sites.card_btn"))
        self.edit_btn.setText(tr("common.edit"))
        self.delete_btn.setText(tr("common.delete"))

        current_status = self.status_filter.currentData()
        self.status_filter.blockSignals(True)
        self.status_filter.clear()
        self.status_filter.addItem(tr("common.filter_all"), "all")
        for key in SITE_STATUSES:
            self.status_filter.addItem(tr(f"status.site.{key}"), key)
        if current_status:
            idx = self.status_filter.findData(current_status)
            if idx >= 0:
                self.status_filter.setCurrentIndex(idx)
        self.status_filter.blockSignals(False)

        self.table.setHorizontalHeaderLabels(
            [
                tr("sites.col_name"),
                tr("sites.col_address"),
                tr("sites.col_client"),
                tr("sites.col_dates"),
                tr("sites.col_budget"),
                tr("sites.col_spent"),
                tr("sites.col_progress"),
                tr("sites.col_status"),
            ]
        )
        self._render_table(self._sites_cache)

    def refresh_data(self) -> None:
        try:
            search = self.search_input.text()
            status = self.status_filter.currentData() or "all"
            self._sites_cache = self.repo.list_sites(search=search, status=status)
            self._render_table(self._sites_cache)
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)

    def _render_table(self, sites: list[dict[str, Any]]) -> None:
        self.table.setRowCount(len(sites))
        for r, site in enumerate(sites):
            spent = float(site["stages_cost"]) + float(site["materials_cost"])
            self.table.setItem(r, 0, make_item(site["name"], site["id"], bold=True))
            self.table.setItem(r, 1, make_item(site["address"]))
            self.table.setItem(r, 2, make_item(site["client_name"]))
            self.table.setItem(
                r,
                3,
                make_item(
                    f"{site['start_date']} — {site['planned_end_date']}",
                    align=Qt.AlignmentFlag.AlignCenter,
                ),
            )
            self.table.setItem(
                r,
                4,
                make_item(
                    format_money(site["budget"]),
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                ),
            )
            self.table.setItem(
                r,
                5,
                make_item(
                    format_money(spent),
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                ),
            )

            pct = int(round(float(site["avg_progress"])))
            pbar = QProgressBar()
            pbar.setRange(0, 100)
            pbar.setValue(pct)
            pbar.setFormat(f"{pct}%")
            self.table.setCellWidget(r, 6, pbar)

            self.table.setItem(
                r,
                7,
                make_item(
                    tr(f"status.site.{site['status']}"),
                    align=Qt.AlignmentFlag.AlignCenter,
                ),
            )

        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(6, 125)

    def _find_site(self, site_id: int) -> dict[str, Any] | None:
        return next((s for s in self._sites_cache if s["id"] == site_id), None)

    def _on_add(self) -> None:
        dlg = SiteFormDialog(parent=self)
        if dlg.exec():
            try:
                self.repo.create_site(dlg.get_data())
                self.refresh_data()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_edit(self) -> None:
        site_id = get_selected_row_id(self.table)
        if site_id is None:
            return
        site = self._find_site(site_id)
        if not site:
            return
        dlg = SiteFormDialog(site=site, parent=self)
        if dlg.exec():
            try:
                self.repo.update_site(site_id, dlg.get_data())
                self.refresh_data()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_delete(self) -> None:
        site_id = get_selected_row_id(self.table)
        if site_id is None:
            return
        site = self._find_site(site_id)
        if not site:
            return
        if confirm_delete(self, site["name"]):
            try:
                self.repo.delete_site(site_id)
                self.refresh_data()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_open_card(self) -> None:
        site_id = get_selected_row_id(self.table)
        if site_id is None:
            return
        try:
            details = self.repo.get_site_details(site_id)
            if details:
                dlg = SiteCardDialog(details, parent=self)
                dlg.exec()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)
