"""Work stages management view (schedule, foremen, progress %, cost)."""

from __future__ import annotations

from datetime import date
from typing import Any

from PySide6.QtCore import QDate, Qt, Signal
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
    QSlider,
    QSpinBox,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from database.repository import ConstructionRepository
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

STAGE_STATUSES = ["planned", "in_progress", "completed"]


class StageFormDialog(QDialog):
    """Add or edit a construction work stage."""

    def __init__(
        self,
        sites: list[dict[str, Any]],
        employees: list[dict[str, Any]],
        stage: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._sites = sites
        self._employees = employees
        self._stage = stage
        self.setMinimumWidth(480)
        self._build_ui()
        if stage:
            self._populate(stage)

    def _build_ui(self) -> None:
        self.setWindowTitle(
            tr("stages.form_edit_title") if self._stage else tr("stages.form_add_title")
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(10)

        self.site_combo = QComboBox()
        for s in self._sites:
            self.site_combo.addItem(s["name"], s["id"])

        self.name_ru_edit = QLineEdit()
        self.name_ky_edit = QLineEdit()

        self.foreman_combo = QComboBox()
        self.foreman_combo.addItem(tr("common.not_assigned"), None)
        for emp in self._employees:
            if emp["status"] != "dismissed":
                role_txt = localized_field(emp, "role_ru", "role_ky")
                self.foreman_combo.addItem(f"{emp['full_name']} ({role_txt})", emp["id"])

        self.start_date = QDateEdit()
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat("yyyy-MM-dd")
        self.start_date.setDate(QDate.currentDate())

        self.end_date = QDateEdit()
        self.end_date.setCalendarPopup(True)
        self.end_date.setDisplayFormat("yyyy-MM-dd")
        self.end_date.setDate(QDate.currentDate().addMonths(3))

        self.progress_spin = QSpinBox()
        self.progress_spin.setRange(0, 100)
        self.progress_spin.setSuffix("%")

        self.cost_spin = QDoubleSpinBox()
        self.cost_spin.setRange(0, 99_999_999_999.99)
        self.cost_spin.setDecimals(2)
        self.cost_spin.setSingleStep(500_000)
        self.cost_spin.setSuffix(f" {tr('app.currency')}")

        self.status_combo = QComboBox()
        for key in STAGE_STATUSES:
            self.status_combo.addItem(tr(f"status.stage.{key}"), key)

        form.addRow(tr("stages.field_site"), self.site_combo)
        form.addRow(tr("stages.field_name_ru"), self.name_ru_edit)
        form.addRow(tr("stages.field_name_ky"), self.name_ky_edit)
        form.addRow(tr("stages.field_foreman"), self.foreman_combo)
        form.addRow(tr("stages.field_start"), self.start_date)
        form.addRow(tr("stages.field_end"), self.end_date)
        form.addRow(tr("stages.field_progress"), self.progress_spin)
        form.addRow(tr("stages.field_cost"), self.cost_spin)
        form.addRow(tr("stages.field_status"), self.status_combo)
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

    def _populate(self, stage: dict[str, Any]) -> None:
        idx_s = self.site_combo.findData(stage["site_id"])
        if idx_s >= 0:
            self.site_combo.setCurrentIndex(idx_s)
        self.name_ru_edit.setText(stage["stage_name_ru"])
        self.name_ky_edit.setText(stage.get("stage_name_ky") or "")

        idx_f = self.foreman_combo.findData(stage.get("foreman_id"))
        if idx_f >= 0:
            self.foreman_combo.setCurrentIndex(idx_f)

        sd, ed = stage["start_date"], stage["end_date"]
        if isinstance(sd, date):
            self.start_date.setDate(QDate(sd.year, sd.month, sd.day))
        if isinstance(ed, date):
            self.end_date.setDate(QDate(ed.year, ed.month, ed.day))

        self.progress_spin.setValue(int(stage["progress_percent"]))
        self.cost_spin.setValue(float(stage["stage_cost"]))
        idx_st = self.status_combo.findData(stage["status"])
        if idx_st >= 0:
            self.status_combo.setCurrentIndex(idx_st)

    def _on_save(self) -> None:
        if self.site_combo.currentData() is None or not self.name_ru_edit.text().strip():
            show_warning(self, tr("stages.err_required"))
            return
        if self.end_date.date() < self.start_date.date():
            show_warning(self, tr("sites.err_dates"))
            return
        self.accept()

    def get_data(self) -> dict[str, Any]:
        ru_name = self.name_ru_edit.text().strip()
        ky_name = self.name_ky_edit.text().strip() or ru_name
        return {
            "site_id": self.site_combo.currentData(),
            "stage_name_ru": ru_name,
            "stage_name_ky": ky_name,
            "foreman_id": self.foreman_combo.currentData(),
            "start_date": self.start_date.date().toPython(),
            "end_date": self.end_date.date().toPython(),
            "progress_percent": self.progress_spin.value(),
            "stage_cost": round(self.cost_spin.value(), 2),
            "status": self.status_combo.currentData(),
        }


class StageProgressDialog(QDialog):
    """Quick dialog for updating stage completion % (0–100%) and status."""

    def __init__(self, stage: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._stage = stage
        self.setMinimumWidth(380)
        self._build_ui()

    def _build_ui(self) -> None:
        self.setWindowTitle(tr("stages.progress_dialog_title"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        stage_label = QLabel(
            f"<b>{self._stage['site_name']}</b> — "
            f"{localized_field(self._stage, 'stage_name_ru', 'stage_name_ky')}"
        )
        stage_label.setWordWrap(True)
        layout.addWidget(stage_label)

        row = QHBoxLayout()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.spin = QSpinBox()
        self.spin.setRange(0, 100)
        self.spin.setSuffix("%")

        self.slider.valueChanged.connect(self.spin.setValue)
        self.spin.valueChanged.connect(self.slider.setValue)
        self.spin.valueChanged.connect(self._auto_select_status)

        row.addWidget(self.slider, stretch=1)
        row.addWidget(self.spin)
        layout.addLayout(row)

        form = QFormLayout()
        self.status_combo = QComboBox()
        for key in STAGE_STATUSES:
            self.status_combo.addItem(tr(f"status.stage.{key}"), key)
        form.addRow(tr("stages.field_status"), self.status_combo)
        layout.addLayout(form)

        # Initialize values
        self.spin.setValue(int(self._stage["progress_percent"]))
        idx = self.status_combo.findData(self._stage["status"])
        if idx >= 0:
            self.status_combo.setCurrentIndex(idx)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton(tr("common.cancel"))
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(tr("common.save"))
        save_btn.setProperty("variant", "primary")
        save_btn.clicked.connect(self.accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        layout.addLayout(btns)

    def _auto_select_status(self, pct: int) -> None:
        if pct == 100:
            target = "completed"
        elif pct > 0:
            target = "in_progress"
        else:
            target = "planned"
        idx = self.status_combo.findData(target)
        if idx >= 0:
            self.status_combo.setCurrentIndex(idx)

    def get_values(self) -> tuple[int, str]:
        return self.spin.value(), str(self.status_combo.currentData())


class StagesView(QWidget):
    """Work stages schedule and progress tracking view."""

    data_changed = Signal()

    def __init__(self, repo: ConstructionRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self._stages_cache: list[dict[str, Any]] = []
        self._sites_cache: list[dict[str, Any]] = []
        self._build_ui()
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.site_lbl = QLabel()
        self.site_filter = QComboBox()
        self.site_filter.setMinimumWidth(210)
        self.site_filter.currentIndexChanged.connect(self._load_stages)

        self.status_lbl = QLabel()
        self.status_filter = QComboBox()
        self.status_filter.setMinimumWidth(150)
        self.status_filter.currentIndexChanged.connect(self._load_stages)

        self.add_btn = QPushButton()
        self.add_btn.setProperty("variant", "primary")
        self.add_btn.clicked.connect(self._on_add)

        self.progress_btn = QPushButton()
        self.progress_btn.setProperty("variant", "success")
        self.progress_btn.clicked.connect(self._on_update_progress)

        self.edit_btn = QPushButton()
        self.edit_btn.clicked.connect(self._on_edit)

        self.delete_btn = QPushButton()
        self.delete_btn.setProperty("variant", "danger")
        self.delete_btn.clicked.connect(self._on_delete)

        toolbar.addWidget(self.site_lbl)
        toolbar.addWidget(self.site_filter)
        toolbar.addWidget(self.status_lbl)
        toolbar.addWidget(self.status_filter)
        toolbar.addStretch()
        toolbar.addWidget(self.add_btn)
        toolbar.addWidget(self.progress_btn)
        toolbar.addWidget(self.edit_btn)
        toolbar.addWidget(self.delete_btn)
        root.addLayout(toolbar)

        self.table = QTableWidget(0, 8)
        configure_table(self.table)
        self.table.doubleClicked.connect(self._on_update_progress)
        root.addWidget(self.table, stretch=1)

    def retranslate_ui(self) -> None:
        self.site_lbl.setText(tr("stages.filter_site"))
        self.status_lbl.setText(tr("stages.filter_status"))
        self.add_btn.setText(tr("stages.add_btn"))
        self.progress_btn.setText(tr("stages.update_progress_btn"))
        self.edit_btn.setText(tr("common.edit"))
        self.delete_btn.setText(tr("common.delete"))

        if self.site_filter.count() > 0:
            self.site_filter.setItemText(0, tr("common.all_sites"))

        cur_status = self.status_filter.currentData()
        self.status_filter.blockSignals(True)
        self.status_filter.clear()
        self.status_filter.addItem(tr("common.filter_all"), "all")
        for key in STAGE_STATUSES:
            self.status_filter.addItem(tr(f"status.stage.{key}"), key)
        if cur_status:
            idx = self.status_filter.findData(cur_status)
            if idx >= 0:
                self.status_filter.setCurrentIndex(idx)
        self.status_filter.blockSignals(False)

        self.table.setHorizontalHeaderLabels(
            [
                tr("stages.col_site"),
                tr("stages.col_stage_name"),
                tr("stages.col_foreman"),
                tr("stages.col_start"),
                tr("stages.col_end"),
                tr("stages.col_progress"),
                tr("stages.col_cost"),
                tr("stages.col_status"),
            ]
        )
        self._render_table(self._stages_cache)

    def refresh_data(self) -> None:
        try:
            selected_site = self.site_filter.currentData()
            self._sites_cache = self.repo.list_sites()
            self.site_filter.blockSignals(True)
            self.site_filter.clear()
            self.site_filter.addItem(tr("common.all_sites"), None)
            for s in self._sites_cache:
                self.site_filter.addItem(s["name"], s["id"])
            if selected_site is not None:
                idx = self.site_filter.findData(selected_site)
                if idx >= 0:
                    self.site_filter.setCurrentIndex(idx)
            self.site_filter.blockSignals(False)
            self._load_stages()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)

    def _load_stages(self) -> None:
        try:
            site_id = self.site_filter.currentData()
            status = self.status_filter.currentData() or "all"
            self._stages_cache = self.repo.list_work_stages(site_id=site_id, status=status)
            self._render_table(self._stages_cache)
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)

    def _render_table(self, stages: list[dict[str, Any]]) -> None:
        self.table.setRowCount(len(stages))
        for r, st in enumerate(stages):
            self.table.setItem(r, 0, make_item(st["site_name"], st["id"], bold=True))
            self.table.setItem(
                r, 1, make_item(localized_field(st, "stage_name_ru", "stage_name_ky"))
            )
            self.table.setItem(
                r, 2, make_item(st.get("foreman_name") or tr("common.not_assigned"))
            )
            self.table.setItem(
                r, 3, make_item(str(st["start_date"]), align=Qt.AlignmentFlag.AlignCenter)
            )
            self.table.setItem(
                r, 4, make_item(str(st["end_date"]), align=Qt.AlignmentFlag.AlignCenter)
            )

            pct = int(st["progress_percent"])
            pbar = QProgressBar()
            pbar.setRange(0, 100)
            pbar.setValue(pct)
            pbar.setFormat(f"{pct}%")
            self.table.setCellWidget(r, 5, pbar)

            self.table.setItem(
                r,
                6,
                make_item(
                    format_money(st["stage_cost"]),
                    align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                ),
            )
            self.table.setItem(
                r,
                7,
                make_item(tr(f"status.stage.{st['status']}"), align=Qt.AlignmentFlag.AlignCenter),
            )
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(5, 130)

    def _find_stage(self, stage_id: int) -> dict[str, Any] | None:
        return next((s for s in self._stages_cache if s["id"] == stage_id), None)

    def _on_add(self) -> None:
        try:
            sites = self.repo.list_sites()
            employees = self.repo.list_employees()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)
            return

        dlg = StageFormDialog(sites=sites, employees=employees, parent=self)
        if dlg.exec():
            try:
                self.repo.create_work_stage(dlg.get_data())
                self._load_stages()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_edit(self) -> None:
        stage_id = get_selected_row_id(self.table)
        if stage_id is None:
            return
        stage = self._find_stage(stage_id)
        if not stage:
            return
        try:
            sites = self.repo.list_sites()
            employees = self.repo.list_employees()
        except Exception as exc:  # noqa: BLE001
            handle_repo_error(self, exc)
            return

        dlg = StageFormDialog(sites=sites, employees=employees, stage=stage, parent=self)
        if dlg.exec():
            try:
                self.repo.update_work_stage(stage_id, dlg.get_data())
                self._load_stages()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_update_progress(self) -> None:
        stage_id = get_selected_row_id(self.table)
        if stage_id is None:
            return
        stage = self._find_stage(stage_id)
        if not stage:
            return
        dlg = StageProgressDialog(stage, parent=self)
        if dlg.exec():
            pct, status = dlg.get_values()
            try:
                self.repo.update_stage_progress(stage_id, pct, status)
                self._load_stages()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)

    def _on_delete(self) -> None:
        stage_id = get_selected_row_id(self.table)
        if stage_id is None:
            return
        stage = self._find_stage(stage_id)
        if not stage:
            return
        name = localized_field(stage, "stage_name_ru", "stage_name_ky")
        if confirm_delete(self, name):
            try:
                self.repo.delete_work_stage(stage_id)
                self._load_stages()
                self.data_changed.emit()
            except Exception as exc:  # noqa: BLE001
                handle_repo_error(self, exc)
