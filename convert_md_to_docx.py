#!/usr/bin/env python3
"""
Convert Markdown file to Word document (.docx) format.
This script removes markdown syntax and uses proper Word formatting.
"""

import re
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


def add_hyperlink(paragraph, text, url):
    """Add a hyperlink to a paragraph."""
    # This gets access to the document.xml.rels file and gets a new relation id value
    part = paragraph.part
    r_id = part.relate_to(url, 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink', is_external=True)

    # Create the w:hyperlink tag and add needed values
    hyperlink = OxmlElement('w:hyperlink')
    hyperlink.set(qn('r:id'), r_id, )

    # Create a new run element
    new_run = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')

    # Add color
    c = OxmlElement('w:color')
    c.set(qn('w:val'), '0563C1')
    rPr.append(c)

    # Add underline
    u = OxmlElement('w:u')
    u.set(qn('w:val'), 'single')
    rPr.append(u)

    new_run.append(rPr)
    new_run.text = text
    hyperlink.append(new_run)

    paragraph._p.append(hyperlink)
    return hyperlink


def parse_inline_formatting(text, paragraph):
    """Parse inline formatting like bold, italic, code, and links."""
    # Pattern for links: [text](url)
    link_pattern = r'\[([^\]]+)\]\(([^\)]+)\)'
    # Pattern for bold: **text**
    bold_pattern = r'\*\*([^*]+)\*\*'
    # Pattern for inline code: `code`
    code_pattern = r'`([^`]+)`'

    # Split text by these patterns while preserving the matches
    parts = []
    last_end = 0

    # Find all matches for all patterns
    for match in re.finditer(f'({link_pattern})|({bold_pattern})|({code_pattern})', text):
        # Add text before match
        if match.start() > last_end:
            parts.append(('text', text[last_end:match.start()]))

        # Determine which pattern matched
        if match.group(1):  # Link
            link_text = match.group(2)
            link_url = match.group(3)
            parts.append(('link', link_text, link_url))
        elif match.group(4):  # Bold
            parts.append(('bold', match.group(5)))
        elif match.group(6):  # Code
            parts.append(('code', match.group(7)))

        last_end = match.end()

    # Add remaining text
    if last_end < len(text):
        parts.append(('text', text[last_end:]))

    # If no special formatting found, just add the text
    if not parts:
        parts.append(('text', text))

    # Add runs to paragraph based on parts
    for part in parts:
        if part[0] == 'text':
            paragraph.add_run(part[1])
        elif part[0] == 'bold':
            run = paragraph.add_run(part[1])
            run.bold = True
        elif part[0] == 'code':
            run = paragraph.add_run(part[1])
            run.font.name = 'Courier New'
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(199, 37, 78)
        elif part[0] == 'link':
            add_hyperlink(paragraph, part[1], part[2])


def add_table_from_markdown(doc, table_lines):
    """Convert markdown table to Word table."""
    # Parse table rows
    rows = []
    for line in table_lines:
        if '|' in line and not re.match(r'^\s*\|[\s\-:]+\|\s*$', line):
            cells = [cell.strip() for cell in line.split('|')]
            cells = [c for c in cells if c]  # Remove empty cells
            if cells:
                rows.append(cells)

    if not rows:
        return

    # Create table
    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    table.style = 'Light Grid Accent 1'

    # Fill table
    for i, row in enumerate(rows):
        for j, cell_text in enumerate(row):
            cell = table.rows[i].cells[j]
            cell.text = cell_text
            # Make header row bold
            if i == 0:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.bold = True


def convert_markdown_to_docx(md_file, docx_file):
    """Convert markdown file to Word document."""
    doc = Document()

    # Read markdown file
    with open(md_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    i = 0
    in_code_block = False
    code_block_lines = []
    in_table = False
    table_lines = []

    while i < len(lines):
        line = lines[i].rstrip()

        # Handle code blocks
        if line.startswith('```'):
            if in_code_block:
                # End of code block
                code_text = '\n'.join(code_block_lines)
                p = doc.add_paragraph()
                run = p.add_run(code_text)
                run.font.name = 'Courier New'
                run.font.size = Pt(9)
                # Add background color (light gray)
                p.paragraph_format.left_indent = Inches(0.5)
                p.paragraph_format.right_indent = Inches(0.5)
                p.paragraph_format.space_before = Pt(6)
                p.paragraph_format.space_after = Pt(6)

                in_code_block = False
                code_block_lines = []
            else:
                # Start of code block
                in_code_block = True
                code_block_lines = []
            i += 1
            continue

        if in_code_block:
            code_block_lines.append(line)
            i += 1
            continue

        # Handle tables
        if '|' in line and (line.count('|') >= 2):
            if not in_table:
                in_table = True
                table_lines = [line]
            else:
                table_lines.append(line)
            i += 1
            continue
        elif in_table:
            # End of table
            add_table_from_markdown(doc, table_lines)
            in_table = False
            table_lines = []
            continue

        # Skip horizontal rules
        if re.match(r'^-{3,}$', line):
            # Add a paragraph with a bottom border for visual separation
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            i += 1
            continue

        # Skip empty lines
        if not line.strip():
            doc.add_paragraph()
            i += 1
            continue

        # Handle headers
        if line.startswith('#'):
            match = re.match(r'^(#+)\s+(.+)$', line)
            if match:
                level = len(match.group(1))
                text = match.group(2)

                # Remove markdown formatting from header text
                text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
                text = re.sub(r'`([^`]+)`', r'\1', text)

                if level == 1:
                    p = doc.add_heading(text, level=1)
                elif level == 2:
                    p = doc.add_heading(text, level=2)
                elif level == 3:
                    p = doc.add_heading(text, level=3)
                else:
                    p = doc.add_heading(text, level=4)

                i += 1
                continue

        # Handle unordered lists
        if re.match(r'^\s*[-*]\s+', line):
            text = re.sub(r'^\s*[-*]\s+', '', line)
            p = doc.add_paragraph(style='List Bullet')
            parse_inline_formatting(text, p)
            i += 1
            continue

        # Handle ordered lists
        if re.match(r'^\s*\d+\.\s+', line):
            text = re.sub(r'^\s*\d+\.\s+', '', line)
            p = doc.add_paragraph(style='List Number')
            parse_inline_formatting(text, p)
            i += 1
            continue

        # Handle regular paragraphs
        p = doc.add_paragraph()
        parse_inline_formatting(line, p)
        i += 1

    # Handle any remaining table
    if in_table:
        add_table_from_markdown(doc, table_lines)

    # Save document
    doc.save(docx_file)
    print(f"Successfully converted {md_file} to {docx_file}")


if __name__ == "__main__":
    md_file = "/home/user/Skillsync/CODE_REVIEW.md"
    docx_file = "/home/user/Skillsync/CODE_REVIEW.docx"

    convert_markdown_to_docx(md_file, docx_file)
