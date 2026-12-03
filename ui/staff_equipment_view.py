"""Employees/foremen and heavy equipment management view."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from database.repository import ConstructionRepository, ValidationError
from locales.i18n import tr
from ui.widgets import (
    confirm_delete,
    configure_table,
    format_money,
    get_selected_row_id,
    handle_repo_error,
    localized_field,
    make_item,
    show_warning,
)

EMPLOYEE_STATUSES = ["active", "on_leave", "dismissed"]
EQUIPMENT_STATUSES = ["working", "available", "maintenance"]


class EmployeeFormDialog(QDialog):
    """Add or edit an employee / foreman."""

    def __init__(
        self,
        sites: list[dict[str, Any]],
        employee: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._sites = sites
        self._emp = employee
        self.setMinimumWidth(460)
        self._build_ui()
        if employee:
            self._populate(employee)

    def _build_ui(self) -> None:
        self.setWindowTitle(
            tr("staff.emp_edit_title") if self._emp else tr("staff.emp_add_title")
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(10)

        self.name_edit = QLineEdit()
        self.role_ru_edit = QLineEdit()
        self.role_ky_edit = QLineEdit()
        self.phone_edit = QLineEdit()
        self.phone_edit.setPlaceholderText("+996 555 000-000")

        self.rate_spin = QDoubleSpinBox()
        self.rate_spin.setRange(0, 999_999.99)
        self.rate_spin.setDecimals(2)
        self.rate_spin.setValue(3500.0)
        self.rate_spin.setSuffix(f" {tr('app.currency')}")

        self.site_combo = QComboBox()
        self.site_combo.addItem(tr("common.not_assigned"), None)
        for s in self._sites:
            self.site_combo.addItem(s["name"], s["id"])

        self.status_combo = QComboBox()
        for key in EMPLOYEE_STATUSES:
            self.status_combo.addItem(tr(f"status.employee.{key}"), key)

        form.addRow(tr("staff.field_full_name"), self.name_edit)
        form.addRow(tr("staff.field_role_ru"), self.role_ru_edit)
        form.addRow(tr("staff.field_role_ky"), self.role_ky_edit)
        form.addRow(tr("staff.field_phone"), self.phone_edit)
        form.addRow(tr("staff.field_rate"), self.rate_spin)
        form.addRow(tr("staff.field_site"), self.site_combo)
        form.addRow(tr("staff.field_status"), self.status_combo)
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

    def _populate(self, emp: dict[str, Any]) -> None:
        self.name_edit.setText(emp["full_name"])
        self.role_ru_edit.setText(emp["role_ru"])
        self.role_ky_edit.setText(emp.get("role_ky") or "")
        self.phone_edit.setText(emp["phone"])
        self.rate_spin.setValue(float(emp["daily_rate"]))
        idx_site = self.site_combo.findData(emp.get("site_id"))
        if idx_site >= 0:
            self.site_combo.setCurrentIndex(idx_site)
        idx_st = self.status_combo.findData(emp["status"])
        if idx_st >= 0:
            self.status_combo.setCurrentIndex(idx_st)

    def _on_save(self) -> None:
        if (
            not self.name_edit.text().strip()
            or not self.role_ru_edit.text().strip()
            or not self.phone_edit.text().strip()
        ):
            show_warning(self, tr("staff.err_emp_required"))
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        role_ru = self.role_ru_edit.text().strip()
        role_ky = self.role_ky_edit.text().strip() or role_ru
        return {
            "full_name": self.name_edit.text().strip(),
            "role_ru": role_ru,
            "role_ky": role_ky,
            "phone": self.phone_edit.text().strip(),
            "daily_rate": round(self.rate_spin.value(), 2),
            "site_id": self.site_combo.currentData(),
            "status": self.status_combo.currentData(),
        }


class EquipmentFormDialog(QDialog):
    """Add or edit heavy equipment and assign it to a site."""

    def __init__(
        self,
        sites: list[dict[str, Any]],
        equipment: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._sites = sites
        self._eq = equipment
        self.setMinimumWidth(460)
        self._build_ui()
        if equipment:
            self._populate(equipment)

    def _build_ui(self) -> None:
        self.setWindowTitle(
            tr("staff.eq_edit_title") if self._eq else tr("staff.eq_add_title")
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(10)

        self.name_edit = QLineEdit()
        self.name_ky_edit = QLineEdit()
        self.plate_edit = QLineEdit()
        self.plate_edit.setPlaceholderText("01 KG 123 AB")

        self.site_combo = QComboBox()
        self.site_combo.addItem(tr("common.not_assigned"), None)
        for s in self._sites:
            self.site_combo.addItem(s["name"], s["id"])

        self.status_combo = QComboBox()
        for key in EQUIPMENT_STATUSES:
            self.status_combo.addItem(tr(f"status.equipment.{key}"), key)

        form.addRow(tr("staff.field_eq_name"), self.name_edit)
        form.addRow(tr("staff.field_eq_name_ky"), self.name_ky_edit)
        form.addRow(tr("staff.field_eq_plate"), self.plate_edit)
        form.addRow(tr("staff.field_site"), self.site_combo)
        form.addRow(tr("staff.field_status"), self.status_combo)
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

    def _populate(self, eq: dict[str, Any]) -> None:
        self.name_edit.setText(eq["name"])
        self.name_ky_edit.setText(eq.get("name_ky") or "")
        self.plate_edit.setText(eq["plate_number"])
        idx_site = self.site_combo.findData(eq.get("site_id"))
        if idx_site >= 0:
            self.site_combo.setCurrentIndex(idx_site)
        idx_st = self.status_combo.findData(eq["status"])
        if idx_st >= 0:
            self.status_combo.setCurrentIndex(idx_st)

    def _on_save(self) -> None:
        if not self.name_edit.text().strip() or not self.plate_edit.text().strip():
            show_warning(self, tr("staff.err_eq_required"))
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        name_ru = self.name_edit.text().strip()
        name_ky = self.name_ky_edit.text().strip() or name_ru
        return {
            "name": name_ru,
            "name_ky": name_ky,
            "plate_number": self.plate_edit.text().strip(),
            "site_id": self.site_combo.currentData(),
            "status": self.status_combo.currentData(),
        }


class StaffEquipmentView(QWidget):
    """Combined view for managing construction personnel and special equipment."""

    data_changed = Signal()

    def __init__(self, repo: ConstructionRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self._emp_cache: list[dict[str, Any]] = []
        self._eq_cache: list[dict[str, Any]] = []
        self._build_ui()
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        self.tabs = QTabWidget()

        # Tab 1: Employees
        emp_tab = QWidget()
        emp_layout = QVBoxLayout(emp_tab)
        emp_layout.setContentsMargins(12, 12, 12, 12)
        emp_layout.setSpacing(10)

        emp_bar = QHBoxLayout()
        emp_bar.setSpacing(8)
        self.emp_search = QLineEdit()
        self.emp_search.textChanged.connect(self._load_employees)
        self.emp_status = QComboBox()
        self.emp_status.setMinimumWidth(150)
        self.emp_status.currentIndexChanged.connect(self._load_employees)

        self.add_emp_btn = QPushButton()
        self.add_emp_btn.setProperty("variant", "primary")
        self.add_emp_btn.clicked.connect(self._on_add_emp)

        self.edit_emp_btn = QPushButton()
        self.edit_emp_btn.clicked.connect(self._on_edit_emp)

        self.del_emp_btn = QPushButton()
        self.del_emp_btn.setProperty("variant", "danger")
        self.del_emp_btn.clicked.connect(self._on_del_emp)

        emp_bar.addWidget(self.emp_search, stretch=1)
        emp_bar.addWidget(self.emp_status)
        emp_bar.addWidget(self.add_emp_btn)
        emp_bar.addWidget(self.edit_emp_btn)
        emp_bar.addWidget(self.del_emp_btn)
        emp_layout.addLayout(emp_bar)

        self.emp_table = QTableWidget(0, 6)
        configure_table(self.emp_table)
        self.emp_table.doubleClicked.connect(self._on_edit_emp)
        emp_layout.addWidget(self.emp_table, stretch=1)

        # Tab 2: Equipment
        eq_tab = QWidget()
        eq_layout = QVBoxLayout(eq_tab)
        eq_layout.setContentsMargins(12, 12, 12, 12)
        eq_layout.setSpacing(10)

        eq_bar = QHBoxLayout()
        eq_bar.setSpacing(8)
        self.eq_search = QLineEdit()
        self.eq_search.textChanged.connect(self._load_equipment)
        self.eq_status = QComboBox()
        self.eq_status.setMinimumWidth(150)
        self.eq_status.currentIndexChanged.connect(self._load_equipment)

        self.add_eq_btn = QPushButton()
        self.add_eq_btn.setProperty("variant", "primary")
        self.add_eq_btn.clicked.connect(self._on_add_eq)

        self.edit_eq_btn = QPushButton()
        self.edit_eq_btn.clicked.connect(self._on_edit_eq)

        self.del_eq_btn = QPushButton()
        self.del_eq_btn.setProperty("variant", "danger")
        self.del_eq_btn.clicked.connect(self._on_del_eq)

        eq_bar.addWidget(self.eq_search, stretch=1)
        eq_bar.addWidget(self.eq_status)
        eq_bar.addWidget(self.add_eq_btn)
        eq_bar.addWidget(self.edit_eq_btn)
        eq_bar.addWidget(self.del_eq_btn)
        eq_layout.addLayout(eq_bar)

        self.eq_table = QTableWidget(0, 4)
        configure_table(self.eq_table)
        self.eq_table.doubleClicked.connect(self._on_edit_eq)
        eq_layout.addWidget(self.eq_table, stretch=1)

        self.tabs.addTab(emp_tab, "")
        self.tabs.addTab(eq_tab, "")
        root.addWidget(self.tabs, stretch=1)

    def retranslate_ui(self) -> None:
        self.tabs.setTabText(0, tr("staff.tab_employees"))
        self.tabs.setTabText(1, tr("staff.tab_equipment"))

        self.emp_search.setPlaceholderText(tr("staff.search_emp"))
        self.eq_search.setPlaceholderText(tr("staff.search_eq"))
        self.add_emp_btn.setText(tr("staff.add_emp_btn"))
        self.edit_emp_btn.setText(tr("common.edit"))
        self.del_emp_btn.setText(tr("common.delete"))
        self.add_eq_btn.setText(tr("staff.add_eq_btn"))
        self.edit_eq_btn.setText(tr("common.edit"))
        self.del_eq_btn.setText(tr("common.delete"))

        cur_emp_st = self.emp_status.currentData()
        self.emp_status.blockSignals(True)
        self.emp_status.clear()
        self.emp_status.addItem(tr("common.filter_all"), "all")
        for key in EMPLOYEE_STATUSES:
            self.emp_status.addItem(tr(f"status.employee.{key}"), key)
        if cur_emp_st:
            idx = self.emp_status.findData(cur_emp_st)
            if idx >= 0:
                self.emp_status.setCurrentIndex(idx)
        self.emp_status.blockSignals(False)

        cur_eq_st = self.eq_status.currentData()
        self.eq_status.blockSignals(True)
        self.eq_status.clear()
        self.eq_status.addItem(tr("common.filter_all"), "all")
        for key in EQUIPMENT_STATUSES:
            self.eq_status.addItem(tr(f"status.equipment.{key}"), key)
        if cur_eq_st:
            idx = self.eq_status.findData(cur_eq_st)
            if idx >= 0:
                self.eq_status.setCurrentIndex(idx)
        self.eq_status.blockSignals(False)

        self.emp_table.setHorizontalHeaderLabels(
            [
                tr("staff.col_emp_name"),
                tr("staff.col_emp_role"),
                tr("staff.col_emp_phone"),
                tr("staff.col_emp_rate"),
                tr("staff.col_emp_site"),
                tr("staff.col_emp_status"),
            ]
        )
        self.eq_table.setHorizontalHeaderLabels(
            [
                tr("staff.col_eq_name"),
                tr("staff.col_eq_plate"),
                tr("staff.col_eq_site"),
                tr("staff.col_eq_status"),
            ]
        )
        self._render_employees(self._emp_cache)
        self._render_equipment(self._eq_cache)

    def refresh_data(self) -> None:
        self._load_employees()
        self._load_equipment()

    def _load_employees(self) -> None:
        try:
            self._emp_cache = self.repo.list_employees(
                search=self.emp_search.text(),
                status=self.emp_status.currentData() or "all",
            )
            self._render_employees(self._emp_cache)
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)

    def _load_equipment(self) -> None:
        try:
            self._eq_cache = self.repo.list_equipment(
                search=self.eq_search.text(),
                status=self.eq_status.currentData() or "all",
            )
            self._render_equipment(self._eq_cache)
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)

    def _render_employees(self, employees: list[dict[str, Any]]) -> None:
        self.emp_table.setRowCount(len(employees))
        for r, emp in enumerate(employees):
            self.emp_table.setItem(r, 0, make_item(emp["full_name"], emp["id"], bold=True))
            self.emp_table.setItem(r, 1, make_item(localized_field(emp, "role_ru", "role_ky")))
            self.emp_table.setItem(r, 2, make_item(emp["phone"]))
            self.emp_table.setItem(
                r,
                3,
                make_item(
                    format_money(emp["daily_rate"]),
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                ),
            )
            self.emp_table.setItem(
                r, 4, make_item(emp.get("site_name") or tr("common.not_assigned"))
            )
            self.emp_table.setItem(
                r,
                5,
                make_item(tr(f"status.employee.{emp['status']}"), align=Qt.AlignmentFlag.AlignCenter),
            )
        self.emp_table.resizeColumnsToContents()

    def _render_equipment(self, equipment: list[dict[str, Any]]) -> None:
        self.eq_table.setRowCount(len(equipment))
        for r, eq in enumerate(equipment):
            self.eq_table.setItem(
                r, 0, make_item(localized_field(eq, "name", "name_ky"), eq["id"], bold=True)
            )
            self.eq_table.setItem(
                r, 1, make_item(eq["plate_number"], align=Qt.AlignmentFlag.AlignCenter)
            )
            self.eq_table.setItem(
                r, 2, make_item(eq.get("site_name") or tr("common.not_assigned"))
            )
            self.eq_table.setItem(
                r,
                3,
                make_item(tr(f"status.equipment.{eq['status']}"), align=Qt.AlignmentFlag.AlignCenter),
            )
        self.eq_table.resizeColumnsToContents()

    # Employees CRUD
    def _on_add_emp(self) -> None:
        try:
            sites = self.repo.list_sites()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)
            return
        dlg = EmployeeFormDialog(sites=sites, parent=self)
        if dlg.exec():
            try:
                self.repo.create_employee(dlg.get_data())
                self._load_employees()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_edit_emp(self) -> None:
        emp_id = get_selected_row_id(self.emp_table)
        if emp_id is None:
            return
        emp = next((e for e in self._emp_cache if e["id"] == emp_id), None)
        if not emp:
            return
        try:
            sites = self.repo.list_sites()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)
            return
        dlg = EmployeeFormDialog(sites=sites, employee=emp, parent=self)
        if dlg.exec():
            try:
                self.repo.update_employee(emp_id, dlg.get_data())
                self._load_employees()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_del_emp(self) -> None:
        emp_id = get_selected_row_id(self.emp_table)
        if emp_id is None:
            return
        emp = next((e for e in self._emp_cache if e["id"] == emp_id), None)
        if not emp:
            return
        if confirm_delete(self, emp["full_name"]):
            try:
                self.repo.delete_employee(emp_id)
                self._load_employees()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    # Equipment CRUD
    def _on_add_eq(self) -> None:
        try:
            sites = self.repo.list_sites()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)
            return
        dlg = EquipmentFormDialog(sites=sites, parent=self)
        if dlg.exec():
            try:
                self.repo.create_equipment(dlg.get_data())
                self._load_equipment()
                self.data_changed.emit()
            except ValidationError:
                show_warning(self, tr("staff.err_eq_duplicate"))
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_edit_eq(self) -> None:
        eq_id = get_selected_row_id(self.eq_table)
        if eq_id is None:
            return
        eq = next((e for e in self._eq_cache if e["id"] == eq_id), None)
        if not eq:
            return
        try:
            sites = self.repo.list_sites()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)
            return
        dlg = EquipmentFormDialog(sites=sites, equipment=eq, parent=self)
        if dlg.exec():
            try:
                self.repo.update_equipment(eq_id, dlg.get_data())
                self._load_equipment()
                self.data_changed.emit()
            except ValidationError:
                show_warning(self, tr("staff.err_eq_duplicate"))
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_del_eq(self) -> None:
        eq_id = get_selected_row_id(self.eq_table)
        if eq_id is None:
            return
        eq = next((e for e in self._eq_cache if e["id"] == eq_id), None)
        if not eq:
            return
        name = localized_field(eq, "name", "name_ky")
        if confirm_delete(self, f"{name} ({eq['plate_number']})"):
            try:
                self.repo.delete_equipment(eq_id)
                self._load_equipment()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)
