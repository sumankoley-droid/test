"""Excel report for qa/system_tests.py: a Summary sheet whose counts are formulas over the
Test Cases sheet, and the Test Cases sheet itself (one row per test case)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

FONT = "Arial"
HEADER_FILL = PatternFill("solid", fgColor="DCE6F1")
THIN = Side(style="thin", color="B7C3D0")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
PASS_FILL, PASS_FONT = PatternFill("solid", fgColor="E2F0D9"), Font(name=FONT, size=10, bold=True, color="2E6B1F")
FAIL_FILL, FAIL_FONT = PatternFill("solid", fgColor="F8D7DA"), Font(name=FONT, size=10, bold=True, color="9C1C28")

CASE_HEADERS = [
    "Test case ID",
    "Module",
    "Test case (spec Section 12)",
    "Steps",
    "Expected result",
    "Actual result",
    "Status",
    "Evidence",
]
CASE_WIDTHS = [12, 20, 40, 56, 46, 62, 9, 30]


def _cell(
    ws,
    ref: str,
    value,
    *,
    bold: bool = False,
    size: int = 10,
    wrap: bool = False,
    fmt: str | None = None,
    border: bool = False,
    fill: PatternFill | None = None,
):
    cell = ws[ref]
    cell.value = value
    cell.font = Font(name=FONT, size=size, bold=bold)
    cell.alignment = Alignment(wrap_text=wrap, vertical="top")
    if fmt:
        cell.number_format = fmt
    if border:
        cell.border = BORDER
    if fill:
        cell.fill = fill
    return cell


def write_report(cases: Sequence, meta: dict[str, str], path: Path) -> Path:
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    sheet = wb.create_sheet("Test Cases")

    # --- Test Cases sheet
    for col, (header, width) in enumerate(zip(CASE_HEADERS, CASE_WIDTHS, strict=True), start=1):
        letter = sheet.cell(row=1, column=col).column_letter
        _cell(sheet, f"{letter}1", header, bold=True, wrap=True, border=True, fill=HEADER_FILL)
        sheet.column_dimensions[letter].width = width
    for row, c in enumerate(cases, start=2):
        values = [c.id, c.module, c.title, c.steps, c.expected, c.actual, c.status, c.evidence]
        for col, value in enumerate(values, start=1):
            letter = sheet.cell(row=row, column=col).column_letter
            _cell(sheet, f"{letter}{row}", value, wrap=True, border=True)
    last = len(cases) + 1
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:H{last}"
    sheet.conditional_formatting.add(
        f"G2:G{last}", CellIsRule(operator="equal", formula=['"Pass"'], fill=PASS_FILL, font=PASS_FONT)
    )
    sheet.conditional_formatting.add(
        f"G2:G{last}", CellIsRule(operator="equal", formula=['"Fail"'], fill=FAIL_FILL, font=FAIL_FONT)
    )

    # --- Summary sheet
    for letter, width in zip("ABCDE", (30, 14, 12, 12, 12), strict=True):
        summary.column_dimensions[letter].width = width
    _cell(summary, "A1", "TutorNest test execution report", bold=True, size=14)
    summary.merge_cells("A2:E2")
    _cell(
        summary,
        "A2",
        "Test cases from the spec's testing checklist (Tuition Management System.docx, "
        "Section 12), run against a live deployment, plus page and background-job checks.",
        wrap=True,
    )
    summary.row_dimensions[2].height = 30

    row = 4
    for label, value in meta.items():
        _cell(summary, f"A{row}", label, bold=True, wrap=True)
        summary.merge_cells(f"B{row}:E{row}")
        _cell(summary, f"B{row}", value, wrap=True)
        row += 1

    row += 1
    header_row = row
    for letter, header in zip("ABCDE", ("Module", "Test cases", "Passed", "Failed", "Pass rate"), strict=True):
        _cell(summary, f"{letter}{row}", header, bold=True, border=True, fill=HEADER_FILL)
    modules = list(dict.fromkeys(c.module for c in cases))
    cases_range, modules_range, status_range = "'Test Cases'!$A:$A", "'Test Cases'!$B:$B", "'Test Cases'!$G:$G"
    for module in modules:
        row += 1
        _cell(summary, f"A{row}", module, border=True)
        _cell(summary, f"B{row}", f"=COUNTIF({modules_range},$A{row})", fmt="0", border=True)
        _cell(summary, f"C{row}", f'=COUNTIFS({modules_range},$A{row},{status_range},"Pass")', fmt="0", border=True)
        _cell(summary, f"D{row}", f'=COUNTIFS({modules_range},$A{row},{status_range},"Fail")', fmt="0", border=True)
        _cell(summary, f"E{row}", f'=IF(B{row}=0,"",C{row}/B{row})', fmt="0.0%", border=True)
    first, end = header_row + 1, row
    row += 1
    _cell(summary, f"A{row}", "Total", bold=True, border=True)
    for letter in "BCD":
        _cell(summary, f"{letter}{row}", f"=SUM({letter}{first}:{letter}{end})", bold=True, fmt="0", border=True)
    _cell(summary, f"E{row}", f'=IF(B{row}=0,"",C{row}/B{row})', bold=True, fmt="0.0%", border=True)
    row += 2
    summary.merge_cells(f"A{row}:E{row}")
    _cell(
        summary,
        f"A{row}",
        f"Counts are formulas over the Test Cases sheet ({cases_range.split('!')[0]}, "
        "one row per test case); filter that sheet by Status to see any failures.",
        wrap=True,
    )
    summary.row_dimensions[row].height = 30

    wb.calculation.fullCalcOnLoad = True  # Excel computes the formulas when the file opens
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path
