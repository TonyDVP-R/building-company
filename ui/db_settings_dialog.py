"""Database connection setup and initialization dialog."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config import DBConfig, load_db_config, save_db_config
from database.init_db import initialize_database, is_database_initialized, test_connection
from locales.i18n import tr
from ui.widgets import show_error, show_info, show_warning


class DBSettingsDialog(QDialog):
    """Modal dialog for configuring MySQL connection and initializing the schema."""

    def __init__(self, parent: QWidget | None = None, require_ready: bool = False) -> None:
        super().__init__(parent)
        self._require_ready = require_ready
        self.db_ready = False
        self.setMinimumWidth(460)
        self.setModal(True)
        self._build_ui()
        self._load_current()

    def _build_ui(self) -> None:
        self.setWindowTitle(tr("db_dialog.title"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        title = QLabel(tr("db_dialog.title"))
        title.setObjectName("PageTitle")
        subtitle = QLabel(tr("db_dialog.subtitle"))
        subtitle.setObjectName("PageSubtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        form = QFormLayout()
        form.setSpacing(10)

        self.host_edit = QLineEdit()
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(3306)
        self.user_edit = QLineEdit()
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.db_edit = QLineEdit()

        form.addRow(tr("db_dialog.host"), self.host_edit)
        form.addRow(tr("db_dialog.port"), self.port_spin)
        form.addRow(tr("db_dialog.user"), self.user_edit)
        form.addRow(tr("db_dialog.password"), self.password_edit)
        form.addRow(tr("db_dialog.database"), self.db_edit)
        layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.test_save_btn = QPushButton(tr("db_dialog.test_save_btn"))
        self.test_save_btn.setProperty("variant", "primary")
        self.test_save_btn.clicked.connect(self._on_test_and_save)

        self.init_btn = QPushButton(tr("db_dialog.init_db_btn"))
        self.init_btn.setProperty("variant", "success")
        self.init_btn.clicked.connect(self._on_init_db)

        self.close_btn = QPushButton(tr("common.close"))
        self.close_btn.clicked.connect(self.reject)

        btn_row.addWidget(self.test_save_btn)
        btn_row.addWidget(self.init_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.close_btn)
        layout.addLayout(btn_row)

    def _load_current(self) -> None:
        cfg = load_db_config()
        self.host_edit.setText(cfg.host)
        self.port_spin.setValue(cfg.port)
        self.user_edit.setText(cfg.user)
        self.password_edit.setText(cfg.password)
        self.db_edit.setText(cfg.database)

    def current_config(self) -> DBConfig:
        return DBConfig(
            host=self.host_edit.text().strip() or "localhost",
            port=self.port_spin.value(),
            user=self.user_edit.text().strip() or "root",
            password=self.password_edit.text(),
            database=self.db_edit.text().strip() or "kut_construction",
        )

    def _on_test_and_save(self) -> None:
        cfg = self.current_config()
        ok_server, err_server = test_connection(cfg, check_db=False)
        if not ok_server:
            show_error(self, tr("db_dialog.test_fail", error=err_server))
            return

        save_db_config(cfg)
        if is_database_initialized(cfg):
            self.db_ready = True
            show_info(self, tr("db_dialog.test_ok"))
            if self._require_ready:
                self.accept()
        else:
            show_warning(self, tr("db_dialog.test_ok_no_db", db=cfg.database))

    def _on_init_db(self) -> None:
        cfg = self.current_config()
        ok_server, err_server = test_connection(cfg, check_db=False)
        if not ok_server:
            show_error(self, tr("db_dialog.test_fail", error=err_server))
            return

        try:
            save_db_config(cfg)
            initialize_database(cfg, seed=True)
            self.db_ready = True
            show_info(self, tr("db_dialog.init_ok", db=cfg.database))
            self.accept()
        except Exception as exc:  # noqa: BLE001
            show_error(self, tr("db_dialog.init_fail", error=str(exc)))
