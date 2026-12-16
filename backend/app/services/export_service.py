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
