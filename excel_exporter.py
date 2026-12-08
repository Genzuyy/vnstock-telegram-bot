"""Export Vietnam stock end-of-day records to a color-coded, sector-grouped Excel workbook."""

from __future__ import annotations

from copy import copy
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Sequence

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from stock_fetcher import StockRecord

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="1F4E78")
SECTOR_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
SECTOR_FONT = Font(name="Calibri", size=11, bold=True, color="1F4E78")
VN30_HIGHLIGHT_FILL = PatternFill(start_color="FFF3CD", end_color="FFF3CD", fill_type="solid")
SUMMARY_HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="1F4E78")

THIN_BORDER = Border(
    left=Side(style="thin", color="D9D9D9"),
    right=Side(style="thin", color="D9D9D9"),
    top=Side(style="thin", color="D9D9D9"),
    bottom=Side(style="thin", color="D9D9D9"),
)

# Standard Vietnam stock price color styles: (font, fill)
PRICE_STYLES: dict[str, tuple[Font, PatternFill]] = {
    "ceiling": (
        Font(name="Calibri", size=11, bold=True, color="7B1FA2"),
        PatternFill(start_color="F3E5F5", end_color="F3E5F5", fill_type="solid"),
    ),
    "up": (
        Font(name="Calibri", size=11, bold=True, color="1B7F37"),
        PatternFill(start_color="E8F5E9", end_color="E8F5E9", fill_type="solid"),
    ),
    "unchanged": (
        Font(name="Calibri", size=11, bold=False, color="B26A00"),
        PatternFill(start_color="FFF8E1", end_color="FFF8E1", fill_type="solid"),
    ),
    "down": (
        Font(name="Calibri", size=11, bold=True, color="C62828"),
        PatternFill(start_color="FFEBEE", end_color="FFEBEE", fill_type="solid"),
    ),
    "floor": (
        Font(name="Calibri", size=11, bold=True, color="00838F"),
        PatternFill(start_color="E0F7FA", end_color="E0F7FA", fill_type="solid"),
    ),
}


def _price_state(rec: StockRecord) -> str:
    if rec.ceiling_price > 0 and rec.close_price >= rec.ceiling_price:
        return "ceiling"
    if rec.floor_price > 0 and rec.close_price <= rec.floor_price:
        return "floor"
    pct = rec.change_pct
    if pct > 0.05:
        return "up"
    if pct < -0.05:
        return "down"
    return "unchanged"


def _sector_stats(recs: Sequence[StockRecord]) -> tuple[int, int, int, int, int]:
    """Return (gainers, ceil_count, unchanged, losers, floor_count)."""
    gainers = sum(1 for r in recs if r.change_pct > 0.05)
    losers = sum(1 for r in recs if r.change_pct < -0.05)
    unchanged = len(recs) - gainers - losers
    ceil_cnt = sum(1 for r in recs if r.ceiling_price > 0 and r.close_price >= r.ceiling_price)
    floor_cnt = sum(1 for r in recs if r.floor_price > 0 and r.close_price <= r.floor_price)
    return gainers, ceil_cnt, unchanged, losers, floor_cnt


def _group_by_sector(records: Sequence[StockRecord]) -> list[tuple[str, list[StockRecord]]]:
    grouped: dict[str, list[StockRecord]] = defaultdict(list)
    for rec in records:
        grouped[rec.sector].append(rec)
    sector_names = sorted(grouped.keys(), key=lambda name: (name == "Ngành khác", name))
    return [(name, sorted(grouped[name], key=lambda r: r.symbol)) for name in sector_names]


def export_stocks_to_excel(records: Sequence[StockRecord], output_path: str | Path) -> Path:
    """Create a color-coded, sector-grouped .xlsx report with summary sheet."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "Bang gia theo nganh"

    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    ws["A1"] = f"BÁO CÁO GIÁ CHỨNG KHOÁN CUỐI NGÀY THEO NGÀNH ({now_str})"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A1:J1")

    # Color legend row
    legend_items = [
        (2, "Tím = Tăng trần", "ceiling"),
        (3, "Xanh lá = Tăng giá", "up"),
        (4, "Vàng = Đứng giá", "unchanged"),
        (5, "Đỏ = Giảm giá", "down"),
        (6, "Xanh lơ = Giảm sàn", "floor"),
    ]
    ws.cell(row=2, column=1, value="Màu giá:").font = Font(name="Calibri", size=10, bold=True)
    for col_idx, label, state in legend_items:
        cell = ws.cell(row=2, column=col_idx, value=label)
        font, fill = PRICE_STYLES[state]
        cell.font = font
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER
    vn30_legend = ws.cell(row=2, column=7, value="Nền vàng + in đậm = Rổ VN30")
    vn30_legend.font = Font(name="Calibri", size=10, bold=True, color="7A5901")
    vn30_legend.fill = VN30_HIGHLIGHT_FILL
    vn30_legend.alignment = Alignment(horizontal="center", vertical="center")
    vn30_legend.border = THIN_BORDER

    headers = [
        "STT",
        "Mã giao dịch",
        "Tên công ty",
        "Ngành nghề",
        "Sàn",
        "Giá mở cửa (VND)",
        "Giá đóng cửa (VND)",
        "Giá trần (VND)",
        "Giá sàn (VND)",
        "Tổng kết cơ bản",
    ]

    header_row = 4
    for col_idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=title)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[header_row].height = 28
    ws.freeze_panes = "A5"

    sector_groups = _group_by_sector(records)
    current_row = header_row + 1
    stt = 1

    for sector_name, sector_recs in sector_groups:
        gainers, ceil_cnt, unchanged, losers, floor_cnt = _sector_stats(sector_recs)
        group_label = (
            f"NGÀNH {sector_name.upper()} — {len(sector_recs)} mã "
            f"(Tăng: {gainers}, Trần: {ceil_cnt} | Đứng: {unchanged} | Giảm: {losers}, Sàn: {floor_cnt})"
        )
        ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=len(headers))
        for col_idx in range(1, len(headers) + 1):
            gcell = ws.cell(row=current_row, column=col_idx)
            gcell.fill = SECTOR_FILL
            gcell.border = THIN_BORDER
        ws.cell(row=current_row, column=1, value=group_label).font = SECTOR_FONT
        ws.cell(row=current_row, column=1).alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[current_row].height = 22
        current_row += 1

        for rec in sector_recs:
            state = _price_state(rec)
            price_font, price_fill = PRICE_STYLES[state]
            row_values = [
                stt,
                rec.symbol,
                rec.company_name,
                rec.sector,
                rec.exchange or "-",
                rec.open_price,
                rec.close_price,
                rec.ceiling_price,
                rec.floor_price,
                rec.status_note,
            ]
            for col_idx, val in enumerate(row_values, start=1):
                cell = ws.cell(row=current_row, column=col_idx, value=val)
                cell.border = THIN_BORDER
                if col_idx in (1, 2, 5):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col_idx in (6, 7, 8, 9):
                    cell.number_format = "#,##0"
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")

                # Apply price color coding on Ticker, Close price, and Status note
                if col_idx in (2, 7, 10):
                    cell.font = price_font
                    cell.fill = price_fill
                elif col_idx == 8:
                    cell.font = PRICE_STYLES["ceiling"][0]
                elif col_idx == 9:
                    cell.font = PRICE_STYLES["floor"][0]

                # Bold + highlight VN30 rows (preserving price colors on Ticker, Close, and Status)
                if rec.is_vn30:
                    bold_font = copy(cell.font)
                    bold_font.bold = True
                    cell.font = bold_font
                    if col_idx not in (2, 7, 10):
                        cell.fill = VN30_HIGHLIGHT_FILL

            stt += 1
            current_row += 1

    # Auto-fit column widths on Sheet 1
    min_widths = {1: 6, 2: 14, 3: 38, 4: 26, 5: 8, 6: 18, 7: 18, 8: 16, 9: 16, 10: 22}
    for col_idx, min_w in min_widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = min_w

    # Sheet 2: Sector summary table
    ws2 = wb.create_sheet(title="Tong ket nganh")
    ws2["A1"] = f"TỔNG KẾT THEO NGÀNH NGHỀ ({now_str})"
    ws2["A1"].font = TITLE_FONT
    ws2.merge_cells("A1:G1")

    s_headers = ["Ngành nghề", "Tổng số mã", "Tăng giá", "Tăng trần", "Đứng giá", "Giảm giá", "Giảm sàn"]
    for col_idx, title in enumerate(s_headers, start=1):
        cell = ws2.cell(row=3, column=col_idx, value=title)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER
    ws2.row_dimensions[3].height = 26

    s_row = 4
    for sector_name, sector_recs in sector_groups:
        gainers, ceil_cnt, unchanged, losers, floor_cnt = _sector_stats(sector_recs)
        vals = [sector_name, len(sector_recs), gainers, ceil_cnt, unchanged, losers, floor_cnt]
        for col_idx, val in enumerate(vals, start=1):
            cell = ws2.cell(row=s_row, column=col_idx, value=val)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="left" if col_idx == 1 else "center", vertical="center")
            if col_idx == 3:
                cell.font = PRICE_STYLES["up"][0]
            elif col_idx == 4:
                cell.font = PRICE_STYLES["ceiling"][0]
            elif col_idx == 5:
                cell.font = PRICE_STYLES["unchanged"][0]
            elif col_idx == 6:
                cell.font = PRICE_STYLES["down"][0]
            elif col_idx == 7:
                cell.font = PRICE_STYLES["floor"][0]
        s_row += 1

    # Grand total row
    t_gainers, t_ceil, t_unchanged, t_losers, t_floor = _sector_stats(records)
    total_vals = ["TỔNG TOÀN SÀN", len(records), t_gainers, t_ceil, t_unchanged, t_losers, t_floor]
    for col_idx, val in enumerate(total_vals, start=1):
        cell = ws2.cell(row=s_row, column=col_idx, value=val)
        cell.font = SUMMARY_HEADER_FONT
        cell.fill = SECTOR_FILL
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="left" if col_idx == 1 else "center", vertical="center")

    for col_idx, width in {1: 28, 2: 14, 3: 12, 4: 12, 5: 12, 6: 12, 7: 12}.items():
        ws2.column_dimensions[get_column_letter(col_idx)].width = width

    wb.save(path)
    return path
