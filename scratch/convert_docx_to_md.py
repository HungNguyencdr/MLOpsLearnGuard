import os
import re
import zipfile
import docx
from docx.oxml.text.paragraph import CT_P
from docx.oxml.table import CT_Tbl
from docx.text.paragraph import Paragraph
from docx.table import Table

DOCX_PATH = "docs/reference/LEARNGUARD_SYSTEM_ARCHITECTURE_TECHNICAL_DESIGN_REVISED.docx"
MD_PATH = "docs/reference/LEARNGUARD_SYSTEM_ARCHITECTURE_TECHNICAL_DESIGN_REVISED.md"
IMAGES_DIR = "docs/reference/images"

os.makedirs(IMAGES_DIR, exist_ok=True)

# 1. Extract images
with zipfile.ZipFile(DOCX_PATH) as z:
    for filename in ['word/media/image1.png', 'word/media/image2.png', 'word/media/image3.png']:
        basename = os.path.basename(filename)
        target = os.path.join(IMAGES_DIR, basename)
        with open(target, 'wb') as f:
            f.write(z.read(filename))
        print(f"Extracted {target}")

doc = docx.Document(DOCX_PATH)

def format_cell_runs(cell):
    parts = []
    for p in cell.paragraphs:
        p_parts = []
        for r in p.runs:
            t = r.text
            if not t:
                continue
            # avoid wrapping only spaces
            leading = len(t) - len(t.lstrip())
            trailing = len(t) - len(t.rstrip())
            core = t.strip()
            if not core:
                p_parts.append(t)
                continue
            
            pref = t[:leading]
            suff = t[len(t)-trailing:] if trailing else ''
            
            if r.bold and r.italic:
                formatted = f"***{core}***"
            elif r.bold:
                formatted = f"**{core}**"
            elif r.italic:
                formatted = f"*{core}*"
            else:
                formatted = core
            p_parts.append(f"{pref}{formatted}{suff}")
        parts.append(''.join(p_parts))
    return '<br>'.join(parts)

def format_paragraph_runs(p):
    parts = []
    for r in p.runs:
        t = r.text
        if not t:
            continue
        leading = len(t) - len(t.lstrip())
        trailing = len(t) - len(t.rstrip())
        core = t.strip()
        if not core:
            parts.append(t)
            continue
        
        pref = t[:leading]
        suff = t[len(t)-trailing:] if trailing else ''
        
        if r.bold and r.italic:
            formatted = f"***{core}***"
        elif r.bold:
            formatted = f"**{core}**"
        elif r.italic:
            formatted = f"*{core}*"
        else:
            formatted = core
        parts.append(f"{pref}{formatted}{suff}")
    return ''.join(parts)

def clean_cell_text(text):
    text = text.replace('|', '\\|')
    text = re.sub(r'\r?\n', '<br>', text.strip())
    return text

def convert_table(tbl, tbl_index):
    rows = tbl.rows
    # Check 1x1 special tables
    if len(rows) == 1 and len(tbl.columns) == 1:
        raw_text = rows[0].cells[0].text.strip()
        if tbl_index == 0:
            # MỤC ĐÍCH
            body = raw_text.replace("MỤC ĐÍCH", "").strip()
            return f"> [!NOTE]\n> **MỤC ĐÍCH**: {body}\n"
        elif tbl_index == 7:
            # KHÔNG TỰ NHẬN ĐẠT KPI
            body = raw_text.replace("KHÔNG TỰ NHẬN ĐẠT KPI", "").strip()
            return f"> [!WARNING]\n> **KHÔNG TỰ NHẬN ĐẠT KPI**: {body}\n"
        elif tbl_index == 10:
            # ĐIỂM CẦN THẬN TRỌNG
            body = raw_text.replace("ĐIỂM CẦN THẬN TRỌNG", "").strip()
            return f"> [!IMPORTANT]\n> **ĐIỂM CẦN THẬN TRỌNG**: {body}\n"
        elif tbl_index == 16:
            # Fallback summary
            body = raw_text.replace("Fallback summary [minh họa]:", "").strip()
            return f"**Fallback summary [minh họa]:**\n\n```text\n{body}\n```\n"
        elif tbl_index == 20:
            # JSON prediction API response
            return f"```json\n{raw_text}\n```\n"
        elif tbl_index == 21:
            # HTTP API requests
            return f"```http\n{raw_text}\n```\n"
        elif tbl_index == 29:
            # Directory tree
            return f"```text\n{raw_text}\n```\n"
        elif tbl_index == 31:
            # Python pseudocode
            return f"```python\n{raw_text}\n```\n"
        elif tbl_index == 32:
            # JSON brief schema
            return f"```json\n{raw_text}\n```\n"
        else:
            return f"> {raw_text}\n"

    # Multi-cell data tables
    md_lines = []
    # Header row
    headers = [clean_cell_text(format_cell_runs(c)) for c in rows[0].cells]
    md_lines.append("| " + " | ".join(headers) + " |")
    md_lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
    
    # Body rows
    for r in rows[1:]:
        row_cells = [clean_cell_text(format_cell_runs(c)) for c in r.cells]
        md_lines.append("| " + " | ".join(row_cells) + " |")
    
    return "\n".join(md_lines) + "\n"

output_lines = []
tbl_counter = 0

body_elements = doc.element.body

in_toc = False

for child in body_elements:
    if isinstance(child, CT_P):
        p = Paragraph(child, doc)
        raw_text = p.text.strip()
        xml_str = p._p.xml
        
        # Check if contains image
        if 'rId11' in xml_str:
            output_lines.append("![Hình 1. Four-layer architecture](images/image1.png)\n")
            continue
        elif 'rId12' in xml_str:
            output_lines.append("![Hình 2. Luồng ML đề xuất](images/image2.png)\n")
            continue
        elif 'rId13' in xml_str:
            output_lines.append("![Hình 3. LLM Advisor](images/image3.png)\n")
            continue

        if not raw_text:
            continue

        style_name = p.style.name

        # Title handling
        if raw_text == "LEARNGUARD":
            output_lines.append("# LEARNGUARD\n")
            continue
        elif raw_text == "SYSTEM ARCHITECTURE\n& TECHNICAL DESIGN" or raw_text == "SYSTEM ARCHITECTURE & TECHNICAL DESIGN":
            output_lines.append("## SYSTEM ARCHITECTURE & TECHNICAL DESIGN\n")
            continue
        elif raw_text == "Student Success Early-Warning Assistant":
            output_lines.append("### Student Success Early-Warning Assistant\n")
            continue

        if style_name == "Heading 1":
            in_toc = False
            output_lines.append(f"\n# {raw_text}\n")
            continue
        elif style_name == "Heading 2":
            if raw_text == "Mục lục":
                in_toc = True
                output_lines.append("\n## Mục lục\n")
                continue
            else:
                in_toc = False
                output_lines.append(f"\n## {raw_text}\n")
                continue

        if in_toc and style_name == "Body Small":
            # Table of contents item
            # Create anchor slug
            anchor = raw_text.lower()
            anchor = re.sub(r'[^a-z0-9\s-]', '', anchor)
            anchor = re.sub(r'\s+', '-', anchor.strip())
            output_lines.append(f"- [{raw_text}](#{anchor})")
            continue

        if style_name == "Muted Text":
            formatted = format_paragraph_runs(p)
            output_lines.append(f"*{formatted}*\n")
            continue

        # Normal paragraph or body text
        formatted = format_paragraph_runs(p)
        
        # Bullet list: starts with •
        if re.match(r'^[•\*\-]\s+', raw_text):
            # Clean leading bullet symbol from formatted string
            item_text = re.sub(r'^\s*(\*\*|\*|\*\*\*)?[•\*\-]\s*(\*\*|\*|\*\*\*)?\s*', '', formatted)
            output_lines.append(f"- {item_text}")
        elif re.match(r'^☐\s+', raw_text):
            # Checkbox
            item_text = re.sub(r'^\s*(\*\*|\*|\*\*\*)?☐\s*(\*\*|\*|\*\*\*)?\s*', '', formatted)
            output_lines.append(f"- [ ] {item_text}")
        elif re.match(r'^\d+\.\s+', raw_text):
            # Numbered list
            m = re.match(r'^(\d+)\.\s+(.*)', raw_text)
            num = m.group(1)
            # Remove leading number from formatted
            item_text = re.sub(r'^\s*(\*\*|\*|\*\*\*)?\d+\.\s*(\*\*|\*|\*\*\*)?\s*', '', formatted)
            output_lines.append(f"{num}. {item_text}")
        else:
            output_lines.append(f"{formatted}\n")

    elif isinstance(child, CT_Tbl):
        tbl = Table(child, doc)
        table_md = convert_table(tbl, tbl_counter)
        output_lines.append("\n" + table_md)
        tbl_counter += 1

final_md = "\n".join(output_lines)

# Post-processing clean up: consecutive blank lines
final_md = re.sub(r'\n{3,}', '\n\n', final_md)

with open(MD_PATH, 'w', encoding='utf-8') as f:
    f.write(final_md)

print(f"Successfully converted to {MD_PATH}")
print(f"Total tables converted: {tbl_counter}")
