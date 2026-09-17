import os
import sys
import traceback

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from student.models import Student

print(f"total students: {Student.objects.count()}", flush=True)
try:
    for s in Student.objects.all().order_by("pk"):
        try:
            uname = s.user.username if s.user else "NONE"
        except Exception:
            uname = "UNLINKED"
        print(
            f"pk={s.pk:<4} reg={s.student_id:<12} "
            f"user={uname:<22} inst={s.institution_id} "
            f"sect={s.current_section_id} yr={s.current_year_id}",
            flush=True,
        )
except Exception:
    traceback.print_exc(file=sys.stderr)
    sys.exit(1)
