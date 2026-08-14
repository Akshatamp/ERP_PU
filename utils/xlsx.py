"""
Shared helpers for Excel (.xlsx) bulk-import features.

Each importing module builds on:
- XLSXTemplateField: description of one spreadsheet column
- generate_template_xlsx: produces a downloadable template workbook
- parse_xlsx: reads an uploaded workbook into row dicts
- xlsx_response: wraps a workbook into a download response
- ImportReport: aggregates per-row results for the validate/import flow
"""

from django.http import HttpResponse
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


class XLSXTemplateField:
    """Describes a single column of an import spreadsheet."""

    def __init__(self, header, key, required=False, choices=None, example=""):
        self.header = header
        self.key = key
        self.required = required
        self.choices = choices or []
        self.example = example

    def normalize(self, value):
        """Return a cleaned string value, or '' for empty cells."""
        if value is None:
            return ''
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value).strip()

    def validate(self, value):
        """Return an error message for a value, or None if valid."""
        normalized = self.normalize(value)
        if not normalized:
            if self.required:
                return f"{self.header} is required"
            return None
        if self.choices:
            allowed = {str(c).strip().lower() for c in self.choices}
            if normalized.lower() not in allowed:
                choices = ', '.join(str(c) for c in self.choices)
                return f"{self.header} must be one of: {choices}"
        return None


def generate_template_xlsx(fields, sheet_title="Import Template", note=""):
    """Build a template workbook from the given fields."""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="4F81BD")
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for col, field in enumerate(fields, start=1):
        cell = ws.cell(row=1, column=col, value=field.header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
        ws.column_dimensions[get_column_letter(col)].width = max(18, len(field.header) + 4)

    if note:
        note_cell = ws.cell(row=1, column=len(fields) + 2, value=note)
        note_cell.font = Font(italic=True, color="808080")

    ws.freeze_panes = "A2"
    return wb


def parse_xlsx(file_obj, fields):
    """
    Parse an uploaded workbook into row dicts.

    Returns a tuple (rows, header_errors):
    - rows: list of dicts mapping each field key to its raw cell value,
      plus a '_row' key holding the spreadsheet row number (1-based, header is row 1).
    - header_errors: list of (row_number_or_None, message) for problems that are
      not tied to a single data row (e.g. a missing required column).
    """
    header_errors = []
    try:
        wb = load_workbook(file_obj, data_only=True)
    except Exception:
        return [], [(None, "Could not read the uploaded file. Please ensure it is a valid .xlsx workbook.")]

    ws = wb.active
    if ws.max_row < 1 or ws.max_column < 1:
        return [], [(None, "The uploaded workbook is empty.")]

    header_map = {}
    for cell in ws[1]:
        if cell.value is None:
            continue
        header_text = str(cell.value).strip().lower()
        for field in fields:
            if field.header.strip().lower() == header_text:
                header_map[field.key] = cell.column
                break

    for field in fields:
        if field.required and field.key not in header_map:
            header_errors.append((None, f"Required column '{field.header}' is missing from the uploaded file."))

    rows = []
    for row in ws.iter_rows(min_row=2):
        values = {key: row[col - 1].value for key, col in header_map.items()}
        if all(v is None or str(v).strip() == '' for v in values.values()):
            continue
        values['_row'] = row[0].row
        rows.append(values)

    return rows, header_errors


def xlsx_response(wb, filename):
    """Return an HttpResponse that downloads the given workbook."""
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    wb.save(response)
    return response


def parse_date(value, field_label="Date"):
    """Return a date object from a datetime/date/string value, or raise ValueError."""
    from datetime import datetime
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if hasattr(value, 'year'):
        return value
    text = str(value).strip()
    if not text:
        return None
    for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%Y/%m/%d'):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"{field_label} '{text}' is not a valid date. Use YYYY-MM-DD.")


def parse_bool(value, field_label="Value"):
    """Parse a value into True/False, tolerating common true/false spellings."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ('true', '1', 'yes', 'y', 'active'):
        return True
    if text in ('false', '0', 'no', 'n', 'inactive'):
        return False
    raise ValueError(f"{field_label} '{value}' is not a valid yes/no value.")


class ImportReport:
    """Aggregates per-row results for a validate/import run."""

    def __init__(self):
        self.total = 0
        self.created = 0
        self.skipped = 0
        self.errors = []

    def add_ok(self, row_no, created=True):
        self.total += 1
        if created:
            self.created += 1
        else:
            self.skipped += 1

    def add_error(self, row_no, message):
        self.total += 1
        self.errors.append({"row": row_no, "message": message})

    @property
    def valid_count(self):
        return self.created + self.skipped

    def to_dict(self):
        return {
            "total": self.total,
            "created": self.created,
            "skipped": self.skipped,
            "errors": self.errors,
            "success": not self.errors,
        }
