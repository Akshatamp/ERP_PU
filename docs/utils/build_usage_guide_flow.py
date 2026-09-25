"""Build the flow diagram for the Haegl CampusOS Complete Usage Guide.

Generates:
    docs/usage_guide_flow.svg   (vector)
    docs/usage_guide_flow.png   (raster, via weasyprint + pymupdf)

The diagram maps the document structure as a top-down flow:
    START -> Phase I (Install, §1-7) -> Phase II (First-time config, §8-22)
          -> Phase III (Daily operations, §23-32, recurring cycle)
          -> Phase IV (System admin, §33-37) -> Phase V (Reference, §38-39)

Usage:
    python docs/utils/build_usage_guide_flow.py
"""
import html
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_SVG = os.path.join(BASE_DIR, "docs", "usage_guide_flow.svg")
OUT_PNG = os.path.join(BASE_DIR, "docs", "usage_guide_flow.png")
OUT_JPG = os.path.join(BASE_DIR, "docs", "usage_guide_flow.jpg")
TMP_PDF = os.path.join(os.path.dirname(OUT_SVG), "_usage_guide_flow_tmp.pdf")

W = 1160
FONT = "'Segoe UI', Calibri, 'Helvetica Neue', Arial, sans-serif"

PHASES = {
    "I": dict(
        color="#1d4ed8", tint="#eff6ff",
        header="PHASE I  ·  INSTALLATION & SETUP  ·  §1–7",
        nums=list(range(1, 8)),
        titles=[
            "System Requirements", "Database Setup", "Project Installation",
            "Environment Config", "Running Migrations", "Seeding Sample Data",
            "Starting the Server",
        ],
        chip_w=130, chip_h=58, cols=7, serpentine=False,
    ),
    "II": dict(
        color="#4f46e5", tint="#eef2ff",
        header="PHASE II  ·  FIRST-TIME CONFIGURATION  ·  §8–22  (perform in order)",
        nums=list(range(8, 23)),
        titles=[
            "First Login", "Create Institution", "Staff User Accounts",
            "Academic Year", "Departments", "Programs",
            "Years / Semesters", "Sections", "Subjects",
            "Course Subjects", "Faculty Allocation", "Set Up Timetable",
            "Add Students", "Fee Structure", "Assign Fees",
        ],
        chip_w=180, chip_h=58, cols=5, serpentine=True,
    ),
    "III": dict(
        color="#047857", tint="#ecfdf5",
        header="PHASE III  ·  DAILY OPERATIONS  ·  §23–32  (recurring cycle)",
        nums=list(range(23, 33)),
        titles=[
            "Mark Attendance", "Manage Assignments", "Conduct Exams",
            "Enter Marks", "Process Results", "Collect Fees",
            "HR & Leave", "Manage Admissions", "Send Notifications",
            "View Reports",
        ],
        chip_w=180, chip_h=58, cols=5, serpentine=True, loop=True,
    ),
    "IV": dict(
        color="#7c3aed", tint="#f5f3ff",
        header="PHASE IV  ·  SYSTEM ADMINISTRATION  ·  §33–37  (ongoing, governs all access)",
        nums=list(range(33, 38)),
        titles=[
            "Manage Users", "Roles & Permissions", "Audit Logs",
            "Bulk Import", "Print & Export",
        ],
        chip_w=180, chip_h=58, cols=5, serpentine=False,
    ),
}


def esc(s):
    return html.escape(s, quote=True)


def marker(mid, color):
    return (
        f'<marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" '
        f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker>'
    )


def text(x, y, s, size=13, weight="normal", fill="#1f2937", anchor="middle",
         spacing=None, family=FONT):
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{ls}>'
            f'{esc(s)}</text>')


def chip(x, y, w, h, num, title, color):
    """Numbered step chip: section number + title (up to 2 wrapped lines)."""
    g = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" '
         f'fill="#ffffff" stroke="{color}" stroke-width="1.6"/>']
    g.append(text(x + w / 2, y + 17, f"§{num}", size=10.5, weight="600",
                  fill=color))
    # wrap title to at most 2 lines (~7.3px/char at 12.5pt)
    max_chars = max(10, int((w - 16) / 7.3))
    words, lines, cur = title.split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if len(trial) <= max_chars:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    lines = lines[:2]
    if len(lines) == 1:
        g.append(text(x + w / 2, y + 40, lines[0], size=12.5, weight="700"))
    else:
        g.append(text(x + w / 2, y + 36, lines[0], size=12.5, weight="700"))
        g.append(text(x + w / 2, y + 51, lines[1], size=12.5, weight="700"))
    return g


def row_xs(n_cols, chip_w, gap, total_w=W):
    span = n_cols * chip_w + (n_cols - 1) * gap
    x0 = (total_w - span) / 2
    return [x0 + i * (chip_w + gap) for i in range(n_cols)]


def render_phase(key, y):
    """Render one phase band. Returns (svg_parts, height)."""
    p = PHASES[key]
    color, tint = p["color"], p["tint"]
    cols, cw, ch = p["cols"], p["chip_w"], p["chip_h"]
    gap = 30
    rows = (len(p["titles"]) + cols - 1) // cols
    band_h = 48 + rows * ch + (rows - 1) * 36 + 18
    parts = [f'<rect x="40" y="{y}" width="{W - 80}" height="{band_h}" rx="16" '
             f'fill="{tint}" stroke="{color}" stroke-width="1.4" stroke-opacity="0.55"/>']
    # header badge
    hw = 14 + len(p["header"]) * 7.4
    parts.append(f'<rect x="56" y="{y + 12}" width="{hw}" height="26" rx="13" '
                 f'fill="{color}"/>')
    parts.append(text(56 + hw / 2, y + 29.5, p["header"], size=12, weight="700",
                      fill="#ffffff", spacing="0.4"))

    xs = row_xs(cols, cw, gap)
    row_ys = [y + 48 + r * (ch + 36) for r in range(rows)]
    mid_mark = f"m{key}"
    parts.append(f"<defs>{marker(mid_mark, color)}</defs>")

    for i, (num, title) in enumerate(zip(p["nums"], p["titles"])):
        r, c = divmod(i, cols)
        # serpentine: even rows L->R, odd rows R->L
        if p["serpentine"] and r % 2 == 1:
            c = cols - 1 - c
        cx, cy = xs[c], row_ys[r]
        parts.extend(chip(cx, cy, cw, ch, num, title, color))
        # arrow to next chip in flow order
        if i + 1 < len(p["titles"]):
            nr, nc = divmod(i + 1, cols)
            if nr == r:
                if p["serpentine"] and r % 2 == 1:
                    # odd row flows right -> left: start at current chip,
                    # arrowhead into the next chip (left of us)
                    nxt_c = cols - 1 - nc
                    parts.append(
                        f'<line x1="{cx - 2}" y1="{cy + ch / 2}" '
                        f'x2="{xs[nxt_c] + cw + 4}" y2="{cy + ch / 2}" '
                        f'stroke="{color}" stroke-width="1.8" '
                        f'marker-end="url(#{mid_mark})"/>'
                    )
                else:
                    # even row flows left -> right
                    parts.append(
                        f'<line x1="{cx + cw + 2}" y1="{cy + ch / 2}" '
                        f'x2="{xs[nc] - 4}" y2="{cy + ch / 2}" stroke="{color}" '
                        f'stroke-width="1.8" marker-end="url(#{mid_mark})"/>'
                    )
            else:
                # row wrap: vertical connector under current chip into the
                # first chip of the next row (same column side)
                wrap_c = cols - 1 if (p["serpentine"] and r % 2 == 0) else 0
                wrap_c = c if not p["serpentine"] else wrap_c
                x = xs[wrap_c] + cw / 2
                y1, y2 = cy + ch + 2, row_ys[nr] - 4
                parts.append(
                    f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="{color}" '
                    f'stroke-width="1.8" marker-end="url(#{mid_mark})"/>'
                )
    return parts, band_h


def build_svg():
    defs = [
        f"<defs>{marker('arrowGray', '#475569')}{marker('arrowLoop', '#047857')}"
        f"{marker('arrowStart', '#1d4ed8')}</defs>"
    ]
    body = [f'<rect width="{W}" height="HEIGHT" fill="#ffffff"/>']

    # Title block
    body.append(text(W / 2, 44, "HAEGL CAMPUSOS — COMPLETE USAGE GUIDE · FLOW DIAGRAM",
                     size=25, weight="700", fill="#0f172a"))
    body.append(text(
        W / 2, 72,
        "Installation  →  First-Time Configuration  →  Daily Operations  →  System Administration  →  Reference",
        size=13.5, weight="500", fill="#475569"))

    # START box
    sy = 94
    body.append(f'<rect x="300" y="{sy}" width="560" height="62" rx="31" '
                f'fill="#0f172a"/>')
    body.append(text(W / 2, sy + 26, "START — SERVER RUNNING", size=14,
                     weight="700", fill="#ffffff", spacing="1"))
    body.append(text(W / 2, sy + 47,
                     "https://campusos.haegl.in/   ·   Landing  →  Login  →  /dashboard/",
                     size=12.5, fill="#c7d2fe"))
    body.append(f'<line x1="{W / 2}" y1="{sy + 64}" x2="{W / 2}" y2="{sy + 96}" '
                f'stroke="#475569" stroke-width="2" marker-end="url(#arrowGray)"/>')

    y = sy + 104
    band_tops = {}
    for key in ["I", "II", "III", "IV"]:
        parts, h = render_phase(key, y)
        band_tops[key] = (y, h)
        body.extend(parts)
        y += h
        body.append(f'<line x1="{W / 2}" y1="{y + 6}" x2="{W / 2}" y2="{y + 40}" '
                    f'stroke="#475569" stroke-width="2" '
                    f'marker-end="url(#arrowGray)"/>')
        y += 50

    # Phase V: reference band
    v_color, v_tint = "#b45309", "#fffbeb"
    band_h = 48 + 78 + 18
    body.append(f'<rect x="40" y="{y}" width="{W - 80}" height="{band_h}" rx="16" '
                f'fill="{v_tint}" stroke="{v_color}" stroke-width="1.4" '
                f'stroke-opacity="0.55"/>')
    vheader = "PHASE V  ·  CREDENTIALS & URL REFERENCE  ·  §38–39"
    hw = 14 + len(vheader) * 7.4
    body.append(f'<rect x="56" y="{y + 12}" width="{hw}" height="26" rx="13" '
                f'fill="{v_color}"/>')
    body.append(text(56 + hw / 2, y + 29.5, vheader, size=12, weight="700",
                     fill="#ffffff", spacing="0.4"))
    vy = y + 48
    for bx, (num, t1, t2) in zip(
        (60, 600),
        (("38", "Login Credentials", "All roles · emails · usernames · passwords"),
         ("39", "URL Reference Map", "Every page, API prefix & admin endpoint")),
    ):
        body.append(f'<rect x="{bx}" y="{vy}" width="500" height="78" rx="10" '
                    f'fill="#ffffff" stroke="{v_color}" stroke-width="1.6"/>')
        body.append(text(bx + 20, vy + 24, f"§{num}", size=11, weight="700",
                         fill=v_color, anchor="start"))
        body.append(text(bx + 62, vy + 24, t1, size=14, weight="700",
                         anchor="start"))
        body.append(text(bx + 20, vy + 50, t2, size=12, fill="#64748b",
                         anchor="start"))
    y += band_h

    # Recurring-cycle loop arrow on the right of Phase III
    top, h3 = band_tops["III"]
    rx = W - 40
    ry_mid = top + h3 / 2
    body.append(
        f'<path d="M {rx},{ry_mid} H {rx + 26} V {top + 30} H {rx + 6}" '
        f'fill="none" stroke="#047857" stroke-width="2" '
        f'marker-end="url(#arrowLoop)" stroke-dasharray="6 4"/>'
    )
    body.append(
        f'<text x="{rx + 38}" y="{ry_mid}" font-family="{FONT}" font-size="10.5" '
        f'font-weight="700" fill="#047857" text-anchor="middle" '
        f'transform="rotate(-90 {rx + 38} {ry_mid})">REPEATS EVERY DAY / TERM</text>'
    )

    # Footer
    fy = y + 34
    body.append(text(
        W / 2, fy,
        "Chip numbers (§) match the sections of: Haegl CampusOS — Complete Usage Guide (v1.0, September 2026)",
        size=11.5, fill="#64748b"))
    body.append(text(
        W / 2, fy + 18,
        "Phase II steps must be done in sequence · Phase III loops daily · Phase IV governs access across all phases",
        size=11.5, fill="#94a3b8"))

    height = int(fy + 40)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
        f'viewBox="0 0 {W} {height}">'
        + "".join(defs) + "".join(body).replace("HEIGHT", str(height)) + "</svg>"
    )
    return svg, height


def svg_to_png(svg_path, png_path, jpg_path=None, svg_height=None, dpi_scale=2):
    """Rasterise SVG -> PNG/JPG via weasyprint (PDF) + pymupdf (pixmap)."""
    from weasyprint import HTML
    import fitz

    page_h = svg_height or 10000
    page_html = (
        f'<!DOCTYPE html><html><head><meta charset="utf-8">'
        f'<style>@page {{ size: {W}px {page_h}px; margin: 0; }} '
        f'html, body {{ margin: 0; padding: 0; }} '
        f'img {{ display: block; width: {W}px; }}</style></head>'
        f'<body><img src="{os.path.basename(svg_path)}"></body></html>'
    )
    HTML(string=page_html, base_url=os.path.dirname(svg_path)).write_pdf(TMP_PDF)
    doc = fitz.open(TMP_PDF)
    pix = doc[0].get_pixmap(dpi=96 * dpi_scale, alpha=False)
    pix.save(png_path)
    if jpg_path:
        pix.save(jpg_path, jpg_quality=92)
    doc.close()
    os.remove(TMP_PDF)


def main():
    svg, height = build_svg()
    with open(OUT_SVG, "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"OK  {OUT_SVG}  ({os.path.getsize(OUT_SVG):,} bytes, {height}px tall)")
    try:
        svg_to_png(OUT_SVG, OUT_PNG, OUT_JPG, svg_height=height)
        print(f"OK  {OUT_PNG}  ({os.path.getsize(OUT_PNG):,} bytes)")
        print(f"OK  {OUT_JPG}  ({os.path.getsize(OUT_JPG):,} bytes)")
    except Exception as exc:  # noqa: BLE001
        print(f"WARN raster render failed ({exc}); SVG is still available.")


if __name__ == "__main__":
    main()