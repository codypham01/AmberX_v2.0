"""AmberX look for Excel, Word and PDF: one palette and one writer for each, used by every report."""
from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import plan

BRAND, INK, MUTE, LINE, SOFT = "8F4A06", "1C1A17", "66615A", "DDD8CF", "FBF1E4"
TONE = {"good": "006C10", "warn": "8A5A00", "bad": "B3261E"}
FONT = "Segoe UI"
NUMBER = re.compile(r"^#?-?[\d.,]+(?:%|/\d+|–[\d.,]+| đồng)?$|^-$")
FONT_CANDIDATES = [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf",
                   "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
                   "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"]


# Word and Excel refuse a file that holds one of these, and a CV can carry them over from a PDF.
_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def safe_cell(v):
    """Spreadsheet formula injection guard: text never starts a cell with = + - @. A lone "-" is just "none"."""
    v = _ILLEGAL.sub("", v) if isinstance(v, str) else v
    if isinstance(v, str) and v != "-" and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def numeric(rows: list[list]) -> list[bool]:
    """Per column: does every filled cell under the header hold a number? Those line up on the right."""
    cols = [[str(r[i]) for r in rows[1:] if r[i] not in (None, "")] for i in range(len(rows[0]))]
    return [bool(c) and all(NUMBER.match(v) for v in c) for c in cols]


def widths_for(rows: list[list[str]]) -> list[int]:
    """Column widths in characters: long text wraps after about 40, a single word never breaks."""
    return [max(6, min(40, max(len(r[i]) for r in rows)), 3 + max(len(w) for r in rows for w in (r[i].split() or [""])))
            for i in range(len(rows[0]))]


# ---------------------------------------------------------------- Excel
def workbook():
    """An empty workbook, or None when openpyxl is not installed."""
    try:
        from openpyxl import Workbook
    except ImportError:
        return None
    wb = Workbook()
    wb.remove(wb.active)
    return wb


def add_sheet(wb, title: str, rows: list[list], widths: list[int] | None = None, note: str = "",
              tones: dict[str, str] | None = None, bars: tuple[str, ...] = ()):
    """rows[0] is the header. `tones` colours cells holding those words; `bars` names 0-100 columns to draw a bar in."""
    from openpyxl.formatting.rule import DataBarRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    ws, head, right = wb.create_sheet(title), rows[0], numeric(rows)
    side = lambda i: {"horizontal": "right"} if right[i] else {"horizontal": "left", "indent": 1}  # noqa: E731
    line = Border(bottom=Side(style="thin", color=LINE))
    for r in rows:
        ws.append([int(c) if isinstance(c, plan.VND) else safe_cell(c) for c in r])
    for i, c in enumerate(ws[1]):
        c.font, c.fill = Font(name=FONT, bold=True, color="FFFFFF", size=10), PatternFill("solid", fgColor=BRAND)
        c.alignment = Alignment(vertical="center", wrap_text=True, **side(i))
    ws.row_dimensions[1].height = 32
    for r, cells in zip(rows[1:], ws.iter_rows(min_row=2, max_row=len(rows))):
        for i, (v, c) in enumerate(zip(r, cells)):
            tone = (tones or {}).get(v) if isinstance(v, str) else None
            c.font = Font(name=FONT, size=10, color=TONE.get(tone, INK), bold=bool(tone))
            c.alignment = Alignment(wrap_text=True, vertical="top", **side(i))
            c.border = line
            if isinstance(v, plan.VND):
                c.number_format = '#,##0" đồng"'
            elif isinstance(v, float):
                c.number_format = "0.0"
    for i, name in enumerate(head):
        col = get_column_letter(i + 1)
        longest = max(len(str(r[i] if r[i] is not None else "")) for r in rows)
        ws.column_dimensions[col].width = widths[i] if widths else min(46, max(10, longest + 4))
        if name in bars and len(rows) > 1:
            ws.conditional_formatting.add(f"{col}2:{col}{len(rows)}", DataBarRule("num", 0, "num", 100, color="E8B878"))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(head))}{len(rows)}"
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation, ws.page_setup.fitToHeight = "landscape", 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    if note:
        c = ws.cell(row=len(rows) + 2, column=1, value=safe_cell(note))
        c.font = Font(name=FONT, size=9, italic=True, color=MUTE)
    return ws


# ---------------------------------------------------------------- Word
_NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
_OD = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_CT = "application/vnd.openxmlformats-officedocument.wordprocessingml"


def _styles() -> str:
    def style(sid, name, size, before, after, color=INK, bold=False, extra="", rextra=""):
        default, weight = ' w:default="1"' if sid == "Normal" else "", "<w:b/>" if bold else ""
        return (f'<w:style w:type="paragraph" w:styleId="{sid}"{default}><w:name w:val="{name}"/>'
                + ("" if sid == "Normal" else '<w:basedOn w:val="Normal"/>') + "<w:qFormat/>"
                f'<w:pPr>{extra}<w:spacing w:before="{before}" w:after="{after}" w:line="269" w:lineRule="auto"/>{rextra}</w:pPr>'
                f'<w:rPr>{weight}<w:color w:val="{color}"/><w:sz w:val="{size}"/></w:rPr></w:style>')

    lvl = lambda n: f'<w:outlineLvl w:val="{n}"/>'  # noqa: E731
    return (f'{_XML}<w:styles {_NS}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}" '
            f'w:eastAsia="{FONT}"/><w:lang w:val="vi-VN"/></w:rPr></w:rPrDefault></w:docDefaults>'
            + style("Normal", "Normal", 20, 0, 100)
            + style("Heading1", "heading 1", 34, 0, 60, INK, True, "<w:keepNext/>", lvl(0))
            + style("Heading2", "heading 2", 25, 360, 100, BRAND, True, "<w:keepNext/>", lvl(1))
            + style("Heading3", "heading 3", 21, 180, 60, INK, True, "<w:keepNext/>", lvl(2))
            + style("Small", "Small", 17, 0, 120, MUTE)
            + style("Bullet", "Bullet", 20, 0, 50, rextra='<w:ind w:left="284" w:hanging="227"/>')
            + style("Cell", "Cell", 18, 40, 40) + "</w:styles>")


def write_docx(content: list[tuple], path: Path, footer: str = "", tones: dict[str, str] | None = None):
    """A .docx with the standard library: real heading styles, bullets, tables whose header repeats, page numbers."""
    def run(text, props=""):
        look = f"<w:rPr>{props}</w:rPr>" if props else ""
        return f'<w:r>{look}<w:t xml:space="preserve">{escape(_ILLEGAL.sub("", text))}</w:t></w:r>'

    def para(sid, text, ppr="", props=""):
        return f'<w:p><w:pPr><w:pStyle w:val="{sid}"/>{ppr}</w:pPr>{run(text, props) if text else ""}</w:p>'

    def cell(text, width, head, right):
        tone = (tones or {}).get(text)
        props = '<w:b/><w:color w:val="FFFFFF"/>' if head else f'<w:b/><w:color w:val="{TONE[tone]}"/>' if tone else ""
        shade = f'<w:shd w:val="clear" w:color="auto" w:fill="{BRAND}"/>' if head else ""
        return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="pct"/>{shade}</w:tcPr>'
                + para("Cell", text, '<w:jc w:val="right"/>' if right else "", props) + "</w:tc>")

    def table(rows):
        rows = [[str(c) for c in r] for r in rows]
        need, right = widths_for(rows), numeric(rows)
        wide = [round(5000 * n / sum(need)) for n in need]  # fiftieths of a percent
        trs = "".join(f'<w:tr><w:trPr><w:cantSplit/>{"<w:tblHeader/>" if k == 0 else ""}</w:trPr>'
                      + "".join(cell(c, wide[i], k == 0, right[i]) for i, c in enumerate(r)) + "</w:tr>" for k, r in enumerate(rows))
        lines = "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="{LINE}"/>' for s in ("top", "bottom", "insideH"))
        grid = "".join(f'<w:gridCol w:w="{round(9638 * n / sum(need))}"/>' for n in need)
        return (f'<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>{lines}</w:tblBorders><w:tblLayout w:type="fixed"/>'
                '<w:tblCellMar><w:left w:w="90" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar></w:tblPr>'
                f"<w:tblGrid>{grid}</w:tblGrid>{trs}</w:tbl>" + para("Small", ""))

    sid = {"h1": "Heading1", "h2": "Heading2", "h3": "Heading3", "p": "Normal", "small": "Small"}
    body = "".join(table(val) if kind == "table" else para("Bullet", "•  " + val) if kind == "bullet" else para(sid[kind], val)
                   for kind, val in content if val)
    field = lambda code: ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'  # noqa: E731
                          f'<w:r><w:instrText xml:space="preserve"> {code} </w:instrText></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>')
    foot = (f'{_XML}<w:ftr {_NS}><w:p><w:pPr><w:pStyle w:val="Small"/><w:tabs><w:tab w:val="right" w:pos="9638"/></w:tabs></w:pPr>'
            f'{run(footer)}<w:r><w:tab/></w:r>{field("PAGE")}{run(" / ")}{field("NUMPAGES")}</w:p></w:ftr>')
    ref = '<w:footerReference w:type="default" r:id="rId2"/>' if footer else ""
    doc = (f'{_XML}<w:document {_NS} xmlns:r="{_OD}"><w:body>{body}<w:sectPr>{ref}<w:pgSz w:w="11906" w:h="16838"/>'
           '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/>'
           "</w:sectPr></w:body></w:document>")
    part = lambda name, kind: f'<Override PartName="/word/{name}.xml" ContentType="{_CT}.{kind}+xml"/>'  # noqa: E731
    types = (f'{_XML}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             f'<Default Extension="xml" ContentType="application/xml"/>{part("document", "document.main")}{part("styles", "styles")}'
             + (part("footer1", "footer") if footer else "") + "</Types>")
    rel = lambda i, kind, target: f'<Relationship Id="rId{i}" Type="{_OD}/{kind}" Target="{target}"/>'  # noqa: E731
    rels = lambda inner: f'{_XML}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{inner}</Relationships>'  # noqa: E731
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", rels(rel(1, "officeDocument", "word/document.xml")))
        z.writestr("word/_rels/document.xml.rels", rels(rel(1, "styles", "styles.xml") + (rel(2, "footer", "footer1.xml") if footer else "")))
        z.writestr("word/styles.xml", _styles())
        z.writestr("word/document.xml", doc)
        if footer:
            z.writestr("word/footer1.xml", foot)


# ---------------------------------------------------------------- PDF
def find_font() -> str | None:
    return next((f for f in FONT_CANDIDATES if Path(f).exists()), None)


def write_pdf(content: list[tuple], path: Path, footer: str = "", tones: dict[str, str] | None = None) -> str | None:
    """None on success, else why it was skipped."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError as e:
        return f"{'pillow' if e.name == 'PIL' else 'reportlab'} not installed (pip install reportlab pillow)"
    font = find_font()
    if not font:
        return "no Unicode TTF font found for Vietnamese text"
    bold = Path(font).with_name({"arial.ttf": "arialbd.ttf", "segoeui.ttf": "segoeuib.ttf", "Arial.ttf": "Arial Bold.ttf",
                                 "DejaVuSans.ttf": "DejaVuSans-Bold.ttf"}[Path(font).name])
    pdfmetrics.registerFont(TTFont("AmberX", font))
    pdfmetrics.registerFont(TTFont("AmberX-Bold", str(bold) if bold.exists() else font))
    hx = lambda c: colors.HexColor("#" + c)  # noqa: E731

    def style(name, size, before=0, after=3, color=INK, strong=False, **kw):
        return ParagraphStyle(name, fontName="AmberX-Bold" if strong else "AmberX", fontSize=size, leading=size * 1.35,
                              spaceBefore=before, spaceAfter=after, textColor=hx(color), **kw)

    st = {"h1": style("h1", 17, after=4, strong=True), "h2": style("h2", 12.5, 14, 5, BRAND, True, keepWithNext=1),
          "h3": style("h3", 10.5, 8, 3, strong=True, keepWithNext=1), "p": style("p", 9.5), "small": style("small", 8.5, 0, 6, MUTE),
          "bullet": style("bullet", 9.5, 0, 2, leftIndent=12, bulletIndent=2), "head": style("head", 8.5, 0, 0, "FFFFFF", True)}
    cells = {t: style("cell" + str(t), 8.5, 0, 0, TONE.get(t, INK), bool(t)) for t in (None, *TONE)}
    # 2 = right-aligned in reportlab
    num_head, num_cell = style("nh", 8.5, 0, 0, "FFFFFF", True, alignment=2), style("nc", 8.5, 0, 0, alignment=2)
    flow, width = [], A4[0] - 100
    for kind, val in content:
        if kind == "table":
            rows = [[str(c) for c in r] for r in val]
            need, right = widths_for(rows), numeric(rows)
            tbl = Table([[Paragraph(escape(c), (num_head if k == 0 else num_cell) if right[i] else st["head"] if k == 0 else cells[(tones or {}).get(c)])
                          for i, c in enumerate(r)] for k, r in enumerate(rows)],
                        repeatRows=1, colWidths=[width * n / sum(need) for n in need])
            tbl.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), hx(BRAND)), ("LINEBELOW", (0, 1), (-1, -1), 0.5, hx(LINE)),
                                     ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4),
                                     ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
            flow += [tbl, Spacer(1, 8)]
        elif kind == "bullet":
            flow.append(Paragraph(escape(val), st["bullet"], bulletText="•"))
        else:
            flow.append(Paragraph(escape(val), st[kind]))

    def page(canvas, doc):
        canvas.setFont("AmberX", 8)
        canvas.setFillColor(hx(MUTE))
        canvas.drawString(50, 28, footer)
        canvas.drawRightString(A4[0] - 50, 28, str(doc.page))

    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=50, rightMargin=50, topMargin=48, bottomMargin=52,
                      title=next((v for k, v in content if k == "h1"), "")).build(flow, onFirstPage=page, onLaterPages=page)
    return None
