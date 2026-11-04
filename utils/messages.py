"""Builders for WhatsApp/email notification message bodies.

Pure functions: no Django model imports, no I/O. Each returns plain text so
the same wording can back the in-app notification, the WhatsApp fan-out and
the email renderer (which gets the message via the Notification row).
"""


def inr(amount):
    """Format a decimal amount as Indian rupee text, e.g. ₹25,000."""
    try:
        num = int(round(float(amount)))
    except (TypeError, ValueError):
        return f"₹{amount}"
    s = str(abs(num))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        return f"₹{','.join(groups)},{tail}"
    return f"₹{s}"


def fee_pending_message(student_name, line_items, total_remaining, truncated=False):
    """Occasion 1: pending fees with the total outstanding amount.

    ``line_items`` is a list of ``(label, remaining_balance)`` pairs, already
    ordered and capped by the caller; ``truncated`` flags that more open
    items exist than were listed.
    """
    rows = "\n".join(f"- {label}: {inr(amount)}" for label, amount in line_items)
    name = student_name or "Student"
    more = "\n(and more)" if truncated else ""
    return (
        f"{name}, you have pending fees:\n"
        f"{rows}{more}\n"
        f"Total outstanding: {inr(total_remaining)}\n"
        "Please clear your dues at the earliest."
    )


def timetable_text(section_label, entries, url=None):
    """Occasion 2: day-wise timetable rendered as plain text.

    ``entries`` is a list of dicts with keys: ``day``, ``start_time``,
    ``end_time``, ``subject``, ``faculty``, ``room``. Days are always listed
    Monday to Friday (weekend days appear only when they carry entries) and
    slots inside a day are sorted by start time.

    When ``url`` is given the body ends with a portal link so the recipient
    can open the full timetable.
    """
    if not entries:
        return f"Timetable for {section_label} has not been published yet."

    day_order = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
    by_day = {}
    unknown_order = []
    for entry in entries:
        day = entry.get("day") or ""
        key = day.strip().upper()
        if not key:
            key = "OTHER"
        if key not in by_day:
            by_day[key] = []
            if key not in day_order:
                unknown_order.append(key)
        by_day[key].append(entry)

    ordered_days = [d for d in day_order if d in by_day] + unknown_order

    lines = [f"Timetable: {section_label}", ""]
    for day in ordered_days:
        lines.append(day.title())
        slots = sorted(
            by_day[day],
            key=lambda e: (str(e.get("start_time") or ""), str(e.get("end_time") or "")),
        )
        for entry in slots:
            time_range = f"{entry.get('start_time') or '?'} - {entry.get('end_time') or '?'}"
            line = f"  {time_range}  {entry.get('subject') or 'Session'}"
            who = []
            if entry.get("faculty"):
                who.append(str(entry["faculty"]))
            if entry.get("room"):
                who.append(str(entry["room"]))
            if who:
                line += f" — {', '.join(who)}"
            lines.append(line)
        lines.append("")
    if url:
        lines.append(f"View full timetable: {url}")
        lines.append("")
    lines.append("Venue and timings are subject to change.")
    return "\n".join(lines)


def exam_schedule_message(subject_name, exam_type_name, exam_date, start_time,
                          end_time=None, venue=None, section_label=None):
    """Occasion 3: exam schedule with date, time window, venue and section."""
    lines = [
        f"Exam Schedule: {subject_name}",
        f"Exam type: {exam_type_name}" if exam_type_name else None,
        f"Date: {exam_date}",
    ]
    if start_time and end_time:
        lines.append(f"Time: {start_time} - {end_time}")
    elif start_time:
        lines.append(f"Time: {start_time}")
    if venue:
        lines.append(f"Venue: {venue}")
    if section_label:
        lines.append(f"Section: {section_label}")
    lines.append("All the best! Check the portal for updates.")
    return "\n".join(line for line in lines if line)


def attendance_month_message(student_name, month_name, year, stats):
    """Occasion 4: monthly attendance percentage report.

    ``stats`` needs ``percentage`` plus the counts (total_classes, present,
    absent, leave); counts are omitted from the text when unavailable.
    """
    name = student_name or "Student"
    try:
        percentage = round(float(stats.get("percentage") or 0), 2)
    except (TypeError, ValueError):
        percentage = 0.0
    lines = [
        f"{name}, your attendance for {month_name} {year}:",
        f"Attendance: {percentage}%",
    ]
    total = stats.get("total_classes")
    present = stats.get("present")
    if total and present is not None:
        lines.append(f"Classes held: {total}, Attended: {present}")
    counts = []
    if stats.get("absent") is not None:
        counts.append(f"Absent: {stats['absent']}")
    if stats.get("leave") is not None:
        counts.append(f"Leave: {stats['leave']}")
    if counts:
        lines.append(", ".join(counts))
    lines.append("Maintain at least 75% attendance to be eligible for exams.")
    return "\n".join(lines)


def attendance_absent_message(student_name, subject_label, attendance_date,
                              status_label='absent'):
    """Occasion 3 (attendance): a teacher-triggered absent/late alert."""
    name = student_name or "Student"
    return (
        f"{name}, you were marked {status_label} for {subject_label} on "
        f"{attendance_date}.\n"
        "If this is incorrect, please contact your faculty."
    )


def attendance_defaulter_message(student_name, percentage, threshold,
                                 subject_label=None, section_label=None):
    """Occasion 4 (attendance): low attendance / defaulter alert."""
    name = student_name or "Student"
    try:
        percentage = round(float(percentage), 2)
    except (TypeError, ValueError):
        percentage = 0.0
    try:
        threshold = round(float(threshold), 2)
    except (TypeError, ValueError):
        threshold = 75.0
    scope = f" in {subject_label}" if subject_label else ""
    lines = [
        f"{name}, your attendance{scope} is {percentage}%.",
        f"This is below the required {threshold}% threshold.",
    ]
    if section_label:
        lines.append(f"Section: {section_label}")
    lines.append(
        "Please meet your faculty to improve your attendance and stay "
        "eligible for exams."
    )
    return "\n".join(lines)


def exam_marks_message(student_name, subject_name, exam_type_name, marks_obtained,
                       max_marks=None, status=None, is_absent=False):
    """Occasion 5: per-student verified/approved marks."""
    name = student_name or "Student"
    heading = f"{name}, your marks for {subject_name}"
    if exam_type_name:
        heading += f" ({exam_type_name})"
    heading += " have been published."

    if is_absent:
        detail = "Result: Absent"
    elif marks_obtained is not None:
        detail = f"Marks: {marks_obtained}"
        if max_marks:
            try:
                percent = round(float(marks_obtained) / float(max_marks) * 100, 1)
                detail += f"/{max_marks} ({percent}%)"
            except (TypeError, ValueError, ZeroDivisionError):
                detail += f"/{max_marks}"
    else:
        detail = "Marks: Not scored"

    lines = [heading, detail]
    if status:
        lines.append(f"Status: {status}")
    lines.append('Check "My Marks" in the portal for details.')
    return "\n".join(lines)
