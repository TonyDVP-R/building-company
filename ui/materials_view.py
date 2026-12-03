"""Materials warehouse and site allocations view."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from database.repository import ConstructionRepository
from locales.i18n import i18n, tr
from ui.widgets import (
    confirm_delete,
    configure_table,
    format_money,
    format_number,
    get_selected_row_id,
    handle_repo_error,
    localized_field,
    make_item,
    show_info,
    show_warning,
)


class MaterialFormDialog(QDialog):
    """Add or edit a construction material in the warehouse directory."""

    def __init__(
        self, material: dict[str, Any] | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._material = material
        self.setMinimumWidth(450)
        self._build_ui()
        if material:
            self._populate(material)

    def _build_ui(self) -> None:
        self.setWindowTitle(
            tr("materials.form_edit_title") if self._material else tr("materials.form_add_title")
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(10)

        self.name_ru_edit = QLineEdit()
        self.name_ky_edit = QLineEdit()
        self.unit_edit = QLineEdit()
        self.unit_edit.setPlaceholderText("т / м³ / шт / кг / м²")

        self.price_spin = QDoubleSpinBox()
        self.price_spin.setRange(0, 99_999_999.99)
        self.price_spin.setDecimals(2)
        self.price_spin.setSuffix(f" {tr('app.currency')}")

        self.stock_spin = QDoubleSpinBox()
        self.stock_spin.setRange(0, 99_999_999.99)
        self.stock_spin.setDecimals(2)

        self.min_stock_spin = QDoubleSpinBox()
        self.min_stock_spin.setRange(0, 99_999_999.99)
        self.min_stock_spin.setDecimals(2)
        self.min_stock_spin.setValue(20.0)

        form.addRow(tr("materials.field_name_ru"), self.name_ru_edit)
        form.addRow(tr("materials.field_name_ky"), self.name_ky_edit)
        form.addRow(tr("materials.field_unit"), self.unit_edit)
        form.addRow(tr("materials.field_price"), self.price_spin)
        form.addRow(tr("materials.field_stock"), self.stock_spin)
        form.addRow(tr("materials.field_min_stock"), self.min_stock_spin)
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

    def _populate(self, mat: dict[str, Any]) -> None:
        self.name_ru_edit.setText(mat["name_ru"])
        self.name_ky_edit.setText(mat.get("name_ky") or "")
        self.unit_edit.setText(mat["unit"])
        self.price_spin.setValue(float(mat["unit_price"]))
        self.stock_spin.setValue(float(mat["stock_quantity"]))
        self.min_stock_spin.setValue(float(mat["min_stock"]))

    def _on_save(self) -> None:
        if not self.name_ru_edit.text().strip() or not self.unit_edit.text().strip():
            show_warning(self, tr("materials.err_required"))
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        ru_name = self.name_ru_edit.text().strip()
        ky_name = self.name_ky_edit.text().strip() or ru_name
        return {
            "name_ru": ru_name,
            "name_ky": ky_name,
            "unit": self.unit_edit.text().strip(),
            "unit_price": round(self.price_spin.value(), 2),
            "stock_quantity": round(self.stock_spin.value(), 2),
            "min_stock": round(self.min_stock_spin.value(), 2),
        }


class RestockDialog(QDialog):
    """Add stock quantity to an existing material."""

    def __init__(self, material: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._material = material
        self.setMinimumWidth(380)
        self._build_ui()

    def _build_ui(self) -> None:
        self.setWindowTitle(tr("materials.restock_title"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        name = localized_field(self._material, "name_ru", "name_ky")
        layout.addWidget(QLabel(tr("materials.restock_material", name=name)))
        layout.addWidget(
            QLabel(
                tr(
                    "materials.restock_current",
                    qty=format_number(self._material["stock_quantity"]),
                    unit=self._material["unit"],
                )
            )
        )

        form = QFormLayout()
        self.qty_spin = QDoubleSpinBox()
        self.qty_spin.setRange(0.01, 99_999_999.99)
        self.qty_spin.setDecimals(2)
        self.qty_spin.setValue(10.0)
        self.qty_spin.setSuffix(f" {self._material['unit']}")
        form.addRow(tr("materials.restock_add_qty"), self.qty_spin)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton(tr("common.cancel"))
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(tr("common.save"))
        save_btn.setProperty("variant", "success")
        save_btn.clicked.connect(self.accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        layout.addLayout(btns)

    def add_quantity(self) -> float:
        return round(self.qty_spin.value(), 2)


class MaterialAllocationDialog(QDialog):
    """Allocate/write off materials from central warehouse to a construction site."""

    def __init__(
        self,
        sites: list[dict[str, Any]],
        materials: list[dict[str, Any]],
        preselected_material_id: int | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._sites = sites
        self._materials = materials
        self._preselected_id = preselected_material_id
        self.setMinimumWidth(460)
        self._build_ui()

    def _build_ui(self) -> None:
        self.setWindowTitle(tr("materials.alloc_title"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        self.site_combo = QComboBox()
        for s in self._sites:
            self.site_combo.addItem(s["name"], s["id"])

        self.material_combo = QComboBox()
        for mat in self._materials:
            label = f"{localized_field(mat, 'name_ru', 'name_ky')} ({mat['unit']})"
            self.material_combo.addItem(label, mat)
        if self._preselected_id is not None:
            for idx in range(self.material_combo.count()):
                if self.material_combo.itemData(idx)["id"] == self._preselected_id:
                    self.material_combo.setCurrentIndex(idx)
                    break

        self.avail_lbl = QLabel()
        self.avail_lbl.setObjectName("KPISub")

        self.qty_spin = QDoubleSpinBox()
        self.qty_spin.setRange(0.01, 99_999_999.99)
        self.qty_spin.setDecimals(2)
        self.qty_spin.setValue(1.0)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setDate(QDate.currentDate())

        self.issued_edit = QLineEdit()
        self.issued_edit.setPlaceholderText("Токтосунов Б. А.")

        self.total_lbl = QLabel()
        self.total_lbl.setStyleSheet("font-weight: 700; font-size: 14px;")

        self.material_combo.currentIndexChanged.connect(self._update_preview)
        self.qty_spin.valueChanged.connect(self._update_preview)

        form.addRow(tr("materials.alloc_site"), self.site_combo)
        form.addRow(tr("materials.alloc_material"), self.material_combo)
        form.addRow("", self.avail_lbl)
        form.addRow(tr("materials.alloc_qty"), self.qty_spin)
        form.addRow(tr("materials.alloc_date"), self.date_edit)
        form.addRow(tr("materials.alloc_issued"), self.issued_edit)
        layout.addLayout(form)
        layout.addWidget(self.total_lbl)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton(tr("common.cancel"))
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(tr("materials.allocate_btn"))
        save_btn.setProperty("variant", "primary")
        save_btn.clicked.connect(self._on_save)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        layout.addLayout(btns)

        self._update_preview()

    def _update_preview(self) -> None:
        mat = self.material_combo.currentData()
        if not mat:
            return
        self.avail_lbl.setText(
            tr(
                "materials.alloc_available",
                qty=format_number(mat["stock_quantity"]),
                unit=mat["unit"],
                price=format_number(mat["unit_price"]),
            )
        )
        self.qty_spin.setSuffix(f" {mat['unit']}")
        total = self.qty_spin.value() * float(mat["unit_price"])
        self.total_lbl.setText(tr("materials.alloc_preview", total=format_number(total)))

    def _on_save(self) -> None:
        if (
            self.site_combo.currentData() is None
            or self.material_combo.currentData() is None
            or not self.issued_edit.text().strip()
        ):
            show_warning(self, tr("materials.err_required"))
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        mat = self.material_combo.currentData()
        return {
            "site_id": self.site_combo.currentData(),
            "material_id": mat["id"],
            "quantity": round(self.qty_spin.value(), 2),
            "allocation_date": self.date_edit.date().toPython(),
            "issued_by": self.issued_edit.text().strip(),
        }


class MaterialsView(QWidget):
    """Warehouse stock and site material allocations view."""

    data_changed = Signal()

    def __init__(self, repo: ConstructionRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self._materials_cache: list[dict[str, Any]] = []
        self._allocations_cache: list[dict[str, Any]] = []
        self._build_ui()
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        self.alert_banner = QLabel()
        self.alert_banner.setObjectName("AlertBanner")
        self.alert_banner.setVisible(False)
        root.addWidget(self.alert_banner)

        self.tabs = QTabWidget()

        # Tab 1: Warehouse Stock
        stock_tab = QWidget()
        stock_layout = QVBoxLayout(stock_tab)
        stock_layout.setContentsMargins(12, 12, 12, 12)
        stock_layout.setSpacing(10)

        tbar = QHBoxLayout()
        tbar.setSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.setMinimumWidth(220)
        self.search_input.textChanged.connect(self._load_materials)

        self.low_only_chk = QCheckBox()
        self.low_only_chk.stateChanged.connect(self._load_materials)

        self.add_btn = QPushButton()
        self.add_btn.setProperty("variant", "primary")
        self.add_btn.clicked.connect(self._on_add_material)

        self.restock_btn = QPushButton()
        self.restock_btn.setProperty("variant", "success")
        self.restock_btn.clicked.connect(self._on_restock)

        self.allocate_btn = QPushButton()
        self.allocate_btn.setProperty("variant", "primary")
        self.allocate_btn.clicked.connect(self._on_allocate)

        self.edit_btn = QPushButton()
        self.edit_btn.clicked.connect(self._on_edit_material)

        self.delete_btn = QPushButton()
        self.delete_btn.setProperty("variant", "danger")
        self.delete_btn.clicked.connect(self._on_delete_material)

        tbar.addWidget(self.search_input, stretch=1)
        tbar.addWidget(self.low_only_chk)
        tbar.addWidget(self.add_btn)
        tbar.addWidget(self.restock_btn)
        tbar.addWidget(self.allocate_btn)
        tbar.addWidget(self.edit_btn)
        tbar.addWidget(self.delete_btn)
        stock_layout.addLayout(tbar)

        self.stock_table = QTableWidget(0, 6)
        configure_table(self.stock_table)
        stock_layout.addWidget(self.stock_table, stretch=1)

        # Tab 2: Allocations Journal
        alloc_tab = QWidget()
        alloc_layout = QVBoxLayout(alloc_tab)
        alloc_layout.setContentsMargins(12, 12, 12, 12)
        alloc_layout.setSpacing(10)

        abar = QHBoxLayout()
        self.alloc_site_lbl = QLabel()
        self.alloc_site_filter = QComboBox()
        self.alloc_site_filter.setMinimumWidth(220)
        self.alloc_site_filter.currentIndexChanged.connect(self._load_allocations)

        self.alloc_btn2 = QPushButton()
        self.alloc_btn2.setProperty("variant", "primary")
        self.alloc_btn2.clicked.connect(self._on_allocate)

        abar.addWidget(self.alloc_site_lbl)
        abar.addWidget(self.alloc_site_filter)
        abar.addStretch()
        abar.addWidget(self.alloc_btn2)
        alloc_layout.addLayout(abar)

        self.alloc_table = QTableWidget(0, 6)
        configure_table(self.alloc_table)
        alloc_layout.addWidget(self.alloc_table, stretch=1)

        self.tabs.addTab(stock_tab, "")
        self.tabs.addTab(alloc_tab, "")
        root.addWidget(self.tabs, stretch=1)

    def retranslate_ui(self) -> None:
        self.tabs.setTabText(0, tr("materials.tab_stock"))
        self.tabs.setTabText(1, tr("materials.tab_allocations"))
        self.search_input.setPlaceholderText(tr("materials.search_placeholder"))
        self.low_only_chk.setText(tr("materials.low_stock_only"))
        self.add_btn.setText(tr("materials.add_btn"))
        self.restock_btn.setText(tr("materials.restock_btn"))
        self.allocate_btn.setText(tr("materials.allocate_btn"))
        self.alloc_btn2.setText(tr("materials.allocate_btn"))
        self.edit_btn.setText(tr("common.edit"))
        self.delete_btn.setText(tr("common.delete"))
        self.alloc_site_lbl.setText(tr("stages.filter_site"))

        if self.alloc_site_filter.count() > 0:
            self.alloc_site_filter.setItemText(0, tr("common.all_sites"))

        self.stock_table.setHorizontalHeaderLabels(
            [
                tr("materials.col_name"),
                tr("materials.col_unit"),
                tr("materials.col_price"),
                tr("materials.col_stock"),
                tr("materials.col_min_stock"),
                tr("materials.col_stock_status"),
            ]
        )
        self.alloc_table.setHorizontalHeaderLabels(
            [
                tr("materials.col_alloc_date"),
                tr("materials.col_alloc_site"),
                tr("materials.col_alloc_material"),
                tr("materials.col_alloc_qty"),
                tr("materials.col_alloc_cost"),
                tr("materials.col_alloc_issued"),
            ]
        )
        self._render_materials(self._materials_cache)
        self._render_allocations(self._allocations_cache)

    def refresh_data(self) -> None:
        try:
            selected_site = self.alloc_site_filter.currentData()
            sites = self.repo.list_sites()
            self.alloc_site_filter.blockSignals(True)
            self.alloc_site_filter.clear()
            self.alloc_site_filter.addItem(tr("common.all_sites"), None)
            for s in sites:
                self.alloc_site_filter.addItem(s["name"], s["id"])
            if selected_site is not None:
                idx = self.alloc_site_filter.findData(selected_site)
                if idx >= 0:
                    self.alloc_site_filter.setCurrentIndex(idx)
            self.alloc_site_filter.blockSignals(False)

            self._load_materials()
            self._load_allocations()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)

    def _load_materials(self) -> None:
        try:
            self._materials_cache = self.repo.list_materials(
                search=self.search_input.text(),
                low_stock_only=self.low_only_chk.isChecked(),
            )
            self._render_materials(self._materials_cache)
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)

    def _load_allocations(self) -> None:
        try:
            site_id = self.alloc_site_filter.currentData()
            self._allocations_cache = self.repo.list_allocations(site_id=site_id)
            self._render_allocations(self._allocations_cache)
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)

    def _render_materials(self, materials: list[dict[str, Any]]) -> None:
        low_count = sum(1 for m in materials if m.get("is_low_stock"))
        if low_count > 0:
            self.alert_banner.setText(tr("materials.low_stock_alert", count=low_count))
            self.alert_banner.setVisible(True)
        else:
            self.alert_banner.setVisible(False)

        self.stock_table.setRowCount(len(materials))
        for r, mat in enumerate(materials):
            is_low = bool(mat.get("is_low_stock"))
            bg = "#FEE2E2" if is_low else None
            fg = "#991B1B" if is_low else None

            self.stock_table.setItem(
                r,
                0,
                make_item(
                    localized_field(mat, "name_ru", "name_ky"),
                    mat["id"],
                    fg_color=fg,
                    bg_color=bg,
                    bold=True,
                ),
            )
            self.stock_table.setItem(
                r, 1, make_item(mat["unit"], align=Qt.AlignmentFlag.AlignCenter, fg_color=fg, bg_color=bg)
            )
            self.stock_table.setItem(
                r,
                2,
                make_item(
                    format_money(mat["unit_price"]),
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    fg_color=fg,
                    bg_color=bg,
                ),
            )
            self.stock_table.setItem(
                r,
                3,
                make_item(
                    f"{format_number(mat['stock_quantity'])} {mat['unit']}",
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    fg_color=fg,
                    bg_color=bg,
                    bold=is_low,
                ),
            )
            self.stock_table.setItem(
                r,
                4,
                make_item(
                    f"{format_number(mat['min_stock'])} {mat['unit']}",
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    fg_color=fg,
                    bg_color=bg,
                ),
            )
            self.stock_table.setItem(
                r,
                5,
                make_item(
                    tr("materials.status_low") if is_low else tr("materials.status_ok"),
                    align=Qt.AlignmentFlag.AlignCenter,
                    fg_color="#B91C1C" if is_low else "#047857",
                    bg_color=bg,
                    bold=is_low,
                ),
            )
        self.stock_table.resizeColumnsToContents()

    def _render_allocations(self, allocs: list[dict[str, Any]]) -> None:
        self.alloc_table.setRowCount(len(allocs))
        for r, al in enumerate(allocs):
            self.alloc_table.setItem(
                r,
                0,
                make_item(str(al["allocation_date"]), al["id"], align=Qt.AlignmentFlag.AlignCenter),
            )
            self.alloc_table.setItem(r, 1, make_item(al["site_name"], bold=True))
            self.alloc_table.setItem(
                r, 2, make_item(localized_field(al, "name_ru", "name_ky"))
            )
            self.alloc_table.setItem(
                r,
                3,
                make_item(
                    f"{format_number(al['quantity'])} {al['unit']}",
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                ),
            )
            self.alloc_table.setItem(
                r,
                4,
                make_item(
                    format_money(al["total_cost"]),
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                ),
            )
            self.alloc_table.setItem(r, 5, make_item(al["issued_by"]))
        self.alloc_table.resizeColumnsToContents()

    def _find_material(self, mat_id: int) -> dict[str, Any] | None:
        return next((m for m in self._materials_cache if m["id"] == mat_id), None)

    def _on_add_material(self) -> None:
        dlg = MaterialFormDialog(parent=self)
        if dlg.exec():
            try:
                self.repo.create_material(dlg.get_data())
                self._load_materials()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_edit_material(self) -> None:
        mat_id = get_selected_row_id(self.stock_table)
        if mat_id is None:
            return
        mat = self._find_material(mat_id)
        if not mat:
            return
        dlg = MaterialFormDialog(material=mat, parent=self)
        if dlg.exec():
            try:
                self.repo.update_material(mat_id, dlg.get_data())
                self._load_materials()
                self._load_allocations()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_restock(self) -> None:
        mat_id = get_selected_row_id(self.stock_table)
        if mat_id is None:
            return
        mat = self._find_material(mat_id)
        if not mat:
            return
        dlg = RestockDialog(mat, parent=self)
        if dlg.exec():
            try:
                self.repo.restock_material(mat_id, dlg.add_quantity())
                self._load_materials()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_allocate(self) -> None:
        try:
            sites = self.repo.list_sites()
            materials = self.repo.list_materials()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)
            return
        if not sites or not materials:
            show_warning(self, tr("common.no_data"))
            return

        selected_mat_id = get_selected_row_id(self.stock_table)
        dlg = MaterialAllocationDialog(
            sites=sites,
            materials=materials,
            preselected_material_id=selected_mat_id,
            parent=self,
        )
        if dlg.exec():
            data = dlg.get_data()
            try:
                total_cost = self.repo.allocate_material(
                    site_id=data["site_id"],
                    material_id=data["material_id"],
                    quantity=data["quantity"],
                    allocation_date=data["allocation_date"],
                    issued_by=data["issued_by"],
                    lang=i18n.lang,
                )
                show_info(
                    self,
                    tr("materials.alloc_success", total=format_number(total_cost)),
                )
                self._load_materials()
                self._load_allocations()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_delete_material(self) -> None:
        mat_id = get_selected_row_id(self.stock_table)
        if mat_id is None:
            return
        mat = self._find_material(mat_id)
        if not mat:
            return
        name = localized_field(mat, "name_ru", "name_ky")
        if confirm_delete(self, name):
            try:
                self.repo.delete_material(mat_id)
                self._load_materials()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)
