"""Build the 'Haegl CampusOS — Student Lifecycle Guide + Role Manuals' PDF.

Primary renderer: weasyprint (Markdown -> HTML -> PDF).
Fallback:      reportlab (simple line-based renderer) if weasyprint fails.

Usage:
    python docs/utils/build_guide_pdf.py

Output:
    docs/manuals/Haegl_CampusOS_Student_Lifecycle_Guide.pdf
"""
import os
import re
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MANUALS_DIR = os.path.join(BASE_DIR, "docs", "manuals")
UTILS_DIR = os.path.join(BASE_DIR, "docs", "utils")
OUTPUT_PDF = os.path.join(
    MANUALS_DIR, "Haegl_CampusOS_Student_Lifecycle_Guide.pdf"
)

TITLE = "Haegl CampusOS"
SUBTITLE = "Student Lifecycle Guide — From Application to Graduation"
INSTITUTION = "Impulse College (IMPULSE) — PUC College of Science & Commerce"

LIFECYCLE_FILE = os.path.join(MANUALS_DIR, "student_lifecycle_guide.md")

# Part II: role manuals, in reading order.
ROLE_MANUALS = [
    ("00_common_guide.md", "Common Guide for All Users"),
    ("01_public_applicant.md", "Public Applicant Manual (Online Admission)"),
    ("02_super_admin.md", "Super Admin Manual"),
    ("03_principal.md", "Principal Manual"),
    ("04_hod.md", "HOD Manual"),
    ("05_faculty.md", "Faculty Manual"),
    ("06_student.md", "Student Manual"),
    ("07_admin_staff.md", "Admin Staff Manual"),
    ("08_accountant.md", "Accountant Manual"),
    ("09_hr_manager.md", "HR Manager Manual"),
]

EXTRA_APPENDICES = [
    ("../carry_forward_system.md", "Appendix C — Student Subject Carry-Forward System"),
]


def strip_images(md_text):
    """Remove image references (the guide is intentionally text/tables only)."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md_text)
    # Remove any leftover empty-image wrappers and stray markdown tags.
    text = text.replace("![", "")
    return text


def convert_markdown(md_text):
    import markdown as md  # noqa: N812 (local import, guard by name)
    return md.markdown(
        md_text,
        extensions=[
            "tables",
            "fenced_code",
            "toc",
            "sane_lists",
            "nl2br",
        ],
        output_format="html5",
    )


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def html_escape(text):
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def build_toc_items(html, key=None):
    """Extract (level, title, anchor) from rendered HTML headings.

    The markdown 'toc' extension adds ids to headings (text already HTML-escaped
    by the markdown library). When key is given, ids were prefixed with '{key}-'
    to avoid collisions across documents.
    """
    items = []
    pattern = re.compile(
        r"<h([1-6])[^>]*\sid=\"([^\"]+)\"[^>]*>(.*?)</h\1>",
        re.DOTALL,
    )
    for match in pattern.finditer(html):
        level = int(match.group(1))
        anchor = match.group(2)
        title = re.sub(r"<[^>]+>", "", match.group(3)).strip()
        items.append((level, title, anchor))
    return items


def render_part_i_html(md_text):
    md_text = strip_images(md_text)
    html = convert_markdown(md_text)
    return html, build_toc_items(html)


def render_manual_html(filename, display_title):
    path = os.path.join(MANUALS_DIR, filename)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Manual not found: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        md_text = strip_images(fh.read())
    key = slugify(os.path.splitext(filename)[0])
    html_raw = convert_markdown(md_text)
    # Prefix heading ids so anchors are unique across all manuals.
    html = re.sub(
        r'(<h([1-6])[^>]*\s)id="([^"]+)"',
        lambda m: f'{m.group(1)}id="{key}-{m.group(3)}"',
        html_raw,
    )
    items = build_toc_items(html, key=key)
    # Manual title may have been rewritten by toc anchor prefixes; keep outer title.
    return html, items, key


def build_html():
    import markdown as md  # noqa: F401 (ensures module loadable early)

    part_i_html, part_i_toc = render_part_i_html(
        open(LIFECYCLE_FILE, "r", encoding="utf-8").read()
    )

    # ---- TOC rows per part ----
    toc_parts = []

    # Part I: lifecycle title + sections.
    toc_part_i = ['<div class="toc-part">Part I — The Student Lifecycle</div>']
    for level, title, anchor in part_i_toc:
        toc_part_i.append(
            f'<a class="toc-row l{level}" href="#{anchor}">'
            f'<span class="t">{title}</span></a>'
        )
    toc_parts.append("\n".join(toc_part_i))

    # Part II: each manual title + its sections.
    toc_part_ii = ['<div class="toc-part">Part II — Role Manuals</div>']
    toc_part_ii.append(
        '<a class="toc-row l1" href="#common-guide">'
        '<span class="t">Common Guide for All Users</span></a>'
    )
    manual_html_parts = []
    for idx, (filename, display_title) in enumerate(ROLE_MANUALS):
        html, items, key = render_manual_html(filename, display_title)
        # Manual title row + child sections.
        toc_part_ii.append(
            f'<a class="toc-row l1" href="#{key}">'
            f'<span class="t">{html_escape(display_title)}</span></a>'
        )
        for level, title, anchor in items:
            if level <= 1:
                continue
            toc_part_ii.append(
                f'<a class="toc-row l{level - 1}" href="#{anchor}">'
                f'<span class="t">{title}</span></a>'
            )
        manual_html_parts.append((key, html))

    # Wrap the first manual (common guide) together with the Part II flow; the
    # 'first' class keeps it on the same page as the divider (no blank page).
    part_ii_content = (
        f'<section id="{manual_html_parts[0][0]}" class="chapter first">'
        f'{manual_html_parts[0][1]}'
        '</section>'
        + "".join(
            f'<section id="{key}" class="chapter">{html}</section>'
            for key, html in manual_html_parts[1:]
        )
    )
    toc_parts.append("\n".join(toc_part_ii))

    # Part III: technical appendices.
    appendix_html_parts = []
    for rel, display_title in EXTRA_APPENDICES:
        path = os.path.normpath(os.path.join(MANUALS_DIR, rel))
        with open(path, "r", encoding="utf-8") as fh:
            md_text = strip_images(fh.read())
        key = slugify(os.path.splitext(os.path.basename(rel))[0])
        html_raw = convert_markdown(md_text)
        html = re.sub(
            r"(<h([1-6])[^>]*\s)id=\"([^\"]+)\"",
            lambda m: f'{m.group(1)}id="{key}-{m.group(3)}"',
            html_raw,
        )
        appendix_html_parts.append((key, html))

    if appendix_html_parts:
        toc_part_iii = ['<div class="toc-part">Part III — Technical Appendices</div>']
        for _, display_title in EXTRA_APPENDICES:
            key = slugify(os.path.splitext(os.path.basename(_))[0])
            toc_part_iii.append(
                f'<a class="toc-row l1" href="#{key}">'
                f'<span class="t">{html_escape(display_title)}</span></a>'
            )
        toc_parts.append("\n".join(toc_part_iii))

    part_iii_content = "".join(
        (
            f'<section id="{key}" class="{cls}">{html}</section>'
            for (key, html), cls in zip(
                appendix_html_parts,
                ["chapter first"] + ["chapter"] * (len(appendix_html_parts) - 1),
            )
        )
    )

    toc_html = '<nav class="toc">' + "\n".join(toc_parts) + "</nav>"

    cover_html = f"""
    <article class="cover">
      <div class="cover-band"></div>
      <h1 class="cover-title">{html_escape(TITLE)}</h1>
      <p class="cover-subtitle">{html_escape(SUBTITLE)}</p>
      <div class="cover-rule"></div>
      <p class="cover-institution">{html_escape(INSTITUTION)}</p>
      <div class="cover-meta">
        <table class="no-border">
          <tr><td><strong>Product</strong></td><td>Haegl CampusOS</td></tr>
          <tr><td><strong>Production URL</strong></td><td>https://campusos.haegl.in/</td></tr>
          <tr><td><strong>Active academic year</strong></td><td>2026–2027</td></tr>
          <tr><td><strong>Contents</strong></td><td>Student lifecycle guide (application → graduation) + full role manuals</td></tr>
        </table>
      </div>
      <p class="cover-foot">For demo data and common help, see the Common Guide for All Users in Part II.</p>
    </article>
    """
    part_i_header = """
    <section class="part-divider chapter" id="part1">
      <div class="part-kicker">Part I</div>
      <h1>The Student Lifecycle — Application to Graduation</h1>
      <p>One student's complete journey through the system, stage by stage.</p>
    </section>
    """
    part_ii_header = """
    <section class="part-divider chapter" id="part2">
      <div class="part-kicker">Part II</div>
      <h1>Role Manuals</h1>
      <p>The full role-by-role manuals that power the lifecycle.</p>
    </section>
    """
    part_iii_header = """
    <section class="part-divider chapter" id="part3">
      <div class="part-kicker">Part III</div>
      <h1>Technical Appendices</h1>
      <p>Supplementary reference material.</p>
    </section>
    """

    body = (
        cover_html
        + '<section id="toc-page" class="toc-page"><h1>Contents</h1>'
        + toc_html
        + "</section>"
        + part_i_header
        + f'<section id="lifecycle" class="chapter first">{part_i_html}</section>'
        + part_ii_header
        + part_ii_content
    )
    if appendix_html_parts:
        body += part_iii_header + part_iii_content

    return body


CSS = """
@page {
  size: A4;
  margin: 2.2cm 1.8cm 2.2cm 1.8cm;
  @top-center {
    content: "Haegl CampusOS — Student Lifecycle Guide";
    font-family: 'Segoe UI', Calibri, sans-serif;
    font-size: 8pt; color: #7a8699;
  }
  @bottom-center {
    content: "Page " counter(page) " of " counter(pages);
    font-family: 'Segoe UI', Calibri, sans-serif;
    font-size: 8pt; color: #7a8699;
  }
}
@page cover {
  margin: 0;
  @top-center { content: none; }
  @bottom-center { content: none; }
}

:root { --ink: #1f2430; --muted: #5b6472; --accent: #1861c0; --soft: #eef2f8; }

html { font-size: 10.2pt; }
body {
  font-family: 'Segoe UI', Calibri, 'Helvetica Neue', sans-serif;
  color: var(--ink);
  line-height: 1.5;
}
h1, h2, h3, h4 { font-family: 'Segoe UI', Calibri, sans-serif; color: #101623; line-height: 1.25; }
h1 { font-size: 17pt; margin: 1.6em 0 0.6em; border-bottom: 2px solid var(--accent); padding-bottom: 4px; page-break-after: avoid; }
h2 { font-size: 13.5pt; margin: 1.5em 0 0.5em; color: var(--accent); page-break-after: avoid; }
h3 { font-size: 11.5pt; margin: 1.2em 0 0.4em; page-break-after: avoid; }
h4 { font-size: 10.5pt; margin: 1em 0 0.3em; page-break-after: avoid; }
p { margin: 0.5em 0; }
ul, ol { margin: 0.4em 0 0.6em 1.3em; padding-left: 0.4em; }
li { margin: 0.15em 0; }
blockquote {
  margin: 0.7em 0;
  padding: 0.45em 0.9em;
  border-left: 3px solid var(--accent);
  background: var(--soft);
  color: #333b49;
}
blockquote p { margin: 0.2em 0; }
code {
  font-family: Consolas, 'Courier New', monospace;
  font-size: 88%;
  background: #f2f4f8;
  padding: 1px 4px;
  border-radius: 3px;
}
pre {
  background: #f4f6fa; border: 1px solid #dfe4ec; border-radius: 6px;
  padding: 0.7em 0.9em; overflow-wrap: break-word; white-space: pre-wrap;
}
pre code { background: none; padding: 0; }
hr { border: none; border-top: 1px solid #d9dee7; margin: 1.4em 0; }

table {
  border-collapse: collapse; width: 100%; margin: 0.7em 0;
  font-size: 9.4pt;
}
th, td { border: 1px solid #ccd3dd; padding: 4px 7px; text-align: left; vertical-align: top; }
th { background: #e8edf5; color: #101623; }
tr:nth-child(even) td { background: #fafbfd; }
table.no-border { border: none; }
table.no-border th, table.no-border td { border: none; padding: 3px 10px 3px 0; background: none; }

a { color: var(--accent); text-decoration: none; }

/* Cover */
.cover { page: cover; break-after: page; position: relative; height: 100%; background: #ffffff; padding: 3.2cm 2.4cm; }
.cover-band {
  position: absolute; top: 0; left: 0; right: 0; height: 1.1cm;
  background: linear-gradient(90deg, var(--accent), #2f8bff);
}
.cover-title { font-size: 40pt; font-weight: 700; color: #101623; margin: 1.4cm 0 0.1cm; letter-spacing: -0.5px; }
.cover-subtitle { font-size: 15pt; color: var(--muted); margin: 0.2cm 0 0.9cm; }
.cover-rule { width: 5cm; height: 4px; background: var(--accent); margin: 1.1cm 0; }
.cover-institution { font-size: 12.5pt; color: #333b49; font-weight: 600; }
.cover-meta { margin-top: 1.4cm; font-size: 10.5pt; }
.cover-meta table td { padding: 4px 14px 4px 0; }
.cover-foot { margin-top: 2.4cm; color: var(--muted); font-size: 9.5pt; }

/* Part dividers */
.part-divider { break-before: page; margin-top: 6cm; text-align: center; }
.part-divider .part-kicker { font-size: 11pt; letter-spacing: 3px; text-transform: uppercase; color: var(--accent); }
.part-divider h1 { border: none; font-size: 24pt; margin: 0.5cm 0 0.3cm; color: #101623; }
.part-divider p { color: var(--muted); }

/* Chapters (each manual starts on a new page; 'first' follows its divider) */
.chapter { break-before: page; }
.chapter.first { break-before: auto; }

/* TOC */
.toc-page h1 { border: none; font-size: 22pt; }
.toc { margin-top: 0.6cm; }
.toc-part { font-size: 11pt; font-weight: 700; color: var(--accent); margin: 0.7em 0 0.2em; text-transform: uppercase; letter-spacing: 1px; }
.toc-row { display: block; color: var(--ink); text-decoration: none; margin: 0.18em 0; }
.toc-row.l1 { font-weight: 600; font-size: 10.5pt; margin-top: 0.5em; }
.toc-row.l2 { margin-left: 0.8em; font-size: 9.6pt; }
.toc-row.l3 { margin-left: 1.6em; font-size: 9.2pt; color: var(--muted); }
.toc-row.l4, .toc-row.l5, .toc-row.l6 { margin-left: 2.4em; font-size: 9pt; color: var(--muted); }
.toc-row::after {
  content: target-counter(attr(href), page);
  float: right;
  color: var(--muted);
}
"""


def build_with_weasyprint(html_text):
    from weasyprint import HTML

    HTML(string=html_text, base_url=UTILS_DIR).write_pdf(OUTPUT_PDF)


def fallback_reportlab(html_text):
    """Very lightweight fallback if weasyprint is unavailable/fails.

    Converts the existing HTML headings/paragraphs into a plain book-style PDF.
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import (  # noqa: F401
        SimpleDocTemplate, Paragraph, Spacer, PageBreak,
    )

    styles = {
        "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=22, leading=26, spaceAfter=10),
        "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=16, leading=20, spaceBefore=14, spaceAfter=6, textColor=colors.HexColor("#1861c0")),
        "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=13, leading=16, spaceBefore=10, spaceAfter=4),
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=13, spaceAfter=4),
    }
    story = [Paragraph(TITLE, styles["title"]),
             Paragraph(SUBTITLE, styles["body"]),
             Spacer(1, 12)]
    # Strip tags crudely and split into lines for a readable plain output.
    text = re.sub(r"<style.*?</style>", "", html_text, flags=re.DOTALL)
    text = re.sub(r"<article.*?</article>", "", text, flags=re.DOTALL)
    text = re.sub(r"<nav.*?</nav>", "", text, flags=re.DOTALL)

    def clean(s):
        s = re.sub(r"<br\s*/?>", "\n", s)
        s = re.sub(r"</(p|div|li|tr|section)>", "\n", s)
        s = re.sub(r"<[^>]+>", "", s)
        s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
        return s.strip()

    # Emit cleaned raw text lines grouped into paragraphs.
    raw = clean(text)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", raw) if p.strip()]
    for para in paragraphs:
        if para.isupper() or para.startswith(TITLE):
            story.append(Paragraph(para, styles["h1"]))
        else:
            story.append(Paragraph(para.replace("\n", "<br/>"), styles["body"]))
    doc = SimpleDocTemplate(OUTPUT_PDF, pagesize=A4,
                            leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=2.0 * cm, bottomMargin=2.0 * cm)
    doc.build(story)


def main():
    if not os.path.isfile(LIFECYCLE_FILE):
        print(f"ERROR: lifecycle guide not found: {LIFECYCLE_FILE}")
        sys.exit(1)

    html_text = build_html()
    full_html = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{TITLE}</title><style>{CSS}</style></head><body>{html_text}</body></html>"

    try:
        build_with_weasyprint(full_html)
    except Exception as exc:  # noqa: BLE001
        print(f"weasyprint failed ({exc}); falling back to reportlab.")
        try:
            fallback_reportlab(full_html)
        except Exception as exc2:  # noqa: BLE001
            print(f"reportlab fallback also failed: {exc2}")
            sys.exit(2)

    if os.path.isfile(OUTPUT_PDF):
        size = os.path.getsize(OUTPUT_PDF)
        print(f"OK  {OUTPUT_PDF}  ({size:,} bytes)")
    else:
        print("ERROR: PDF was not created.")
        sys.exit(3)


if __name__ == "__main__":
    main()