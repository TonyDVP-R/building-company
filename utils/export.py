"""Excel (.xlsx) export utilities for estimates, financial reports, and materials."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from locales.i18n import i18n, tr

HEADER_FILL = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
SUBHEADER_FILL = PatternFill(start_color="DBEAFE", end_color="DBEAFE", fill_type="solid")
LOW_STOCK_FILL = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
TOTAL_FILL = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")

TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="0F172A")
SUBTITLE_FONT = Font(name="Calibri", size=11, italic=True, color="475569")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
BOLD_FONT = Font(name="Calibri", size=11, bold=True, color="0F172A")
BODY_FONT = Font(name="Calibri", size=11, color="0F172A")

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)

MONEY_FMT = '#,##0.00'
QTY_FMT = '#,##0.00'


def _loc(row: dict[str, Any], ru_key: str, ky_key: str) -> str:
    if i18n.lang == "ky" and row.get(ky_key):
        return str(row[ky_key])
    return str(row.get(ru_key) or "")


def _auto_fit_columns(ws, min_width: int = 12, max_width: int = 45) -> None:
    for col_idx in range(1, ws.max_column + 1):
        max_len = 0
        col_letter = get_column_letter(col_idx)
        for row_idx in range(1, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[col_letter].width = max(min_width, min(max_width, max_len + 4))


def _style_header_row(ws, row_idx: int, col_count: int) -> None:
    for col_idx in range(1, col_count + 1):
        cell = ws.cell(row=row_idx, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[row_idx].height = 26


def _add_banner(ws, title: str, col_span: int) -> int:
    ws.cell(row=1, column=1, value=tr("excel.title_company")).font = TITLE_FONT
    ws.cell(row=2, column=1, value=title).font = Font(name="Calibri", size=12, bold=True, color="1E3A8A")
    ws.cell(
        row=3,
        column=1,
        value=tr("excel.generated_at", dt=datetime.now().strftime("%Y-%m-%d %H:%M")),
    ).font = SUBTITLE_FONT
    if col_span > 1:
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=col_span)
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=col_span)
        ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=col_span)
    return 5


def export_company_summary(file_path: str | Path, rows: list[dict[str, Any]]) -> None:
    """Export financial summary across all construction sites to .xlsx."""
    wb = Workbook()
    ws = wb.active
    ws.title = tr("excel.sheet_summary")[:31]

    headers = [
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
    start_row = _add_banner(ws, tr("excel.title_summary"), len(headers))

    for col_idx, text in enumerate(headers, start=1):
        ws.cell(row=start_row, column=col_idx, value=text)
    _style_header_row(ws, start_row, len(headers))

    cur_row = start_row + 1
    tot_budget = tot_stages = tot_mat = tot_spent = tot_rem = 0.0

    for item in rows:
        status_label = tr(f"status.site.{item['status']}")
        budget = float(item["budget"])
        stages_cost = float(item["stages_cost"])
        materials_cost = float(item["materials_cost"])
        total_spent = float(item["total_spent"])
        remaining = float(item["remaining_budget"])
        util = float(item["utilization_percent"])

        tot_budget += budget
        tot_stages += stages_cost
        tot_mat += materials_cost
        tot_spent += total_spent
        tot_rem += remaining

        values = [
            item["name"],
            status_label,
            f"{item['avg_progress']}%",
            budget,
            stages_cost,
            materials_cost,
            total_spent,
            remaining,
            f"{util}%",
        ]
        for col_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=cur_row, column=col_idx, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if col_idx in (4, 5, 6, 7, 8):
                cell.number_format = MONEY_FMT
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (3, 9):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")
        cur_row += 1

    # Totals row
    ws.cell(row=cur_row, column=1, value=tr("common.total"))
    totals_map = {
        4: tot_budget,
        5: tot_stages,
        6: tot_mat,
        7: tot_spent,
        8: tot_rem,
    }
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=cur_row, column=col_idx)
        if col_idx in totals_map:
            cell.value = totals_map[col_idx]
            cell.number_format = MONEY_FMT
            cell.alignment = Alignment(horizontal="right", vertical="center")
        cell.font = BOLD_FONT
        cell.fill = TOTAL_FILL
        cell.border = THIN_BORDER

    _auto_fit_columns(ws)
    wb.save(str(file_path))


def export_site_estimate(file_path: str | Path, details: dict[str, Any]) -> None:
    """Export single construction site estimate (summary + stages + material allocations)."""
    site = details["site"]
    stages = details["stages"]
    allocations = details["allocations"]

    wb = Workbook()

    # Sheet 1: Site Financial Summary
    ws_sum = wb.active
    ws_sum.title = tr("excel.sheet_summary")[:31]
    row_idx = _add_banner(ws_sum, tr("excel.title_site_estimate", name=site["name"]), 2)

    kv_rows = [
        (tr("sites.col_name"), site["name"]),
        (tr("excel.client"), site["client_name"]),
        (tr("excel.address"), site["address"]),
        (tr("common.status"), tr(f"status.site.{site['status']}")),
        (tr("sites.col_dates"), f"{site['start_date']} — {site['planned_end_date']}"),
        (tr("sites.col_progress"), f"{details['avg_progress']}%"),
        (tr("excel.budget"), float(site["budget"])),
        (tr("sites.card_stages_cost"), float(details["stages_cost"])),
        (tr("sites.card_materials_cost"), float(details["materials_cost"])),
        (tr("excel.total_spent"), float(details["total_spent"])),
        (tr("excel.remaining"), float(details["remaining_budget"])),
    ]
    for label, val in kv_rows:
        c1 = ws_sum.cell(row=row_idx, column=1, value=label)
        c2 = ws_sum.cell(row=row_idx, column=2, value=val)
        c1.font = BOLD_FONT
        c1.fill = TOTAL_FILL
        c1.border = THIN_BORDER
        c2.font = BODY_FONT
        c2.border = THIN_BORDER
        if isinstance(val, float):
            c2.number_format = MONEY_FMT
            c2.alignment = Alignment(horizontal="right", vertical="center")
        row_idx += 1
    _auto_fit_columns(ws_sum, min_width=24, max_width=55)

    # Sheet 2: Work Stages
    ws_stages = wb.create_sheet(title=tr("excel.sheet_stages")[:31])
    stage_headers = [
        tr("stages.col_stage_name"),
        tr("stages.col_foreman"),
        tr("stages.col_start"),
        tr("stages.col_end"),
        tr("stages.col_progress"),
        tr("stages.col_cost"),
        tr("stages.col_status"),
    ]
    s_row = _add_banner(ws_stages, f"{site['name']} — {tr('excel.sheet_stages')}", len(stage_headers))
    for col_idx, text in enumerate(stage_headers, start=1):
        ws_stages.cell(row=s_row, column=col_idx, value=text)
    _style_header_row(ws_stages, s_row, len(stage_headers))
    s_row += 1
    for st in stages:
        vals = [
            _loc(st, "stage_name_ru", "stage_name_ky"),
            st.get("foreman_name") or tr("common.not_assigned"),
            str(st["start_date"]),
            str(st["end_date"]),
            f"{st['progress_percent']}%",
            float(st["stage_cost"]),
            tr(f"status.stage.{st['status']}"),
        ]
        for col_idx, val in enumerate(vals, start=1):
            c = ws_stages.cell(row=s_row, column=col_idx, value=val)
            c.font = BODY_FONT
            c.border = THIN_BORDER
            if col_idx == 6:
                c.number_format = MONEY_FMT
                c.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx == 5:
                c.alignment = Alignment(horizontal="center", vertical="center")
        s_row += 1
    _auto_fit_columns(ws_stages)

    # Sheet 3: Material Allocations
    ws_alloc = wb.create_sheet(title=tr("excel.sheet_allocations")[:31])
    alloc_headers = [
        tr("materials.col_alloc_date"),
        tr("materials.col_alloc_material"),
        tr("materials.col_unit"),
        tr("materials.col_alloc_qty"),
        tr("materials.col_price"),
        tr("materials.col_alloc_cost"),
        tr("materials.col_alloc_issued"),
    ]
    a_row = _add_banner(ws_alloc, f"{site['name']} — {tr('excel.sheet_allocations')}", len(alloc_headers))
    for col_idx, text in enumerate(alloc_headers, start=1):
        ws_alloc.cell(row=a_row, column=col_idx, value=text)
    _style_header_row(ws_alloc, a_row, len(alloc_headers))
    a_row += 1
    for al in allocations:
        vals = [
            str(al["allocation_date"]),
            _loc(al, "name_ru", "name_ky"),
            al["unit"],
            float(al["quantity"]),
            float(al["unit_price"]),
            float(al["total_cost"]),
            al["issued_by"],
        ]
        for col_idx, val in enumerate(vals, start=1):
            c = ws_alloc.cell(row=a_row, column=col_idx, value=val)
            c.font = BODY_FONT
            c.border = THIN_BORDER
            if col_idx == 4:
                c.number_format = QTY_FMT
                c.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (5, 6):
                c.number_format = MONEY_FMT
                c.alignment = Alignment(horizontal="right", vertical="center")
        a_row += 1
    _auto_fit_columns(ws_alloc)

    wb.save(str(file_path))


def export_materials_stock(file_path: str | Path, materials: list[dict[str, Any]]) -> None:
    """Export central warehouse materials inventory to .xlsx."""
    wb = Workbook()
    ws = wb.active
    ws.title = tr("excel.sheet_materials")[:31]

    headers = [
        tr("materials.col_name"),
        tr("materials.col_unit"),
        tr("materials.col_price"),
        tr("materials.col_stock"),
        tr("materials.col_min_stock"),
        tr("materials.col_stock_status"),
    ]
    row_idx = _add_banner(ws, tr("excel.title_materials"), len(headers))
    for col_idx, text in enumerate(headers, start=1):
        ws.cell(row=row_idx, column=col_idx, value=text)
    _style_header_row(ws, row_idx, len(headers))
    row_idx += 1

    for mat in materials:
        is_low = bool(mat.get("is_low_stock"))
        vals = [
            _loc(mat, "name_ru", "name_ky"),
            mat["unit"],
            float(mat["unit_price"]),
            float(mat["stock_quantity"]),
            float(mat["min_stock"]),
            tr("materials.status_low") if is_low else tr("materials.status_ok"),
        ]
        for col_idx, val in enumerate(vals, start=1):
            c = ws.cell(row=row_idx, column=col_idx, value=val)
            c.font = BODY_FONT
            c.border = THIN_BORDER
            if is_low:
                c.fill = LOW_STOCK_FILL
            if col_idx == 3:
                c.number_format = MONEY_FMT
                c.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (4, 5):
                c.number_format = QTY_FMT
                c.alignment = Alignment(horizontal="right", vertical="center")
        row_idx += 1

    _auto_fit_columns(ws)
    wb.save(str(file_path))
