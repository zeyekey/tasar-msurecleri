"""Word helpers that reproduce the look of the analysis report (python-docx)."""
from __future__ import annotations

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

DARK = "123C40"
ACCENT = "166D66"
MINT = "E7F4F1"
MINT2 = "F4FAF8"
INK = "2A3638"
MUTED = "5B6B6D"
SALMON = "F9EDE6"
SALMON_LINE = "C46A4F"
LINE = "C9DDD8"
FONT = "Calibri"


def rgb(hex_: str) -> RGBColor:
    return RGBColor.from_string(hex_)


# ------------------------------------------------------------------ low-level XML
def shade(cell, fill: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:shd")):
        tcPr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def cell_borders(cell, **edges) -> None:
    """edges: top/bottom/left/right = (size_eighths, color) or None to clear."""
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)
    for edge in ("top", "left", "bottom", "right"):
        if edge not in edges:
            continue
        el = borders.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            borders.append(el)
        spec = edges[edge]
        if spec is None:
            el.set(qn("w:val"), "nil")
        else:
            size, color = spec
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(size))
            el.set(qn("w:color"), color)
            el.set(qn("w:space"), "0")


def cell_margins(cell, top=60, bottom=60, left=100, right=100) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for k, v in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        e = OxmlElement(f"w:{k}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    tcPr.append(mar)


def table_borders(table, color=LINE, inside=True) -> None:
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        if edge in ("left", "right", "insideV") or (edge == "insideH" and not inside):
            el.set(qn("w:val"), "nil")
        else:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:color"), color)
            el.set(qn("w:space"), "0")
        borders.append(el)
    tblPr.append(borders)


def repeat_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trPr.append(el)


def no_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    el.set(qn("w:val"), "true")
    trPr.append(el)


def para_border_bottom(p, color=LINE, size=6) -> None:
    pPr = p._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    b.set(qn("w:val"), "single")
    b.set(qn("w:sz"), str(size))
    b.set(qn("w:space"), "4")
    b.set(qn("w:color"), color)
    pbdr.append(b)
    pPr.append(pbdr)


def add_field(run, instr: str) -> None:
    f1 = OxmlElement("w:fldChar")
    f1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    f2 = OxmlElement("w:fldChar")
    f2.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t")
    t.text = "1"
    f3 = OxmlElement("w:fldChar")
    f3.set(qn("w:fldCharType"), "end")
    for e in (f1, it, f2, t, f3):
        run._r.append(e)


# ------------------------------------------------------------------ document
class Doc:
    def __init__(self, footer_left: str):
        self.d = Document()
        self.fig = 0
        self.tab = 0
        self._setup_page()
        self._setup_styles()
        self.footer_left = footer_left

    # .......................................................... setup
    def _setup_page(self):
        s = self.d.sections[0]
        s.page_width, s.page_height = Cm(21), Cm(29.7)
        s.left_margin = s.right_margin = Cm(2)
        s.top_margin = Cm(2.2)
        s.bottom_margin = Cm(2)
        s.header_distance = Cm(1)
        s.footer_distance = Cm(1)

    def _setup_styles(self):
        st = self.d.styles
        n = st["Normal"]
        n.font.name = FONT
        n.font.size = Pt(10.5)
        n.font.color.rgb = rgb(INK)
        n.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        n.paragraph_format.space_after = Pt(6)
        n.paragraph_format.line_spacing = 1.12
        for name, size, color, before, after in (
            ("Heading 1", 17, DARK, 0, 8),
            ("Heading 2", 12.5, ACCENT, 12, 4),
            ("Heading 3", 11, DARK, 10, 3),
        ):
            h = st[name]
            h.font.name = FONT
            rpr = h.element.get_or_add_rPr()
            fonts = rpr.find(qn("w:rFonts"))
            if fonts is None:
                fonts = OxmlElement("w:rFonts")
                rpr.append(fonts)
            for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                fonts.set(qn(a), FONT)
            for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                if fonts.get(qn(a)) is not None:
                    del fonts.attrib[qn(a)]
            h.font.size = Pt(size)
            h.font.bold = True
            h.font.italic = False
            h.font.color.rgb = rgb(color)
            h.paragraph_format.space_before = Pt(before)
            h.paragraph_format.space_after = Pt(after)
            h.paragraph_format.keep_with_next = True
        lb = st["List Bullet"]
        lb.font.name = FONT
        lb.font.size = Pt(10.5)
        lb.paragraph_format.space_after = Pt(3)
        cap = st["Caption"]
        cap.font.name = FONT
        cap.font.size = Pt(9)
        cap.font.italic = True
        cap.font.bold = False
        cap.font.color.rgb = rgb(ACCENT)
        cap.paragraph_format.space_after = Pt(10)
        for name in ("Header", "Footer"):
            st[name].paragraph_format.tab_stops.clear_all()

    def header_footer(self, section=None):
        s = section or self.d.sections[-1]
        s.different_first_page_header_footer = True
        hp = s.header.paragraphs[0]
        hp.text = ""
        tabs = hp.paragraph_format.tab_stops
        tabs.add_tab_stop(Cm(17), alignment=2)
        r = hp.add_run("ESOGÜ   /   TASARIM SÜREÇLERİ")
        r.font.size, r.font.bold, r.font.color.rgb = Pt(8), True, rgb(DARK)
        r = hp.add_run("\t2026–2027 GÜZ DÖNEMİ")
        r.font.size, r.font.bold, r.font.color.rgb = Pt(8), True, rgb(DARK)
        para_border_bottom(hp)
        fp = s.footer.paragraphs[0]
        fp.text = ""
        fp.paragraph_format.tab_stops.add_tab_stop(Cm(17), alignment=2)
        pPr = fp._p.get_or_add_pPr()
        pbdr = OxmlElement("w:pBdr")
        t = OxmlElement("w:top")
        for k, v in (("w:val", "single"), ("w:sz", "6"), ("w:space", "4"), ("w:color", LINE)):
            t.set(qn(k), v)
        pbdr.append(t)
        pPr.append(pbdr)
        r = fp.add_run(self.footer_left + "\t")
        r.font.size, r.font.color.rgb = Pt(8), rgb(MUTED)
        r = fp.add_run()
        r.font.size, r.font.color.rgb = Pt(8), rgb(MUTED)
        add_field(r, "PAGE")
        r = fp.add_run("  /  ")
        r.font.size, r.font.color.rgb = Pt(8), rgb(MUTED)
        r = fp.add_run()
        r.font.size, r.font.color.rgb = Pt(8), rgb(MUTED)
        add_field(r, "NUMPAGES")

    # .......................................................... text
    def h1(self, text, page_break=True):
        if page_break and len(self.d.paragraphs) > 0:
            self.page_break()
        return self.d.add_heading(text, level=1)

    def h2(self, text):
        return self.d.add_heading(text, level=2)

    def h3(self, text):
        return self.d.add_heading(text, level=3)

    def p(self, *parts, size=None, color=None, align=None, after=None, italic=False):
        """parts: str or (text, {"b":1,"i":1,"code":1,"color":hex})"""
        para = self.d.add_paragraph()
        for part in parts:
            if isinstance(part, str):
                text, fmt = part, {}
            else:
                text, fmt = part
            r = para.add_run(text)
            r.bold = bool(fmt.get("b"))
            r.italic = bool(fmt.get("i")) or italic
            if fmt.get("code"):
                r.font.name = "Consolas"
                r.font.size = Pt(9.5)
            if fmt.get("color") or color:
                r.font.color.rgb = rgb(fmt.get("color") or color)
            if size:
                r.font.size = Pt(size)
        if align == "center":
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if after is not None:
            para.paragraph_format.space_after = Pt(after)
        return para

    def bullets(self, items):
        for it in items:
            para = self.d.add_paragraph(style="List Bullet")
            parts = it if isinstance(it, (list, tuple)) else [it]
            for part in parts:
                if isinstance(part, str):
                    para.add_run(part)
                else:
                    r = para.add_run(part[0])
                    r.bold = bool(part[1].get("b"))
                    r.italic = bool(part[1].get("i"))
                    if part[1].get("code"):
                        r.font.name = "Consolas"
                        r.font.size = Pt(9.5)

    def numbered(self, items):
        for i, it in enumerate(items, 1):
            para = self.d.add_paragraph()
            para.paragraph_format.left_indent = Cm(0.6)
            para.paragraph_format.first_line_indent = Cm(-0.6)
            para.paragraph_format.space_after = Pt(3)
            r = para.add_run(f"{i}.  ")
            r.bold = True
            r.font.color.rgb = rgb(ACCENT)
            parts = it if isinstance(it, (list, tuple)) else [it]
            for part in parts:
                if isinstance(part, str):
                    para.add_run(part)
                else:
                    rr = para.add_run(part[0])
                    rr.bold = bool(part[1].get("b"))

    def page_break(self):
        self.d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # .......................................................... blocks
    def table(self, rows, widths_cm, header=True, first_col_bold=True, size=9, caption=None,
              zebra=True, align_center_cols=()):
        if caption:
            self.tab += 1
        t = self.d.add_table(rows=len(rows), cols=len(rows[0]))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        for col, width in zip(t.columns, widths_cm):
            col.width = Cm(width)  # the grid too: LibreOffice and Google Docs ignore cell widths
        table_borders(t)
        for i, row in enumerate(rows):
            tr = t.rows[i]
            no_split(tr)
            if i == 0 and header:
                repeat_header(tr)
            for j, val in enumerate(row):
                c = tr.cells[j]
                c.width = Cm(widths_cm[j])
                c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                cell_margins(c)
                c.paragraphs[0].text = ""
                lines = val if isinstance(val, list) else [val]
                for k, line in enumerate(lines):
                    para = c.paragraphs[0] if k == 0 else c.add_paragraph()
                    para.paragraph_format.space_after = Pt(1)
                    para.paragraph_format.line_spacing = 1.05
                    if len(rows) <= 14:
                        para.paragraph_format.keep_with_next = True
                    if j in align_center_cols:
                        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    segs = line if isinstance(line, tuple) and len(line) == 2 and isinstance(line[1], dict) else (str(line), {})
                    r = para.add_run(segs[0])
                    r.font.size = Pt(size)
                    if segs[1].get("code"):
                        r.font.name = "Consolas"
                        r.font.size = Pt(size - 0.5)
                    if i == 0 and header:
                        r.bold = True
                        r.font.color.rgb = rgb("FFFFFF")
                    elif j == 0 and first_col_bold:
                        r.bold = True
                        r.font.color.rgb = rgb(DARK)
                    if segs[1].get("b"):
                        r.bold = True
                    if segs[1].get("color"):
                        r.font.color.rgb = rgb(segs[1]["color"])
                if i == 0 and header:
                    shade(c, DARK)
                elif zebra and i % 2 == 1:
                    shade(c, MINT2)
                elif j == 0 and first_col_bold:
                    shade(c, MINT)
        if caption:
            cp = self.d.add_paragraph(f"Tablo {self.tab}. {caption}", style="Caption")
            cp.paragraph_format.space_before = Pt(4)
        else:
            self.d.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    def _box(self, fill, line, title, body, title_color):
        t = self.d.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        c = t.rows[0].cells[0]
        c.width = Cm(17)
        no_split(t.rows[0])
        shade(c, fill)
        cell_borders(c, left=(24, line), top=None, bottom=None, right=None)
        cell_margins(c, 120, 120, 200, 160)
        para = c.paragraphs[0]
        para.paragraph_format.space_after = Pt(3)
        if title:
            r = para.add_run(title)
            r.bold = True
            r.font.color.rgb = rgb(title_color)
            r.font.size = Pt(10.5)
            para = c.add_paragraph()
            para.paragraph_format.space_after = Pt(2)
        bodies = body if isinstance(body, list) else [body]
        for k, b in enumerate(bodies):
            if k:
                para = c.add_paragraph()
                para.paragraph_format.space_after = Pt(2)
            parts = b if isinstance(b, (list, tuple)) and not isinstance(b, str) else [b]
            for part in parts:
                if isinstance(part, str):
                    r = para.add_run(part)
                else:
                    r = para.add_run(part[0])
                    r.bold = bool(part[1].get("b"))
                r.font.size = Pt(10)
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)

    def callout(self, title, body):
        self._box(MINT, ACCENT, title, body, DARK)

    def team_note(self, body, title="EKİP DOLDURACAK"):
        self._box(SALMON, SALMON_LINE, title, body, "8A3B22")

    def figure(self, path, width_cm, caption):
        self.fig += 1
        para = self.d.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.keep_with_next = True
        para.paragraph_format.space_after = Pt(2)
        para.add_run().add_picture(str(path), width=Cm(width_cm))
        self.d.add_paragraph(f"Şekil {self.fig}. {caption}", style="Caption")

    def figures_side_by_side(self, items, width_cm):
        """items: [(path, caption), ...] two per row."""
        t = self.d.add_table(rows=1, cols=len(items))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for j, (path, cap) in enumerate(items):
            self.fig += 1
            c = t.rows[0].cells[j]
            c.width = Cm(width_cm + 0.4)
            para = c.paragraphs[0]
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            para.add_run().add_picture(str(path), width=Cm(width_cm))
            cp = c.add_paragraph(f"Şekil {self.fig}. {cap}", style="Caption")
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        no_split(t.rows[0])
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)

    def code(self, text, size=8.5):
        t = self.d.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        c = t.rows[0].cells[0]
        c.width = Cm(17)
        shade(c, "F3F5F5")
        cell_borders(c, left=(12, "9DBDB6"), top=None, bottom=None, right=None)
        cell_margins(c, 100, 100, 160, 120)
        lines = text.strip("\n").split("\n")
        para = c.paragraphs[0]
        for k, line in enumerate(lines):
            if k:
                para = c.add_paragraph()
            para.paragraph_format.space_after = Pt(0)
            para.paragraph_format.line_spacing = 1.0
            r = para.add_run(line)
            r.font.name = "Consolas"
            r.font.size = Pt(size)
            r.font.color.rgb = rgb("1F2A2C")
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)

    def toc(self):
        para = self.d.add_paragraph()
        r = para.add_run()
        add_field(r, 'TOC \\o "1-2" \\h \\z \\u')

    # .......................................................... cover
    def cover(self, logo, kind, title, members, date_text, subtitle=None):
        d = self.d
        para = d.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_before = Pt(30)
        para.add_run().add_picture(str(logo), width=Cm(3.4))
        for text, size, color, bold in (
            ("T.C.", 12, DARK, True),
            ("ESKİŞEHİR OSMANGAZİ ÜNİVERSİTESİ", 12, DARK, True),
            ("BİLGİSAYAR MÜHENDİSLİĞİ BÖLÜMÜ", 12, DARK, True),
        ):
            self.p((text, {"b": bold}), size=size, color=color, align="center", after=0)
        self.p("", after=6)
        self.p("2026-2027 Eğitim-Öğretim Yılı", size=10, color=INK, align="center", after=4)
        self.p(("TASARIM SÜREÇLERİ — ŞUBE: B — GRUP: 1", {"b": 1}), size=10.5, color=ACCENT, align="center", after=18)
        t = d.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        c = t.rows[0].cells[0]
        c.width = Cm(16)
        shade(c, DARK)
        cell_margins(c, 260, 260, 300, 300)
        pa = c.paragraphs[0]
        pa.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = pa.add_run(kind)
        r.font.size, r.font.bold, r.font.color.rgb = Pt(9), True, rgb("8FD3C4")
        pb = c.add_paragraph()
        pb.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = pb.add_run(title)
        r.font.size, r.font.bold, r.font.color.rgb = Pt(17), True, rgb("FFFFFF")
        if subtitle:
            pc = c.add_paragraph()
            pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = pc.add_run(subtitle)
            r.font.size, r.font.color.rgb = Pt(10), rgb("CFE6E0")
        self.p("", after=10)
        self.p(("PROJE EKİBİ", {"b": 1}), size=9.5, color=ACCENT, align="center", after=4)
        mt = d.add_table(rows=len(members), cols=2)
        mt.alignment = WD_TABLE_ALIGNMENT.CENTER
        table_borders(mt)
        for i, (name, no) in enumerate(members):
            for j, val in enumerate((name, no)):
                cc = mt.rows[i].cells[j]
                cc.width = Cm(10 if j == 0 else 4.5)
                cell_margins(cc, 50, 50, 80, 80)
                pp = cc.paragraphs[0]
                pp.paragraph_format.space_after = Pt(0)
                if j == 1:
                    pp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                rr = pp.add_run(val)
                rr.font.size = Pt(9.5)
        self.p("", after=8)
        self.p(("DANIŞMAN", {"b": 1}), size=9, color=ACCENT, align="center", after=0)
        self.p("Dr. Yıldıray ANAGÜN", size=10, align="center", after=14)
        self.p((date_text, {"b": 1}), size=11, color=DARK, align="center")

    def save(self, path):
        self.d.save(str(path))


MEMBERS = [
    ("İbrahim Kütük", "152120211162"),
    ("Sena Ülkü", "152120231128"),
    ("Zeynep Kurt", "152120231096"),
    ("Mariam Saied Abdelhameed Mahmoud Ibrahim", "152120231133"),
    ("Yousif Hussein Jabbar Al-Gburi", "152120231144"),
]
