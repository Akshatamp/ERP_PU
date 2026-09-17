"""Verify the user's account (ak@gmail.com, Student pk 57) through the
exact views the app's Attendance / Assignments / Fees / My-subjects /
Leaves pages call, with the same institution context the JWT auth sets.
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.test import RequestFactory
from rest_framework.test import force_authenticate

from accounts.models import CustomUser
from assignment.views import StudentAssignmentView
from attendance.views import StudentAttendanceSummaryView
from enrollment.views import ElectiveSelectionListCreateView
from fees.views import StudentFeeSummaryView
from hr.models import Employee
from institution.models import set_allow_all, set_current_institution
import student.views as sviews

u = CustomUser.objects.get(username="ak@gmail.com")
sp = u.student_profile
if u.institution_id:
    set_current_institution(u.institution)
elif sp.institution_id:
    set_current_institution(sp.institution)
else:
    set_allow_all(True)

rf = RequestFactory()


def call(view_cls, path, name):
    req = rf.get(path)
    force_authenticate(req, user=u)
    try:
        resp = view_cls.as_view()(req)
        data = getattr(resp, "data", None)
        brief = str(data)[:90] if resp.status_code >= 300 else "OK"
        print(f"{resp.status_code}  {name:<28} {brief}")
    except Exception as e:
        print(f"EXC  {name:<28} {type(e).__name__}: {e}")


call(StudentAttendanceSummaryView, "/api/attendance/student-summary/", "attendance summary")
call(StudentAssignmentView, "/api/assignment/my-assignments/", "my-assignments")
call(StudentFeeSummaryView, "/api/fees/fee-payments/student-summary/", "fees summary")
call(sviews.MySubjectsListView, "/api/student/my-subjects/", "my-subjects")
call(ElectiveSelectionListCreateView, "/api/enrollment/elective-selections/", "elective selections")

# student leaves view lives elsewhere — locate by name
from django.urls import resolve  # noqa: E402

import importlib  # noqa: E402

leave_ok = False
for mod_name in ("student.views", "student.leaves_views"):
    mod = importlib.import_module(mod_name)
    cls = getattr(mod, "StudentLeaveListCreateView", None)
    if cls:
        call(cls, "/api/student/leaves/", "student leaves")
        leave_ok = True
        break
if not leave_ok:
    print("     (leaves view class not located — skip)")
