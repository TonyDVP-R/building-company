"""Financial summary and Excel (.xlsx) export view."""

from __future__ import annotations

from datetime import date
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from database.repository import ConstructionRepository
from locales.i18n import tr
from ui.widgets import (
    configure_table,
    format_money,
    get_selected_row_id,
    handle_repo_error,
    make_item,
    show_error,
    show_info,
    show_warning,
)
from utils.export import (
    export_company_summary,
    export_materials_stock,
    export_site_estimate,
)


class ReportsView(QWidget):
    """Financial summary per construction site and Excel report exports."""

    def __init__(self, repo: ConstructionRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self._report_cache: list[dict[str, Any]] = []
        self._build_ui()
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.site_lbl = QLabel()
        self.site_combo = QComboBox()
        self.site_combo.setMinimumWidth(230)
        self.site_combo.currentIndexChanged.connect(self._load_report)

        self.export_site_btn = QPushButton()
        self.export_site_btn.setProperty("variant", "primary")
        self.export_site_btn.clicked.connect(self._on_export_site)

        self.export_summary_btn = QPushButton()
        self.export_summary_btn.setProperty("variant", "success")
        self.export_summary_btn.clicked.connect(self._on_export_summary)

        self.export_materials_btn = QPushButton()
        self.export_materials_btn.clicked.connect(self._on_export_materials)

        toolbar.addWidget(self.site_lbl)
        toolbar.addWidget(self.site_combo)
        toolbar.addStretch()
        toolbar.addWidget(self.export_site_btn)
        toolbar.addWidget(self.export_summary_btn)
        toolbar.addWidget(self.export_materials_btn)
        root.addLayout(toolbar)

        self.table = QTableWidget(0, 9)
        configure_table(self.table)
        root.addWidget(self.table, stretch=1)

    def retranslate_ui(self) -> None:
        self.site_lbl.setText(tr("reports.filter_site"))
        self.export_site_btn.setText(tr("reports.export_site_btn"))
        self.export_summary_btn.setText(tr("reports.export_summary_btn"))
        self.export_materials_btn.setText(tr("reports.export_materials_btn"))

        if self.site_combo.count() > 0:
            self.site_combo.setItemText(0, tr("common.all_sites"))

        self.table.setHorizontalHeaderLabels(
            [
                tr("reports.col_site"),
                tr("reports.col_status"),
                tr("reports.col_progress"),
                tr("reports.col_budget"),
                tr("reports.col_stages_cost"),
                tr("reports.col_materials_cost"),
                tr("reports.col_total_spent"),
                tr("reports.col_remaining"),
                tr("reports.col_utilization"),
            ]
        )
        self._render_table(self._report_cache)

    def refresh_data(self) -> None:
        try:
            selected = self.site_combo.currentData()
            sites = self.repo.list_sites()
            self.site_combo.blockSignals(True)
            self.site_combo.clear()
            self.site_combo.addItem(tr("common.all_sites"), None)
            for s in sites:
                self.site_combo.addItem(s["name"], s["id"])
            if selected is not None:
                idx = self.site_combo.findData(selected)
                if idx >= 0:
                    self.site_combo.setCurrentIndex(idx)
            self.site_combo.blockSignals(False)
            self._load_report()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)

    def _load_report(self) -> None:
        try:
            site_id = self.site_combo.currentData()
            self._report_cache = self.repo.get_financial_report(site_id=site_id)
            self._render_table(self._report_cache)
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)

    def _render_table(self, rows: list[dict[str, Any]]) -> None:
        self.table.setRowCount(len(rows))
        for r, item in enumerate(rows):
            self.table.setItem(r, 0, make_item(item["name"], item["id"], bold=True))
            self.table.setItem(
                r,
                1,
                make_item(tr(f"status.site.{item['status']}"), align=Qt.AlignmentFlag.AlignCenter),
            )

            pct = int(round(float(item["avg_progress"])))
            pbar = QProgressBar()
            pbar.setRange(0, 100)
            pbar.setValue(pct)
            pbar.setFormat(f"{pct}%")
            self.table.setCellWidget(r, 2, pbar)

            self.table.setItem(
                r,
                3,
                make_item(
                    format_money(item["budget"]),
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                ),
            )
            self.table.setItem(
                r,
                4,
                make_item(
                    format_money(item["stages_cost"]),
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                ),
            )
            self.table.setItem(
                r,
                5,
                make_item(
                    format_money(item["materials_cost"]),
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                ),
            )
            self.table.setItem(
                r,
                6,
                make_item(
                    format_money(item["total_spent"]),
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    bold=True,
                ),
            )
            rem = float(item["remaining_budget"])
            self.table.setItem(
                r,
                7,
                make_item(
                    format_money(rem),
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    fg_color="#B91C1C" if rem < 0 else "#047857",
                    bold=True,
                ),
            )
            self.table.setItem(
                r,
                8,
                make_item(
                    f"{item['utilization_percent']}%",
                    align=Qt.AlignmentFlag.AlignCenter,
                ),
            )

        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(2, 120)

    def _pick_save_path(self, default_name: str) -> str:
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("reports.save_dialog_title"),
            default_name,
            "Excel (*.xlsx)",
        )
        return path

    def _on_export_site(self) -> None:
        site_id = self.site_combo.currentData()
        if site_id is None:
            site_id = get_selected_row_id(self.table)
        if site_id is None:
            show_warning(self, tr("reports.select_single_site_hint"))
            return

        try:
            details = self.repo.get_site_details(site_id)
            if not details:
                return
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)
            return

        safe_name = details["site"]["name"].replace("«", "").replace("»", "").replace(" ", "_")
        path = self._pick_save_path(f"smeta_{safe_name}_{date.today()}.xlsx")
        if not path:
            return
        try:
            export_site_estimate(path, details)
            show_info(self, tr("reports.export_success", path=path))
        except Exception as exc:  # noqa: BLE001
            show_error(self, tr("reports.export_error", error=str(exc)))

    def _on_export_summary(self) -> None:
        try:
            rows = self.repo.get_financial_report(site_id=None)
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)
            return
        path = self._pick_save_path(f"kut_financial_summary_{date.today()}.xlsx")
        if not path:
            return
        try:
            export_company_summary(path, rows)
            show_info(self, tr("reports.export_success", path=path))
        except Exception as exc:  # noqa: BLE001
            show_error(self, tr("reports.export_error", error=str(exc)))

    def _on_export_materials(self) -> None:
        try:
            materials = self.repo.list_materials()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)
            return
        path = self._pick_save_path(f"kut_materials_stock_{date.today()}.xlsx")
        if not path:
            return
        try:
            export_materials_stock(path, materials)
            show_info(self, tr("reports.export_success", path=path))
        except Exception as exc:  # noqa: BLE001
            show_error(self, tr("reports.export_error", error=str(exc)))
