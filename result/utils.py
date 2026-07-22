GRADE_SCALE = [
    ('O', 'Outstanding', 90, 100),
    ('A+', 'Excellent', 80, 89),
    ('A', 'Very Good', 70, 79),
    ('B+', 'Good', 60, 69),
    ('B', 'Above Average', 55, 59),
    ('C', 'Average', 50, 54),
    ('P', 'Pass', 40, 49),
    ('F', 'Fail', 0, 39),
    ('AB', 'Absent', 0, 0),
]

def calculate_grade(total_marks, max_marks=100):
    """Return (grade, percentage) based on marks"""
    if max_marks == 0:
        return ('AB', 0)
    percentage = (total_marks / max_marks) * 100
    for grade, name, min_pct, max_pct in GRADE_SCALE:
        if grade == 'AB':
            continue
        if min_pct <= percentage <= max_pct:
            return (grade, round(percentage, 2))
    return ('F', 0)

def calculate_percentage(total_marks, max_marks):
    """Calculate percentage from total and max marks"""
    if max_marks == 0:
        return 0
    return round(float(total_marks) / float(max_marks) * 100, 2)

def calculate_overall_grade(results):
    """Calculate overall grade from a list of Result objects"""
    if not results:
        return 'F'
    total_marks = sum(float(r.total_marks or 0) for r in results)
    max_marks = sum(float(r.max_marks or 100) for r in results)
    grade, percentage = calculate_grade(total_marks, max_marks)
    return grade
