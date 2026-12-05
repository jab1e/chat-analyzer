"""DOCX report exporter (optional python-docx dependency)."""

from pathlib import Path
import re

# python-docx is an OPTIONAL dependency. It is imported lazily/guarded
# so that Markdown analysis works without it installed.
try:
    from docx import Document
    from docx.shared import Pt
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False


def markdown_to_docx(markdown: str, out_path: Path):
    """Convert markdown report to DOCX format.

    This function requires python-docx to be installed.
    If not available, raises ImportError with installation instructions.
    """
    if not DOCX_AVAILABLE:
        raise ImportError(
            "python-docx tidak tersedia. Install dengan: pip install python-docx"
        )

    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    doc = Document()

    style = doc.styles['Normal']
    font = style.font
    font.name = 'Times New Roman'
    font.size = Pt(12)

    lines = markdown.splitlines()
    in_code_block = False
    code_lines = []

    for line in lines:
        if line.strip().startswith('```'):
            if in_code_block:
                code_text = '\n'.join(code_lines)
                p = doc.add_paragraph()
                run = p.add_run(code_text)
                run.font.name = 'Consolas'
                run.font.size = Pt(10)
                p.paragraph_format.space_before = Pt(6)
                p.paragraph_format.space_after = Pt(6)
                code_lines = []
                in_code_block = False
            else:
                in_code_block = True
            continue

        if in_code_block:
            code_lines.append(line)
            continue

        if line.startswith('# '):
            doc.add_heading(line[2:].strip(), level=1)
        elif line.startswith('## '):
            doc.add_heading(line[3:].strip(), level=2)
        elif line.startswith('### '):
            doc.add_heading(line[4:].strip(), level=3)
        elif line.startswith('#### '):
            doc.add_heading(line[5:].strip(), level=4)
        elif line.strip().startswith('- ') or line.strip().startswith('* '):
            doc.add_paragraph(line.strip()[2:].strip(), style='List Bullet')
        elif len(line.strip()) > 3 and line.strip()[0].isdigit() and line.strip()[1:3] == '. ':
            doc.add_paragraph(line.strip()[3:].strip(), style='List Number')
        elif line.strip() == '---':
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(12)
            p.add_run('_' * 50)
        elif line.strip():
            p = doc.add_paragraph()
            text = line
            parts = re.split(r'(\*\*.*?\*\*|\*.*?\*)', text)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    run = p.add_run(part[2:-2])
                    run.bold = True
                elif part.startswith('*') and part.endswith('*') and len(part) > 2:
                    run = p.add_run(part[1:-1])
                    run.italic = True
                else:
                    run = p.add_run(part)
                run.font.name = 'Times New Roman'
                run.font.size = Pt(12)

    if '_REFERENCE_MAP' in markdown or '**A**' in markdown or '**B**' in markdown:
        p = doc.add_paragraph()
        run = p.add_run('*Catatan: Nama pengirim telah diganti dengan inisial (A, B, C) untuk melindungi privasi.*')
        run.italic = True

    try:
        section = doc.sections[0]
        footer = section.footer
        p = footer.add_paragraph()
        p.add_run("Halaman ")
        run = p.add_run()
        fldChar1 = OxmlElement('w:fldChar')
        fldChar1.set(qn('w:fldCharType'), 'begin')
        instrText = OxmlElement('w:instrText')
        instrText.set(qn('xml:space'), 'preserve')
        instrText.text = "PAGE"
        fldChar_sep = OxmlElement('w:fldChar')
        fldChar_sep.set(qn('w:fldCharType'), 'separate')
        fldChar2 = OxmlElement('w:fldChar')
        fldChar2.set(qn('w:fldCharType'), 'end')
        run._r.append(fldChar1)
        run._r.append(instrText)
        run._r.append(fldChar_sep)
        run._r.append(fldChar2)
    except Exception:
        pass

    doc.save(out_path)
