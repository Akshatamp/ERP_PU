"""Build the Student Lifecycle flow chart (Application -> Graduation).

Generates:
    docs/student_lifecycle_flow.svg   (vector)
    docs/student_lifecycle_flow.png   (raster)
    docs/student_lifecycle_flow.jpg   (raster)
    docs/student_lifecycle_flow_960x1088.jpg

The chart maps the 10 stages of the pasted "Student Lifecycle Guide":
    1 Application -> 2 Review & shortlist -> 3 Enrolment -> 4 Fees ->
    5 Academic setup -> 6 Daily academics -> 7 Examinations ->
    8 Results -> 9 Year-end promotion (Promoted / ATKT / Detained) ->
    10 Graduation (Passed, fee hard-block)

Usage:
    python docs/utils/build_student_lifecycle_flow.py
"""
import html
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_SVG = os.path.join(BASE_DIR, "docs", "student_lifecycle_flow.svg")
OUT_PNG = os.path.join(BASE_DIR, "docs", "student_lifecycle_flow.png")
OUT_JPG = os.path.join(BASE_DIR, "docs", "student_lifecycle_flow.jpg")
OUT_JPG_960 = os.path.join(BASE_DIR, "docs", "student_lifecycle_flow_960x1088.jpg")
TMP_PDF = os.path.join(os.path.dirname(OUT_SVG), "_student_lifecycle_tmp.pdf")

W = 1160
FONT = "'Segoe UI', Calibri, 'Helvetica Neue', Arial, sans-serif"

SKY = "#0284c7"; SKY_T = "#f0f9ff"
BLUE = "#2563eb"; BLUE_T = "#eff6ff"
TEAL = "#0f766e"; TEAL_T = "#f0fdfa"
AMBER = "#b45309"; AMBER_T = "#fffbeb"
EMERALD = "#047857"; EMERALD_T = "#ecfdf5"
ROSE = "#be123c"; ROSE_T = "#fff1f2"
SLATE = "#64748b"; SLATE_T = "#f8fafc"
GRAY = "#475569"


def esc(s):
    return html.escape(s, quote=True)


def marker(mid, color):
    return (
        f'<marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" '
        f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker>'
    )


def text(x, y, s, size=13, weight="normal", fill="#1f2937", anchor="middle",
         spacing=None, family=FONT, wrap_w=None):
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    out = []
    for line in wrap_lines(s, wrap_w):
        out.append(f'<text x="{x}" y="{y}" font-family="{family}" '
                   f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
                   f'text-anchor="{anchor}"{ls}>{esc(line)}</text>')
        y += size + 3
    return out


def wrap_lines(s, max_w, size=13):
    if max_w is None:
        return [s]
    chars = int(max_w / (size * 0.57))
    words, lines, cur = s.split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if len(trial) <= chars:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def hline(x1, y, x2, color, mid, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{color}" '
            f'stroke-width="1.8" marker-end="url(#{mid})"{d}/>')


def vline(x, y1, y2, color, mid, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    if y2 > y1:
        return (f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="{color}" '
                f'stroke-width="1.8" marker-end="url(#{mid})"{d}/>')
    return (f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="{color}" '
            f'stroke-width="1.8" marker-end="url(#{mid})"{d}/>')


def arrow(x1, y1, x2, y2, color, mid, width=1.8, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{width}" marker-end="url(#{mid})"{d}/>')


def band_rect(y, h, title, color, tint):
    hw = 14 + len(title) * 7.4
    return [
        f'<rect x="40" y="{y}" width="{W - 80}" height="{h}" rx="16" '
        f'fill="{tint}" stroke="{color}" stroke-width="1.4" stroke-opacity="0.55"/>',
        f'<rect x="56" y="{y + 12}" width="{hw}" height="26" rx="13" '
        f'fill="{color}"/>',
    ] + text(56 + hw / 2, y + 29.5, title, size=12, weight="700",
             fill="#ffffff", spacing="0.4")


def chip(x, y, w, h, tag, title, sub, color, tint="#ffffff",
         title_size=13, sub_size=10.5):
    g = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" '
         f'fill="{tint}" stroke="{color}" stroke-width="1.6"/>']
    g += text(x + 14, y + 15, tag, size=9.5, weight="700", fill=color,
              anchor="start", spacing="0.6")
    g += text(x + w / 2, y + 33, title, size=title_size, weight="700",
              fill="#0f172a", wrap_w=w - 24)
    g += text(x + w / 2, y + 55, sub, size=sub_size, fill="#475569",
              wrap_w=w - 24)
    return g


def diamond(cx, cy, w, h, lines, color):
    pts = f"{cx},{cy - h/2} {cx + w/2},{cy} {cx},{cy + h/2} {cx - w/2},{cy}"
    g = [f'<polygon points="{pts}" fill="#ffffff" stroke="{color}" '
         f'stroke-width="1.8"/>']
    n = len(lines)
    start = cy - ((n - 1) * 16) / 2 + 2
    for i, ln in enumerate(lines):
        g += text(cx, start + i * 16, ln, size=11.5, weight="700",
                  fill=color, wrap_w=w - 26)
    return g


def build_svg():
    defs = "<defs>" + "".join(
        marker(m, c) for m, c in [
            ("g", GRAY), ("s", SKY), ("b", BLUE), ("t", TEAL),
            ("a", AMBER), ("e", EMERALD), ("r", ROSE),
        ]
    ) + "</defs>"
    body = [f'<rect width="{W}" height="HEIGHT" fill="#ffffff"/>']

    # Title
    body += text(W / 2, 44, "HAEGL CAMPUSOS — STUDENT LIFECYCLE FLOW CHART",
                 size=26, weight="700", fill="#0f172a")
    body += text(W / 2, 72, "Application  →  Review  →  Enrolment  →  Fees  →  Academics  →  "
                 "Examinations  →  Results  →  Promotion  →  Graduation",
                 size=13.5, weight="500", fill="#475569")

    # START box
    sy = 94
    body.append(f'<rect x="300" y="{sy}" width="560" height="62" rx="31" '
                f'fill="#0f172a"/>')
    body += text(W / 2, sy + 26, "START — PUBLIC ADMISSION FORM", size=14,
                 weight="700", fill="#ffffff", spacing="1")
    body += text(W / 2, sy + 47, "campusos.haegl.in  →  /apply-now/  ·  no login needed",
                 size=12.5, fill="#c7d2fe")
    y = sy + 64
    body.append(vline(W / 2, y, y + 32, GRAY, "g"))

    # -- Band A: Stages 1-3 --------------------------------
    ya = y + 38
    body += band_rect(ya, 196, "STAGES 1–3  ·  APPLICATION, REVIEW & ENROLMENT  ·  "
                      "WHO: APPLICANT → ADMIN STAFF", SKY, SKY_T)
    cya = ya + 48
    cols = 3
    cw, gap = 320, 40
    xs = [60 + i * (cw + gap) for i in range(cols)]
    stages_a = [
        (1, "Application Filling", "Public form · /apply-now/ · returns APP number",
         SKY, SKY_T),
        (2, "Review & Shortlist", "Shortlist / Offered · statuses move forward only",
         SKY, SKY_T),
        (3, "Enrolment", "Auto: account, ID, year-1, section, subjects", SKY, SKY_T),
    ]
    for i, (n, t, s_, c, tint) in enumerate(stages_a):
        body += chip(xs[i], cya, cw, 74, f"STAGE {n}", t, s_, c, tint)
    body.append(hline(xs[0] + cw + 6, cya + 37, xs[1] - 6, SKY, "s"))
    body.append(hline(xs[1] + cw + 6, cya + 37, xs[2] - 6, SKY, "s"))
    # terminal rejection under Stage 2
    tx, ty = xs[1] + cw / 2, cya + 74
    body.append(vline(tx, ty, ty + 30, ROSE, "r"))
    body.append(f'<rect x="{tx - 190}" y="{ty + 32}" width="380" height="38" '
                f'rx="19" fill="{ROSE_T}" stroke="{ROSE}" stroke-width="1.5"/>')
    body += text(tx, ty + 55, "TERMINAL · Rejected / Cancelled — final, can never change",
                 size=11.5, weight="700", fill=ROSE)

    y = ya + 196
    body.append(vline(W / 2, y, y + 34, GRAY, "g"))

    # -- Band B: Stages 4-5 --------------------------------
    yb = y + 40
    body += band_rect(yb, 184, "STAGES 4–5  ·  FEES & FINANCE + ACADEMIC SETUP  ·  "
                      "WHO: ACCOUNTANT / ADMIN STAFF", BLUE, BLUE_T)
    cyb = yb + 48
    stages_b = [
        (4, "Fees", "Structure → assign → collect → receipts (REC-…) · summary",
         BLUE, BLUE_T),
        (5, "Academic Setup", "Years, programs, sections, subjects, faculty",
         BLUE, BLUE_T),
    ]
    xb = [300, 700]
    body += chip(xb[0], cyb, 360, 74, "STAGE 4", *stages_b[0][1:])
    body += chip(xb[1], cyb, 360, 74, "STAGE 5", *stages_b[1][1:])
    body.append(hline(666, cyb + 37, 694, BLUE, "b"))
    body.append(f'<rect x="1002" y="{yb + 130}" width="118" height="40" rx="8" '
                f'fill="#ffffff" stroke="{BLUE}" stroke-width="1.2" '
                f'stroke-dasharray="5 3"/>')
    body += text(1061, yb + 149, "fees must be clear", size=10, fill=BLUE)
    body += text(1061, yb + 165, "to pass / graduate", size=10, fill=BLUE)

    y = yb + 184
    body.append(vline(W / 2, y, y + 34, GRAY, "g"))

    # -- Band C: Stages 6-8 --------------------------------
    yc = y + 40
    body += band_rect(yc, 148, "STAGES 6–8  ·  DAILY ACADEMICS → EXAMS → RESULTS  ·  "
                      "WHO: FACULTY / STUDENT / HOD / PRINCIPAL", TEAL, TEAL_T)
    cyc = yc + 48
    stages_c = [
        (6, "Daily Academics", "Timetable · attendance · assignments · leave",
         TEAL, TEAL_T),
        (7, "Examinations", "Faculty enter → HOD verify → Principal approve",
         TEAL, TEAL_T),
        (8, "Results & Grade Cards", "Publish · print · analysis (PASS/FAIL)",
         TEAL, TEAL_T),
    ]
    for i, (n, t, s_, c, tint) in enumerate(stages_c):
        body += chip(xs[i], cyc, cw, 74, f"STAGE {n}", t, s_, c, tint)
    body.append(hline(xs[0] + cw + 6, cyc + 37, xs[1] - 6, TEAL, "t"))
    body.append(hline(xs[1] + cw + 6, cyc + 37, xs[2] - 6, TEAL, "t"))

    y = yc + 148
    body.append(vline(W / 2, y, y + 34, GRAY, "g"))

    # -- Band D: Stage 9 — Year-end promotion (decision) ---
    yd = y + 40
    band_d_h = 392
    body += band_rect(yd, band_d_h, "STAGE 9  ·  YEAR-END PROMOTIONS  ·  "
                      "PROCESS + APPROVE  ·  RULES: YEAR ENDED + FEES CLEAR",
                      AMBER, AMBER_T)
    # stage 9 chip (centered)
    c9x, c9y = 370, yd + 48
    body += chip(c9x, c9y, 420, 74, "STAGE 9", "Year-End Promotion",
                 "Load → choose proposed status → submit → approve",
                 AMBER, AMBER_T, title_size=14)
    # diamond (check)
    ddx, ddy = 400, yd + 196
    body += diamond(ddx, ddy, 220, 112,
                    ["YEAR ENDED?", "FEES CLEARED?", "(both required)"], AMBER)
    body.append(arrow(580, c9y + 74, 403, ddy - 53, AMBER, "a"))
    # NO side chip
    nwx, nwy = 700, ddy - 56
    body.append(f'<rect x="{nwx}" y="{nwy}" width="390" height="112" rx="9" '
                f'fill="{ROSE_T}" stroke="{ROSE}" stroke-width="1.6"/>')
    body += text(nwx + 195, nwy + 34, "BLOCKED — CANNOT PROMOTE", size=12.5,
                 weight="800", fill=ROSE)
    body += text(nwx + 195, nwy + 56, "Pending fees / year still running", size=11,
                 fill=SLATE)
    body += text(nwx + 195, nwy + 74, "Stays pending → retry after year end",
                 size=11, fill=SLATE)
    body.append(arrow(ddx + 110, ddy + 12, nwx - 6, nwy + 34, ROSE, "r"))
    body += text(ddx + 150, ddy + 4, "NO", size=11, weight="800", fill=ROSE)
    body += text(ddx + 12, ddy - 60, "YES", size=11, weight="800",
                 fill=AMBER, anchor="end")
    # fan-out to outcome chips
    hub = (ddx, ddy + 62)
    oy = yd + 300
    body.append(vline(hub[0], hub[1], oy - 16, AMBER, "a"))
    oc = ["Promoted", "ATKT (backlogs)", "Detained / Not Promoted"]
    osub = ["moves to next year", "promoted · failed subjects carried",
            "repeats the year"]
    ocol = [EMERALD, AMBER, SLATE]
    otint = [EMERALD_T, AMBER_T, SLATE_T]
    for i, (cx_, name) in enumerate([(60, oc[0]), (420, oc[1]), (780, oc[2])]):
        body += chip(cx_, oy, 320, 74, "OUTCOME", name, osub[i], ocol[i], otint[i])
        body.append(arrow(hub[0], oy - 14, cx_ + 160, oy - 4, AMBER, "a"))
    # repeat-year loop (top-right)
    lx = 1122
    body.append(f'<path d="M 1112,{oy + 16} H {lx} V {yc + 48 + 37} H 1114" '
                f'fill="none" stroke="{TEAL}" stroke-width="2" '
                f'stroke-dasharray="6 4" marker-end="url(#t)"/>')
    body += text(lx + 14, (oy + yc) / 2 + 6, "repeat year", size=10.5,
                 weight="700", fill=TEAL)

    y = yd + band_d_h
    body += text(584, y - 8, "advance each year — repeat Stages 6–9 until final year",
                 size=11, weight="600", fill=AMBER, anchor="start")
    body.append(vline(W / 2, y, y + 34, GRAY, "g"))

    # -- Band E: Stage 10 — Graduation (decision) ----------
    ye = y + 40
    band_e_h = 420
    body += band_rect(ye, band_e_h, "STAGE 10  ·  GRADUATION  ·  FINAL YEAR ONLY — "
                      "NO UPCOMING YEAR NEEDED", EMERALD, EMERALD_T)
    c10y = ye + 48
    body += chip(370, c10y, 420, 74, "STAGE 10", "Graduation",
                 "Final year completed → status Passed · record Completed",
                 EMERALD, EMERALD_T, title_size=14)
    edx, edy = 400, ye + 196
    body += diamond(edx, edy, 230, 118,
                    ["FINAL YEAR?", "ALL YEARS' DUES", "CLEARED?"], EMERALD)
    body.append(arrow(580, c10y + 74, 420, edy - 58, EMERALD, "e"))
    # YES (passed) chip
    py = edy - 64
    body.append(f'<rect x="690" y="{py}" width="410" height="132" rx="9" '
                f'fill="{EMERALD_T}" stroke="{EMERALD}" stroke-width="2"/>')
    body += text(895, py + 34, "PASSED — GRADUATED", size=14, weight="800",
                 fill=EMERALD)
    body += text(895, py + 58, "Status Passed · record Completed", size=11.5,
                 fill="#0f172a")
    body += text(895, py + 76, "read-only · fees cleared", size=11.5, fill=SLATE)
    # NO chip
    ny = edy + 38
    body.append(f'<rect x="690" y="{ny}" width="410" height="132" rx="9" '
                f'fill="{ROSE_T}" stroke="{ROSE}" stroke-width="1.6"/>')
    body += text(895, ny + 34, "BLOCKED — DUES OUTSTANDING", size=13, weight="800",
                 fill=ROSE)
    body += text(895, ny + 58, "Hard block across all years", size=11.5,
                 fill="#0f172a")
    body += text(895, ny + 76, "Urgent alerts to student (also WhatsApp)",
                 size=11, fill=SLATE)
    # arrows diamond -> chips
    body.append(arrow(edx + 115, edy - 20, 690 - 6, py + 30, EMERALD, "e"))
    body.append(arrow(edx + 115, edy + 12, 690 - 6, ny + 30, ROSE, "r"))
    body += text(edx + 150, edy - 28, "YES", size=11, weight="800", fill=EMERALD)
    body += text(edx + 158, edy + 16, "NO", size=11, weight="800", fill=ROSE)

    y = ye + band_e_h
    body.append(vline(W / 2, y, y + 34, GRAY, "g"))

    # -- Footer: status pipeline ----------------------------
    fy = y + 40
    body.append(f'<rect x="40" y="{fy}" width="{W - 80}" height="118" rx="16" '
                f'fill="{SLATE_T}" stroke="#cbd5e1" stroke-width="1.3"/>')
    body += text(W / 2, fy + 26, "STATUS PIPELINE", size=12, weight="800",
                 fill="#334155", spacing="1")
    seq = ["Applied", "Enrolled", "Year 1", "Year 2", "…", "Passed"]
    sx = 300
    for i, name in enumerate(seq):
        body.append(f'<rect x="{sx}" y="{fy + 40}" width="120" height="36" rx="8" '
                    f'fill="#ffffff" stroke="#94a3b8" stroke-width="1.4"/>')
        body += text(sx + 60, fy + 63, name, size=11.5, weight="700",
                     fill="#0f172a")
        if i < len(seq) - 1:
            body.append(hline(sx + 122, fy + 58, sx + 138, GRAY, "g"))
        sx += 160
    body.append(f'<rect x="1080" y="{fy + 40}" width="80" height="36" rx="8" '
                f'fill="{ROSE_T}" stroke="{ROSE}" stroke-width="1.4"/>')
    body += text(1120, fy + 63, "ATKT*", size=11, weight="700", fill=ROSE)
    body += text(W / 2, fy + 96, "*ATKT = promoted with backlogs (stored as passed).  "
                 "Initial student login = email + DOB (DDMMYYYY).  "
                 "Student ID format e.g. PCM270001.", size=11, fill="#64748b")

    height = int(fy + 122)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
           f'viewBox="0 0 {W} {height}">' + defs +
           "".join(body).replace("HEIGHT", str(height)) + "</svg>")
    return svg, height


def svg_to_raster(svg_path, png_path, jpg_path, svg_height, dpi_scale=2):
    from weasyprint import HTML
    import fitz

    page_html = (
        f'<!DOCTYPE html><html><head><meta charset="utf-8">'
        f'<style>@page {{ size: {W}px {svg_height}px; margin: 0; }} '
        f'html, body {{ margin: 0; padding: 0; }} '
        f'img {{ display: block; width: {W}px; }}</style></head>'
        f'<body><img src="{os.path.basename(svg_path)}"></body></html>'
    )
    HTML(string=page_html, base_url=os.path.dirname(svg_path)).write_pdf(TMP_PDF)
    doc = fitz.open(TMP_PDF)
    pix = doc[0].get_pixmap(dpi=96 * dpi_scale, alpha=False)
    pix.save(png_path)
    pix.save(jpg_path, jpg_quality=92)
    doc.close()
    os.remove(TMP_PDF)


def main():
    svg, height = build_svg()
    with open(OUT_SVG, "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"OK  {OUT_SVG}  ({os.path.getsize(OUT_SVG):,} bytes, {height}px tall)")
    try:
        svg_to_raster(OUT_SVG, OUT_PNG, OUT_JPG, height)
        print(f"OK  {OUT_PNG}  ({os.path.getsize(OUT_PNG):,} bytes)")
        print(f"OK  {OUT_JPG}  ({os.path.getsize(OUT_JPG):,} bytes)")
        from PIL import Image
        im = Image.open(OUT_JPG).convert("RGB").resize((960, 1088), Image.LANCZOS)
        im.save(OUT_JPG_960, "JPEG", quality=92, optimize=True)
        print(f"OK  {OUT_JPG_960}  ({os.path.getsize(OUT_JPG_960):,} bytes)")
    except Exception as exc:  # noqa: BLE001
        print(f"WARN raster render failed ({exc}); SVG is still available.")


if __name__ == "__main__":
    main()