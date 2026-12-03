"""Shared UI widgets, formatting helpers, and error handlers."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database.repository import (
    DatabaseConnectionError,
    InsufficientStockError,
    RecordInUseError,
    RepositoryError,
    ValidationError,
)
from locales.i18n import i18n, tr


def format_number(value: float | int, decimals: int = 2) -> str:
    """Format number with space thousands separator."""
    num = float(value)
    if decimals == 0 or num.is_integer():
        return f"{int(round(num)):,}".replace(",", " ")
    return f"{num:,.{decimals}f}".replace(",", " ")


def format_money(value: float | int) -> str:
    """Format monetary amount in KGS (сом)."""
    return f"{format_number(value, 0)} {tr('app.currency')}"


def localized_field(row: dict[str, Any], ru_key: str, ky_key: str) -> str:
    """Return KY value if current language is KY and populated, else RU value."""
    if i18n.lang == "ky":
        ky_val = row.get(ky_key)
        if ky_val:
            return str(ky_val)
    return str(row.get(ru_key) or "")


def configure_table(table: QTableWidget) -> None:
    """Apply consistent clean settings to a QTableWidget."""
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(36)
    table.horizontalHeader().setStretchLastSection(True)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    table.setSortingEnabled(False)


def make_item(
    text: str,
    user_data: Any = None,
    align: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
    fg_color: str | None = None,
    bg_color: str | None = None,
    bold: bool = False,
) -> QTableWidgetItem:
    """Create a configured QTableWidgetItem."""
    item = QTableWidgetItem(text)
    item.setTextAlignment(align)
    if user_data is not None:
        item.setData(Qt.ItemDataRole.UserRole, user_data)
    if fg_color:
        item.setForeground(QColor(fg_color))
    if bg_color:
        item.setBackground(QColor(bg_color))
    if bold:
        font = item.font()
        font.setBold(True)
        item.setFont(font)
    return item


def get_selected_row_id(table: QTableWidget) -> int | None:
    """Return UserRole integer ID from the first column of the selected row."""
    row = table.currentRow()
    if row < 0:
        return None
    item = table.item(row, 0)
    if item is None:
        return None
    val = item.data(Qt.ItemDataRole.UserRole)
    return int(val) if val is not None else None


def show_error(parent: QWidget | None, message: str) -> None:
    QMessageBox.critical(parent, tr("common.error_title"), message)


def show_warning(parent: QWidget | None, message: str) -> None:
    QMessageBox.warning(parent, tr("common.warning_title"), message)


def show_info(parent: QWidget | None, message: str) -> None:
    QMessageBox.information(parent, tr("common.success_title"), message)


def confirm_delete(parent: QWidget | None, name: str) -> bool:
    reply = QMessageBox.question(
        parent,
        tr("common.confirm_delete_title"),
        tr("common.confirm_delete_msg", name=name),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return reply == QMessageBox.StandardButton.Yes


def handle_repo_error(parent: QWidget | None, exc: Exception) -> None:
    """Display an appropriate localized error message for repository exceptions."""
    if isinstance(exc, InsufficientStockError):
        show_warning(
            parent,
            tr(
                "materials.err_insufficient",
                name=exc.material_name,
                available=format_number(exc.available),
                requested=format_number(exc.requested),
                unit=exc.unit,
            ),
        )
    elif isinstance(exc, RecordInUseError):
        show_warning(parent, tr("common.record_in_use"))
    elif isinstance(exc, ValidationError):
        show_warning(parent, str(exc))
    elif isinstance(exc, (DatabaseConnectionError, RepositoryError)):
        show_error(parent, tr("common.db_error", error=str(exc)))
    else:
        show_error(parent, str(exc))


class KPICard(QFrame):
    """Dashboard metric card."""

    def __init__(self, accent_color: str = "#2563EB", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("card", True)
        self.setMinimumHeight(104)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 14, 0)
        root.setSpacing(12)

        strip = QFrame()
        strip.setFixedWidth(5)
        strip.setStyleSheet(
            f"background-color: {accent_color}; border-top-left-radius: 10px; border-bottom-left-radius: 10px;"
        )
        root.addWidget(strip)

        body = QVBoxLayout()
        body.setContentsMargins(4, 12, 0, 12)
        body.setSpacing(4)

        self.title_lbl = QLabel("")
        self.title_lbl.setObjectName("KPITitle")
        self.value_lbl = QLabel("0")
        self.value_lbl.setObjectName("KPIValue")
        self.sub_lbl = QLabel("")
        self.sub_lbl.setObjectName("KPISub")

        body.addWidget(self.title_lbl)
        body.addWidget(self.value_lbl)
        body.addWidget(self.sub_lbl)
        body.addStretch()
        root.addLayout(body)

    def set_data(self, title: str, value: str, subtitle: str) -> None:
        self.title_lbl.setText(title)
        self.value_lbl.setText(value)
        self.sub_lbl.setText(subtitle)


class SiteProgressCard(QFrame):
    """Compact progress row/card for a construction site on Dashboard."""

    def __init__(
        self,
        name: str,
        status_text: str,
        status_key: str,
        progress: int,
        spent_text: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("card", True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(6)

        top = QHBoxLayout()
        name_lbl = QLabel(name)
        name_lbl.setStyleSheet("font-weight: 600; font-size: 13px;")
        top.addWidget(name_lbl)
        top.addStretch()

        badge = QLabel(status_text)
        color_map = {
            "building": ("#DBEAFE", "#1D4ED8"),
            "completed": ("#D1FAE5", "#047857"),
            "planning": ("#FEF3C7", "#B45309"),
            "suspended": ("#FEE2E2", "#B91C1C"),
        }
        bg, fg = color_map.get(status_key, ("#E2E8F0", "#334155"))
        badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; padding: 2px 8px; "
            "border-radius: 10px; font-size: 11px; font-weight: 600;"
        )
        top.addWidget(badge)
        layout.addLayout(top)

        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(max(0, min(100, int(round(progress)))))
        bar.setFormat(f"{int(round(progress))}%")
        layout.addWidget(bar)

        sub = QLabel(spent_text)
        sub.setObjectName("KPISub")
        layout.addWidget(sub)
