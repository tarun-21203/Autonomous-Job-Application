"""Tailored resume and cover-letter exports.

Everything in an export comes from the candidate's own resume evidence.
Missing skills are listed as gaps to address, never claimed as experience.
DOCX files are built with the standard library only.
"""
from __future__ import annotations

import io
import re
import zipfile
from xml.sax.saxutils import escape

from backend.app.schemas.domain import ApplicationRecord, CandidateProfile


def _matched_skills(profile: CandidateProfile, application: ApplicationRecord) -> list[str]:
    missing = {s.lower() for s in application.resume_recommendation.missing_keywords}
    wanted = application.job.required_skills + application.job.preferred_skills
    return [s for s in wanted if s.lower() not in missing]


def tailored_resume_markdown(profile: CandidateProfile, application: ApplicationRecord) -> str:
    job = application.job
    rec = application.resume_recommendation
    matched = _matched_skills(profile, application)
    lines = [
        f"# {profile.name or 'Candidate'}",
        "",
        f"Target role: {job.title} at {job.company}"
        + (f" ({job.location})" if job.location else ""),
        "",
        "## Summary",
        "",
        rec.summary,
        "",
        "## Relevant skills",
        "",
        ", ".join(matched) if matched else "See experience below.",
        "",
        "## Experience highlights",
        "",
    ]
    highlights = rec.evidence_used or profile.achievements
    lines.extend(f"- {item}" for item in highlights) if highlights else lines.append(
        "- Add your strongest achievements here.")
    if rec.bullet_suggestions:
        lines += ["", "## Suggested bullet improvements", ""]
        lines.extend(f"- {item}" for item in rec.bullet_suggestions)
    if rec.missing_keywords:
        lines += [
            "",
            "## Gaps to address before applying (do not claim these)",
            "",
            ", ".join(rec.missing_keywords),
        ]
    if profile.resume_text.strip():
        lines += ["", "## Full original resume", "", profile.resume_text.strip()]
    lines += ["", "---", "Generated from your resume evidence. Review every line before sending.", ""]
    return "\n".join(lines)


def cover_letter_markdown(profile: CandidateProfile, application: ApplicationRecord) -> str:
    job = application.job
    rec = application.resume_recommendation
    matched = _matched_skills(profile, application)
    evidence = rec.evidence_used[:3]
    lines = [
        f"# Cover letter - {job.title} at {job.company}",
        "",
        f"Dear {job.company} hiring team,",
        "",
        f"I am applying for the {job.title} role"
        + (f" in {job.location}" if job.location else "")
        + ". My background aligns with the role"
        + (f", particularly in {', '.join(matched[:5])}." if matched else "."),
        "",
    ]
    if evidence:
        lines.append("Relevant experience from my background includes:")
        lines.append("")
        lines.extend(f"- {item}" for item in evidence)
        lines.append("")
    lines += [
        "I would welcome the opportunity to discuss how this experience fits your team.",
        "",
        "Sincerely,",
        profile.name or "Candidate",
        "",
        "---",
        "Draft generated from your resume evidence. Personalise it before sending.",
        "",
    ]
    return "\n".join(lines)


def _docx_paragraph(text: str, style: str | None = None) -> str:
    style_xml = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{style_xml}<w:r><w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r></w:p>"


def markdown_to_docx(markdown: str) -> bytes:
    paragraphs: list[str] = []
    for raw in markdown.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.strip() == "---":
            continue
        if line.startswith("# "):
            paragraphs.append(_docx_paragraph(line[2:], "Title"))
        elif line.startswith("## "):
            paragraphs.append(_docx_paragraph(line[3:], "Heading1"))
        elif line.startswith("- "):
            paragraphs.append(_docx_paragraph(f"• {line[2:]}"))
        else:
            paragraphs.append(_docx_paragraph(re.sub(r"\*\*(.+?)\*\*", r"\1", line)))
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(paragraphs)}</w:body></w:document>"
    )
    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/>'
        '<w:rPr><w:b/><w:sz w:val="40"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/>'
        '<w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>'
        "</w:styles>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/></Relationships>'
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/></Relationships>'
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)
        archive.writestr("word/styles.xml", styles)
        archive.writestr("word/_rels/document.xml.rels", doc_rels)
    return buffer.getvalue()


def export_filename(application: ApplicationRecord, kind: str, extension: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", f"{application.job.company}-{application.job.title}".lower())
    return f"{kind}-{slug.strip('-')}.{extension}"


def markdown_to_pdf(markdown: str) -> bytes:
    """Minimal multi-page PDF writer (standard library only)."""
    import textwrap

    lines: list[tuple[str, int]] = []
    for raw in markdown.splitlines():
        line = raw.rstrip()
        if line.strip() == "---":
            continue
        size = 11
        if line.startswith("# "):
            line, size = line[2:], 18
        elif line.startswith("## "):
            line, size = line[3:], 14
        elif line.startswith("- "):
            line = "• " + line[2:]
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        wrapped = textwrap.wrap(line, width=95) or [""]
        lines.extend((part, size) for part in wrapped)

    pages: list[list[tuple[str, int]]] = [[]]
    y = 750
    for text, size in lines:
        step = size + 6
        if y - step < 50:
            pages.append([])
            y = 750
        pages[-1].append((text, size))
        y -= step

    objects: list[bytes] = []

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    font_id = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids: list[int] = []
    content_ids: list[int] = []
    for page in pages:
        stream_lines = []
        y = 750
        for text, size in page:
            escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            encoded = escaped.encode("latin-1", "replace").decode("latin-1")
            stream_lines.append(
                f"BT /F1 {size} Tf 50 {y} Td ({encoded}) Tj ET")
            y -= size + 6
        stream = "\n".join(stream_lines).encode("latin-1", "replace")
        content_ids.append(add(
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"))
        page_ids.append(0)  # filled after pages object exists
    pages_id = len(objects) + len(page_ids) + 1
    for index, content_id in enumerate(content_ids):
        page_ids[index] = add(
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 612 792] "
            f"/Contents {content_id} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode())
    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    actual_pages_id = add(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode())
    catalog_id = add(f"<< /Type /Catalog /Pages {actual_pages_id} 0 R >>".encode())

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode()
    return bytes(out)


def interview_prep_markdown(profile: CandidateProfile, application: ApplicationRecord) -> str:
    job = application.job
    rec = application.resume_recommendation
    matched = _matched_skills(profile, application)
    lines = [
        f"# Interview prep - {job.title} at {job.company}",
        "",
        "## Your strongest evidence for this role",
        "",
    ]
    lines.extend(f"- {item}" for item in (rec.evidence_used or profile.achievements[:5]))
    lines += ["", "## Likely focus areas", ""]
    lines.extend(f"- Be ready to discuss your experience with {skill}." for skill in matched[:6])
    if rec.missing_keywords:
        lines += ["", "## Gaps they may probe (be honest, show a learning plan)", ""]
        lines.extend(f"- {skill}" for skill in rec.missing_keywords)
    lines += [
        "",
        "## Questions to ask them",
        "",
        "- What does success look like in the first 90 days?",
        "- How is the team structured, and who would I work with most?",
        "- What are the biggest technical challenges right now?",
        "",
        "---",
        "Generated from your resume evidence and the job posting.",
        "",
    ]
    return "\n".join(lines)
