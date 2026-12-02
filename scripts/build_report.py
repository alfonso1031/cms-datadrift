"""Build the editable Word report from its Markdown source and generated figures.

Install the optional report dependency with `python -m pip install -r requirements-report.txt`.
"""
from pathlib import Path
import re

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "Informe CMS DataDrift PREP CERN 2026.md"
OUTPUT = ROOT / "docs" / "Informe CMS DataDrift PREP CERN 2026.docx"
LOGO = ROOT / "docs" / "assets" / "logo_espe.png"


def shade(cell, fill):
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shading)


def borders(table):
    props = table._tbl.tblPr
    borders_node = props.find(qn("w:tblBorders"))
    if borders_node is None:
        borders_node = OxmlElement("w:tblBorders")
        props.append(borders_node)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = "w:" + edge
        element = borders_node.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders_node.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "5")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "D9D9D9")


def add_inline(paragraph, text):
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    text = text.replace("`", "")
    for part in re.split(r"(\*\*.*?\*\*|\*[^*]+\*)", text):
        if not part:
            continue
        bold = part.startswith("**") and part.endswith("**")
        italic = not bold and part.startswith("*") and part.endswith("*")
        run = paragraph.add_run(part[2:-2] if bold else (part[1:-1] if italic else part))
        if bold:
            run.bold = True
        if italic:
            run.italic = True


def add_table(document, source_lines):
    rows = []
    for line in source_lines:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and not all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells):
            rows.append(cells)
    if not rows:
        return
    column_count = max(map(len, rows))
    table = document.add_table(rows=0, cols=column_count)
    table.autofit = True
    table.style = "Table Grid"
    for row_index, values in enumerate(rows):
        cells = table.add_row().cells
        for col_index, cell in enumerate(cells):
            cell.text = values[col_index].replace("`", "") if col_index < len(values) else ""
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(2)
                paragraph.paragraph_format.space_before = Pt(2)
                for run in paragraph.runs:
                    run.font.size = Pt(8.5)
                    if row_index == 0:
                        run.bold = True
                        run.font.color.rgb = RGBColor(255, 255, 255)
            shade(cell, "234E70" if row_index == 0 else ("F2F5F8" if row_index % 2 == 0 else "FFFFFF"))
    borders(table)
    document.add_paragraph().paragraph_format.space_after = Pt(1)


def add_footer(footer):
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("CMS DataDrift  •  ")
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor(100, 100, 100)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    paragraph._p.append(field)


def build():
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.72)
    section.right_margin = Inches(0.72)
    section.different_first_page_header_footer = True
    section.header_distance = Inches(0.2)
    header = section.first_page_header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.CENTER
    header.paragraph_format.space_after = Pt(0)
    header.add_run().add_picture(str(LOGO), width=Inches(2.8))
    add_footer(section.footer)
    add_footer(section.first_page_footer)

    normal = document.styles["Normal"]
    normal.font.name = "Aptos"
    normal.font.size = Pt(10)
    normal.font.color.rgb = RGBColor(35, 35, 35)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.04
    for style_name in ("Title", "Subtitle", "Heading 1", "Heading 2"):
        style = document.styles[style_name]
        style.font.name = "Aptos Display" if style_name != "Subtitle" else "Aptos"
        style.font.color.rgb = RGBColor(0, 0, 0)
    document.styles["Title"].font.size = Pt(24)
    document.styles["Title"].font.bold = True
    document.styles["Title"].paragraph_format.space_after = Pt(2)
    title_ppr = document.styles["Title"]._element.get_or_add_pPr()
    title_border = title_ppr.find(qn("w:pBdr"))
    if title_border is not None:
        title_ppr.remove(title_border)
    document.styles["Subtitle"].font.size = Pt(13)
    document.styles["Heading 1"].font.size = Pt(15)
    document.styles["Heading 1"].font.bold = True
    document.styles["Heading 1"].paragraph_format.space_before = Pt(8)
    document.styles["Heading 1"].paragraph_format.space_after = Pt(5)
    document.styles["Heading 2"].font.size = Pt(11.5)
    document.styles["Heading 2"].font.bold = True
    document.styles["Heading 2"].paragraph_format.space_before = Pt(7)

    index = 0
    subtitle_added = False
    image_count = 0
    while index < len(lines):
        line = lines[index].strip()
        if not line:
            index += 1
            continue
        if line == "<!-- pagebreak -->":
            document.add_page_break()
            index += 1
            continue
        if line.startswith("| "):
            table_lines = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                table_lines.append(lines[index].strip())
                index += 1
            add_table(document, table_lines)
            continue
        image = re.fullmatch(r"!\[(.*?)\]\((.*?)\)", line)
        if image:
            image_path = (SOURCE.parent / image.group(2)).resolve()
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            image_count += 1
            paragraph.add_run().add_picture(str(image_path), width=Inches(5.1 if image_count == 1 else 4.9))
            caption = document.add_paragraph()
            caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = caption.add_run(image.group(1))
            run.italic = True
            run.font.size = Pt(8.5)
            index += 1
            continue
        if line.startswith("# "):
            paragraph = document.add_paragraph(style="Title")
            add_inline(paragraph, line[2:])
            index += 1
            continue
        if line.startswith("## "):
            style = "Subtitle" if not subtitle_added else "Heading 1"
            subtitle_added = True
            paragraph = document.add_paragraph(style=style)
            add_inline(paragraph, line[3:])
            index += 1
            continue
        if line.startswith("### "):
            paragraph = document.add_paragraph(style="Heading 2")
            add_inline(paragraph, line[4:])
            index += 1
            continue
        if line.startswith("- "):
            paragraph = document.add_paragraph(style="List Bullet")
            add_inline(paragraph, line[2:])
            index += 1
            continue
        if re.match(r"\d+\. ", line):
            paragraph = document.add_paragraph(style="List Number")
            add_inline(paragraph, re.sub(r"^\d+\. ", "", line))
            paragraph.paragraph_format.space_after = Pt(2)
            for run in paragraph.runs:
                run.font.size = Pt(9)
            index += 1
            continue
        paragraph = document.add_paragraph()
        add_inline(paragraph, line)
        index += 1

    document.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
