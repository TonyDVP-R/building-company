"""Dialogs for adding/editing construction sites and viewing full site cards."""

from __future__ import annotations

from datetime import date
from typing import Any

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from locales.i18n import tr
from ui.widgets import (
    KPICard,
    configure_table,
    format_money,
    format_number,
    localized_field,
    make_item,
    show_warning,
)

SITE_STATUSES = ["planning", "building", "completed", "suspended"]


class SiteFormDialog(QDialog):
    """Create or edit a construction site."""

    def __init__(
        self, site: dict[str, Any] | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._site = site
        self.setMinimumWidth(460)
        self._build_ui()
        if site:
            self._populate(site)

    def _build_ui(self) -> None:
        self.setWindowTitle(
            tr("sites.form_edit_title") if self._site else tr("sites.form_add_title")
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(10)

        self.name_edit = QLineEdit()
        self.address_edit = QLineEdit()
        self.client_edit = QLineEdit()

        self.start_date = QDateEdit()
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat("yyyy-MM-dd")
        self.start_date.setDate(QDate.currentDate())

        self.end_date = QDateEdit()
        self.end_date.setCalendarPopup(True)
        self.end_date.setDisplayFormat("yyyy-MM-dd")
        self.end_date.setDate(QDate.currentDate().addYears(1))

        self.budget_spin = QDoubleSpinBox()
        self.budget_spin.setRange(0, 99_999_999_999.99)
        self.budget_spin.setDecimals(2)
        self.budget_spin.setSingleStep(1_000_000)
        self.budget_spin.setSuffix(f" {tr('app.currency')}")

        self.status_combo = QComboBox()
        for key in SITE_STATUSES:
            self.status_combo.addItem(tr(f"status.site.{key}"), key)

        form.addRow(tr("sites.field_name"), self.name_edit)
        form.addRow(tr("sites.field_address"), self.address_edit)
        form.addRow(tr("sites.field_client"), self.client_edit)
        form.addRow(tr("sites.field_start_date"), self.start_date)
        form.addRow(tr("sites.field_end_date"), self.end_date)
        form.addRow(tr("sites.field_budget"), self.budget_spin)
        form.addRow(tr("sites.field_status"), self.status_combo)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton(tr("common.cancel"))
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(tr("common.save"))
        save_btn.setProperty("variant", "primary")
        save_btn.clicked.connect(self._on_save)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        layout.addLayout(btns)

    def _populate(self, site: dict[str, Any]) -> None:
        self.name_edit.setText(site["name"])
        self.address_edit.setText(site["address"])
        self.client_edit.setText(site["client_name"])

        sd = site["start_date"]
        ed = site["planned_end_date"]
        if isinstance(sd, date):
            self.start_date.setDate(QDate(sd.year, sd.month, sd.day))
        if isinstance(ed, date):
            self.end_date.setDate(QDate(ed.year, ed.month, ed.day))

        self.budget_spin.setValue(float(site["budget"]))
        idx = self.status_combo.findData(site["status"])
        if idx >= 0:
            self.status_combo.setCurrentIndex(idx)

    def _on_save(self) -> None:
        if (
            not self.name_edit.text().strip()
            or not self.address_edit.text().strip()
            or not self.client_edit.text().strip()
        ):
            show_warning(self, tr("sites.err_required"))
            return
        if self.end_date.date() < self.start_date.date():
            show_warning(self, tr("sites.err_dates"))
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "name": self.name_edit.text().strip(),
            "address": self.address_edit.text().strip(),
            "client_name": self.client_edit.text().strip(),
            "start_date": self.start_date.date().toPython(),
            "planned_end_date": self.end_date.date().toPython(),
            "budget": round(self.budget_spin.value(), 2),
            "status": self.status_combo.currentData(),
        }


class SiteCardDialog(QDialog):
    """Detailed read-only card showing stages, employees, materials, equipment, and budget."""

    def __init__(self, details: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.details = details
        self.setMinimumSize(920, 620)
        self._build_ui()

    def _build_ui(self) -> None:
        site = self.details["site"]
        self.setWindowTitle(tr("sites.card_title", name=site["name"]))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        # Header info
        header = QHBoxLayout()
        info_col = QVBoxLayout()
        info_col.setSpacing(4)
        title = QLabel(site["name"])
        title.setObjectName("PageTitle")
        meta = QLabel(
            f"{tr('sites.card_address', address=site['address'])}   |   "
            f"{tr('sites.card_client', client=site['client_name'])}   |   "
            f"{tr('sites.card_dates', start=site['start_date'], end=site['planned_end_date'])}"
        )
        meta.setObjectName("PageSubtitle")
        meta.setWordWrap(True)
        info_col.addWidget(title)
        info_col.addWidget(meta)
        header.addLayout(info_col, stretch=1)

        prog_col = QVBoxLayout()
        site_status_label = tr(f"status.site.{site['status']}")
        prog_lbl = QLabel(f"{tr('sites.col_status')}: {site_status_label}")
        prog_lbl.setStyleSheet("font-weight: 600;")
        prog_bar = QProgressBar()
        prog_bar.setRange(0, 100)
        pct = int(round(float(self.details["avg_progress"])))
        prog_bar.setValue(pct)
        prog_bar.setFormat(f"{pct}%")
        prog_bar.setMinimumWidth(190)
        prog_col.addWidget(prog_lbl)
        prog_col.addWidget(prog_bar)
        header.addLayout(prog_col)
        layout.addLayout(header)

        # 4 financial cards
        fin_row = QHBoxLayout()
        fin_row.setSpacing(10)

        c_budget = KPICard("#2563EB")
        c_budget.set_data(tr("sites.card_budget"), format_money(site["budget"]), "")

        c_stages = KPICard("#8B5CF6")
        c_stages.set_data(
            tr("sites.card_stages_cost"), format_money(self.details["stages_cost"]), ""
        )

        c_mats = KPICard("#F59E0B")
        c_mats.set_data(
            tr("sites.card_materials_cost"), format_money(self.details["materials_cost"]), ""
        )

        rem = float(self.details["remaining_budget"])
        c_rem = KPICard("#10B981" if rem >= 0 else "#EF4444")
        c_rem.set_data(tr("sites.card_remaining"), format_money(rem), "")

        for card in (c_budget, c_stages, c_mats, c_rem):
            fin_row.addWidget(card)
        layout.addLayout(fin_row)

        # Tabs
        tabs = QTabWidget()

        # Tab 1: Stages
        stages = self.details["stages"]
        stages_tbl = QTableWidget(len(stages), 6)
        configure_table(stages_tbl)
        stages_tbl.setHorizontalHeaderLabels(
            [
                tr("stages.col_stage_name"),
                tr("stages.col_foreman"),
                tr("stages.col_start"),
                tr("stages.col_end"),
                tr("stages.col_progress"),
                tr("stages.col_cost"),
            ]
        )
        for r, st in enumerate(stages):
            stages_tbl.setItem(r, 0, make_item(localized_field(st, "stage_name_ru", "stage_name_ky")))
            stages_tbl.setItem(r, 1, make_item(st.get("foreman_name") or tr("common.not_assigned")))
            stages_tbl.setItem(r, 2, make_item(str(st["start_date"]), align=Qt.AlignmentFlag.AlignCenter))
            stages_tbl.setItem(r, 3, make_item(str(st["end_date"]), align=Qt.AlignmentFlag.AlignCenter))
            stages_tbl.setItem(r, 4, make_item(f"{st['progress_percent']}%", align=Qt.AlignmentFlag.AlignCenter))
            stages_tbl.setItem(
                r, 5, make_item(format_money(st["stage_cost"]), align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            )
        stages_tbl.resizeColumnsToContents()
        tabs.addTab(stages_tbl, tr("sites.card_tab_stages", count=len(stages)))

        # Tab 2: Employees
        employees = self.details["employees"]
        emp_tbl = QTableWidget(len(employees), 5)
        configure_table(emp_tbl)
        emp_tbl.setHorizontalHeaderLabels(
            [
                tr("staff.col_emp_name"),
                tr("staff.col_emp_role"),
                tr("staff.col_emp_phone"),
                tr("staff.col_emp_rate"),
                tr("staff.col_emp_status"),
            ]
        )
        for r, emp in enumerate(employees):
            emp_tbl.setItem(r, 0, make_item(emp["full_name"]))
            emp_tbl.setItem(r, 1, make_item(localized_field(emp, "role_ru", "role_ky")))
            emp_tbl.setItem(r, 2, make_item(emp["phone"]))
            emp_tbl.setItem(
                r, 3, make_item(format_money(emp["daily_rate"]), align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            )
            emp_tbl.setItem(r, 4, make_item(tr(f"status.employee.{emp['status']}"), align=Qt.AlignmentFlag.AlignCenter))
        emp_tbl.resizeColumnsToContents()
        tabs.addTab(emp_tbl, tr("sites.card_tab_staff", count=len(employees)))

        # Tab 3: Materials
        allocs = self.details["allocations"]
        mat_tbl = QTableWidget(len(allocs), 5)
        configure_table(mat_tbl)
        mat_tbl.setHorizontalHeaderLabels(
            [
                tr("materials.col_alloc_date"),
                tr("materials.col_alloc_material"),
                tr("materials.col_alloc_qty"),
                tr("materials.col_alloc_cost"),
                tr("materials.col_alloc_issued"),
            ]
        )
        for r, al in enumerate(allocs):
            mat_tbl.setItem(r, 0, make_item(str(al["allocation_date"]), align=Qt.AlignmentFlag.AlignCenter))
            mat_tbl.setItem(r, 1, make_item(localized_field(al, "name_ru", "name_ky")))
            mat_tbl.setItem(
                r, 2, make_item(f"{format_number(al['quantity'])} {al['unit']}", align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            )
            mat_tbl.setItem(
                r, 3, make_item(format_money(al["total_cost"]), align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            )
            mat_tbl.setItem(r, 4, make_item(al["issued_by"]))
        mat_tbl.resizeColumnsToContents()
        tabs.addTab(mat_tbl, tr("sites.card_tab_materials", count=len(allocs)))

        # Tab 4: Equipment
        equip = self.details["equipment"]
        eq_tbl = QTableWidget(len(equip), 3)
        configure_table(eq_tbl)
        eq_tbl.setHorizontalHeaderLabels(
            [
                tr("staff.col_eq_name"),
                tr("staff.col_eq_plate"),
                tr("staff.col_eq_status"),
            ]
        )
        for r, eq in enumerate(equip):
            eq_tbl.setItem(r, 0, make_item(localized_field(eq, "name", "name_ky")))
            eq_tbl.setItem(r, 1, make_item(eq["plate_number"], align=Qt.AlignmentFlag.AlignCenter))
            eq_tbl.setItem(r, 2, make_item(tr(f"status.equipment.{eq['status']}"), align=Qt.AlignmentFlag.AlignCenter))
        eq_tbl.resizeColumnsToContents()
        tabs.addTab(eq_tbl, tr("sites.card_tab_equipment", count=len(equip)))

        layout.addWidget(tabs, stretch=1)

        close_row = QHBoxLayout()
        close_row.addStretch()
        close_btn = QPushButton(tr("common.close"))
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        layout.addLayout(close_row)
