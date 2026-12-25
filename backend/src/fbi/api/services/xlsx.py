"""A spreadsheet of one sheet (.xlsx), made here (UX-499): what a reader downloads opens in Excel, Google Sheets or a phone as a table that
can be read - a heading that stays in sight, columns as wide as what they hold, and each cell as what it is: a date, a price, a share, a
text.

A CSV cannot say that. Where the decimal is a comma (Colombia, Spain) Excel puts a comma-separated file in one column and takes «1.85» for
a text; a semicolon breaks it in Mexico. An .xlsx is the same everywhere. Six short XML parts in a zip (ECMA-376), so no library is needed;
a text is always a text (``inlineStr``): nothing a team or a parlay is called can run as a formula.
"""

from __future__ import annotations

import io
import re
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Final, Literal
from xml.sax.saxutils import escape

MEDIA: Final = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
Kind = Literal["text", "moment", "price", "units", "share", "count"]
Cell = str | int | Decimal | datetime | None
EPOCH: Final = datetime(1899, 12, 30)  # noqa: DTZ001 - the sheet's day zero: a cell holds the reader's own hour, without a zone
MIN_WIDTH: Final = 9
MAX_WIDTH: Final = 44
NOT_XML: Final = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
"""What an XML file cannot hold, whatever it is called: left out."""


@dataclass(frozen=True, slots=True)
class Column:
    heading: str
    kind: Kind = "text"


STYLE: Final[dict[Kind, int]] = {"text": 0, "moment": 2, "price": 3, "units": 4, "share": 5, "count": 6}
"""The place of each kind in the styles' list; 1 is the heading's."""
WIDTH: Final[dict[Kind, int]] = {"text": 0, "moment": 17, "price": 9, "units": 9, "share": 9, "count": 7}


def letters(index: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA."""
    out = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        out = chr(65 + rest) + out
    return out


def _text(value: str) -> str:
    return escape(NOT_XML.sub("", value))


def _cell(ref: str, value: Cell, kind: Kind) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, datetime):
        at = value.replace(tzinfo=None) - EPOCH
        # ten decimals: with six, 17:58 was 17:57:59.99 and a sheet that shows hours and minutes said 17:57
        return f'<c r="{ref}" s="{STYLE["moment"]}"><v>{at.days + at.seconds / 86400:.10f}</v></c>'
    if isinstance(value, int | Decimal):
        return f'<c r="{ref}" s="{STYLE[kind]}"><v>{value}</v></c>'
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{_text(value)}</t></is></c>'


def _width(column: Column, cells: Sequence[Cell]) -> int:
    longest = max((len(c) for c in cells if isinstance(c, str)), default=0)
    # the heading in bold, with the arrow of its filter
    return min(MAX_WIDTH, max(MIN_WIDTH, WIDTH[column.kind], len(column.heading) + 4, longest + 2))


def _sheet(columns: Sequence[Column], rows: Sequence[Sequence[Cell]]) -> str:
    last = f"{letters(len(columns) - 1)}{len(rows) + 1}"
    widths = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{_width(c, [r[i] for r in rows])}" customWidth="1"/>'
                     for i, c in enumerate(columns))
    head = "".join(f'<c r="{letters(i)}1" s="1" t="inlineStr"><is><t>{_text(c.heading)}</t></is></c>' for i, c in enumerate(columns))
    body = "".join(f'<row r="{n}">{"".join(_cell(f"{letters(i)}{n}", v, columns[i].kind) for i, v in enumerate(row))}</row>'
                   for n, row in enumerate(rows, start=2))
    return ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
            f'</sheetView></sheetViews><cols>{widths}</cols><sheetData><row r="1">{head}</row>{body}</sheetData>'
            f'<autoFilter ref="A1:{last}"/></worksheet>')


def _styles(moment: str) -> str:
    """Seven looks: a text, the heading (the brand's deep green), and one for each kind of number. The colours and the font are the
    program's own everywhere else, so that the file is read in light and in dark."""
    formats = ((164, moment), (165, "0.00"), (166, '+0.00;-0.00;0.00'), (167, "0.0%"))
    fmts = "".join(f'<numFmt numFmtId="{n}" formatCode="{escape(code, {chr(34): "&quot;"})}"/>' for n, code in formats)
    looks = "".join(f'<xf numFmtId="{n}" fontId="{font}" fillId="{fill}" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" '
                    f'applyFill="1"/>' for n, font, fill in ((0, 0, 0), (0, 1, 2), (164, 0, 0), (165, 0, 0), (166, 0, 0), (167, 0, 0), (1, 0, 0)))
    return ('<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<numFmts count="{len(formats)}">{fmts}</numFmts>'
            '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>'
            '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF0E2318"/><bgColor indexed="64"/></patternFill></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            f'<cellXfs count="7">{looks}</cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')


HEAD: Final = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
TYPES: Final = (
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
    '<Override PartName="/xl/worksheets/sheet1.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
    '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')
RELATIONS: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _relations(*parts: tuple[str, str]) -> str:
    return ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(f'<Relationship Id="rId{n}" Type="{RELATIONS}/{kind}" Target="{target}"/>'
                      for n, (kind, target) in enumerate(parts, start=1)) + "</Relationships>")


def workbook(name: str, columns: Sequence[Column], rows: Sequence[Sequence[Cell]], *, moment: str = "yyyy-mm-dd hh:mm") -> bytes:
    """The file: one sheet called ``name`` with a line per row. A moment is written as it comes (the reader's own hour) with the format
    ``moment``; every row has as many cells as there are columns."""
    if any(len(row) != len(columns) for row in rows):
        raise ValueError("a row with another number of cells than the headings")
    title = _text(re.sub(r"[\[\]:*?/\\]", " ", name))[:31]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for part, xml in (
                ("[Content_Types].xml", TYPES),
                ("_rels/.rels", _relations(("officeDocument", "xl/workbook.xml"))),
                ("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                                    f'xmlns:r="{RELATIONS}"><sheets><sheet name="{title}" sheetId="1" r:id="rId1"/></sheets></workbook>'),
                ("xl/_rels/workbook.xml.rels", _relations(("worksheet", "worksheets/sheet1.xml"), ("styles", "styles.xml"))),
                ("xl/styles.xml", _styles(moment)),
                ("xl/worksheets/sheet1.xml", _sheet(columns, rows))):
            z.writestr(part, HEAD + xml)
    return out.getvalue()
