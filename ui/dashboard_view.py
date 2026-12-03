"""Dashboard view with company KPIs, site readiness bars, and current work stages."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from database.repository import ConstructionRepository
from locales.i18n import tr
from ui.widgets import (
    KPICard,
    SiteProgressCard,
    configure_table,
    format_money,
    handle_repo_error,
    localized_field,
    make_item,
)


class DashboardView(QWidget):
    """Main operational overview for KUT Construction."""

    def __init__(self, repo: ConstructionRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self._last_summary: dict | None = None
        self._build_ui()
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(16)

        # KPI Cards Row
        kpi_layout = QHBoxLayout()
        kpi_layout.setSpacing(12)

        self.card_sites = KPICard("#2563EB")
        self.card_budget = KPICard("#10B981")
        self.card_materials = KPICard("#F59E0B")
        self.card_staff = KPICard("#8B5CF6")
        self.card_equipment = KPICard("#06B6D4")

        for card in (
            self.card_sites,
            self.card_budget,
            self.card_materials,
            self.card_staff,
            self.card_equipment,
        ):
            kpi_layout.addWidget(card)
        root.addLayout(kpi_layout)

        # Lower split: Sites readiness (left) + Current work stages table (right)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        # Left panel: Sites progress
        left_frame = QFrame()
        left_frame.setProperty("card", True)
        left_layout = QVBoxLayout(left_frame)
        left_layout.setContentsMargins(14, 14, 14, 14)
        left_layout.setSpacing(10)

        self.readiness_title = QLabel()
        self.readiness_title.setObjectName("SectionTitle")
        left_layout.addWidget(self.readiness_title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.progress_container = QWidget()
        self.progress_layout = QVBoxLayout(self.progress_container)
        self.progress_layout.setContentsMargins(0, 0, 4, 0)
        self.progress_layout.setSpacing(10)
        self.progress_layout.addStretch()
        scroll.setWidget(self.progress_container)
        left_layout.addWidget(scroll)

        # Right panel: Current stages table
        right_frame = QFrame()
        right_frame.setProperty("card", True)
        right_layout = QVBoxLayout(right_frame)
        right_layout.setContentsMargins(14, 14, 14, 14)
        right_layout.setSpacing(10)

        self.stages_title = QLabel()
        self.stages_title.setObjectName("SectionTitle")
        right_layout.addWidget(self.stages_title)

        self.stages_table = QTableWidget(0, 6)
        configure_table(self.stages_table)
        right_layout.addWidget(self.stages_table)

        splitter.addWidget(left_frame)
        splitter.addWidget(right_frame)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 6)
        root.addWidget(splitter, stretch=1)

    def retranslate_ui(self) -> None:
        self.readiness_title.setText(tr("dashboard.sites_readiness"))
        self.stages_title.setText(tr("dashboard.current_stages"))
        self.stages_table.setHorizontalHeaderLabels(
            [
                tr("dashboard.col_site"),
                tr("dashboard.col_stage"),
                tr("dashboard.col_foreman"),
                tr("dashboard.col_deadline"),
                tr("dashboard.col_progress"),
                tr("dashboard.col_status"),
            ]
        )
        if self._last_summary is not None:
            self._render_summary(self._last_summary)

    def refresh_data(self) -> None:
        try:
            summary = self.repo.get_dashboard_summary()
            self._last_summary = summary
            self._render_summary(summary)
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)

    def _render_summary(self, data: dict) -> None:
        self.card_sites.set_data(
            tr("dashboard.kpi_active_sites"),
            str(data["active_sites"]),
            tr("dashboard.kpi_active_sites_sub", total=data["total_sites"]),
        )
        self.card_budget.set_data(
            tr("dashboard.kpi_total_budget"),
            format_money(data["total_budget"]),
            tr("dashboard.kpi_total_budget_sub"),
        )
        self.card_materials.set_data(
            tr("dashboard.kpi_materials_spent"),
            format_money(data["total_materials_spent"]),
            tr("dashboard.kpi_materials_spent_sub", low=data["low_stock_count"]),
        )
        self.card_staff.set_data(
            tr("dashboard.kpi_staff_on_sites"),
            str(data["active_employees_on_sites"]),
            tr("dashboard.kpi_staff_on_sites_sub"),
        )
        self.card_equipment.set_data(
            tr("dashboard.kpi_equipment_working"),
            str(data["working_equipment"]),
            tr("dashboard.kpi_equipment_working_sub", total=data["total_equipment"]),
        )

        # Clear existing SiteProgressCards
        while self.progress_layout.count() > 1:
            item = self.progress_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        for site in data["sites_progress"]:
            spent = float(site["stages_cost"]) + float(site["materials_cost"])
            spent_txt = tr(
                "dashboard.budget_spent_short",
                spent=format_money(spent),
                budget=format_money(site["budget"]),
            )
            card = SiteProgressCard(
                name=site["name"],
                status_text=tr(f"status.site.{site['status']}"),
                status_key=site["status"],
                progress=int(round(float(site["avg_progress"]))),
                spent_text=spent_txt,
            )
            self.progress_layout.insertWidget(self.progress_layout.count() - 1, card)

        # Populate current stages table
        stages = data["current_stages"]
        self.stages_table.setRowCount(len(stages))
        for row_idx, st in enumerate(stages):
            self.stages_table.setItem(row_idx, 0, make_item(st["site_name"], st["id"]))
            self.stages_table.setItem(
                row_idx, 1, make_item(localized_field(st, "stage_name_ru", "stage_name_ky"))
            )
            self.stages_table.setItem(
                row_idx, 2, make_item(st.get("foreman_name") or tr("common.not_assigned"))
            )
            self.stages_table.setItem(
                row_idx,
                3,
                make_item(str(st["end_date"]), align=Qt.AlignmentFlag.AlignCenter),
            )

            pct = int(st["progress_percent"])
            pbar = QProgressBar()
            pbar.setRange(0, 100)
            pbar.setValue(pct)
            pbar.setFormat(f"{pct}%")
            self.stages_table.setCellWidget(row_idx, 4, pbar)

            self.stages_table.setItem(
                row_idx,
                5,
                make_item(
                    tr(f"status.stage.{st['status']}"),
                    align=Qt.AlignmentFlag.AlignCenter,
                ),
            )

        self.stages_table.resizeColumnsToContents()
        self.stages_table.setColumnWidth(4, 120)
