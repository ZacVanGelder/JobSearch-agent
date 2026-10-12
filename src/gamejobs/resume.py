"""Build a one-page resume (.docx, plus .pdf when LibreOffice is available)."""
import re
import shutil
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.shared import Emu, Pt, RGBColor

DARK = RGBColor(0x1F, 0x29, 0x37)
GRAY = RGBColor(0x44, 0x44, 0x44)
BODY = Pt(9.5)


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")[:40]


def build_resume(profile: dict, summary: str, matched: list, path: Path, games: bool = True) -> Path:
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = sec.bottom_margin = Emu(304800)
    sec.left_margin = sec.right_margin = Emu(444500)

    def para(before=None, after=None, align=None):
        p = doc.add_paragraph()
        if before is not None: p.paragraph_format.space_before = Pt(before)
        if after is not None: p.paragraph_format.space_after = Pt(after)
        if align is not None: p.alignment = align
        return p

    def run(p, text, size=BODY, bold=None, italic=None, color=None):
        r = p.add_run(text)
        r.font.size = size
        if bold is not None: r.bold = bold
        if italic is not None: r.italic = italic
        if color is not None: r.font.color.rgb = color
        return r

    def heading(text):
        run(para(8, 3), text, Pt(10), bold=True, color=DARK)

    def header(left, right):
        p = para(5, 0.3)
        p.paragraph_format.tab_stops.add_tab_stop(Emu(5937250), WD_TAB_ALIGNMENT.RIGHT)
        run(p, left, bold=True)
        run(p, f"\t{right}", italic=True)

    def sub(text):
        run(para(None, 1.5), text, italic=True, color=GRAY)

    def bullet(text):
        p = para(None, 1)
        run(p, "•  ")
        run(p, text)

    run(para(None, 2, WD_ALIGN_PARAGRAPH.CENTER), profile["name"], Pt(16), bold=True, color=DARK)
    run(para(None, 8, WD_ALIGN_PARAGRAPH.CENTER), profile["contact"], Pt(9), color=GRAY)

    heading("SUMMARY")
    run(para(None, 5), summary)

    ed = profile["education"]
    heading("EDUCATION")
    header(f"{ed['school']} — {ed['degree']}", f"Graduated: {ed['graduated']}")
    sub(ed["location"])
    run(para(None, 5), f"Relevant Coursework: {ed['coursework']}")

    heading("EXPERIENCE")
    for e in profile["experience"]:
        header(e["title"], e["dates"])
        sub(e["org"])
        for b in e["bullets"]:
            bullet(b)

    heading("PROJECTS")
    for pr in profile["projects"]:
        if pr.get("games_only") and not games:
            continue
        header(pr["title"], pr["dates"])
        if pr.get("tech"):
            sub(f"Technologies: {pr['tech']}")
        for b in pr["bullets"]:
            bullet(b)

    heading("TECHNICAL SKILLS")
    ordered = [s for s in profile["skills"] if s in matched] + [s for s in profile["skills"] if s not in matched]
    langs = [s for s in ordered if s in ("C++", "Python", "Java", "JavaScript", "SQL")]
    other = [s for s in ordered if s not in langs]
    for label, items in (("Languages", langs), ("Engineering & Tools", other)):
        p = para(None, 3)
        run(p, f"{label}: ", bold=True)
        run(p, ", ".join(items))

    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    return path


def to_pdf(docx_path: Path):
    """Convert with LibreOffice if present; return the PDF path or None."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return None
    subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(docx_path.parent), str(docx_path)],
                   capture_output=True, timeout=120)
    pdf = docx_path.with_suffix(".pdf")
    return pdf if pdf.exists() else None


def resume_filename(job) -> str:
    return f"Zac_Van_Gelder_Resume_{_slug(job.company)}_{_slug(job.title)}.docx"
