"""Audit every student account through the exact code paths the app's
Fees page (StudentFeeSummaryView) and My Subjects page
(get_registered_subjects) execute — find who errors / gets empty lists.
"""
import os
import sys
import traceback

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.test import RequestFactory
from rest_framework.test import force_authenticate

from accounts.models import CustomUser
from fees.views import StudentFeeSummaryView
from institution.models import set_allow_all, set_current_institution
from student.models import Student
from student.services import get_registered_subjects

rf = RequestFactory()

print(f"{'user':<24}{'stud_pk':<9}{'sect':<7}{'yr':<6}{'subjects':<10}{'fees'}")
fail_subj = []
fail_fees = []
empty_subj = []

for user in CustomUser.objects.filter(role__name="student").order_by("id"):
    profile = getattr(user, "student_profile", None)
    if profile is not None:
        # Replicate InstitutionAwareJWTAuthentication exactly.
        if user.institution_id:
            set_current_institution(user.institution)
        elif profile.institution_id:
            set_current_institution(profile.institution)
        else:
            set_allow_all(True)
    if profile is None:
        print(f"{user.username:<24}{'-':<9}NO PROFILE")
        continue

    # --- my subjects ---
    try:
        rows = get_registered_subjects(profile)
        subj = len(rows)
        if subj == 0:
            empty_subj.append(user.username)
    except Exception:
        subj = "ERR"
        fail_subj.append((user.username, traceback.format_exc(limit=3)))

    # --- fees summary (call the view like the app does) ---
    req = rf.get("/api/fees/fee-payments/student-summary/")
    force_authenticate(req, user=user)
    try:
        resp = StudentFeeSummaryView.as_view()(req)
        fees = f"{resp.status_code}"
        if resp.status_code >= 400:
            fail_fees.append((user.username, resp.status_code, str(resp.data)[:160]))
    except Exception:
        fees = "500"
        fail_fees.append((user.username, "EXC", traceback.format_exc(limit=4)))

    sect = profile.current_section_id
    yr = profile.current_year_id
    print(f"{user.username:<24}{profile.pk:<9}{str(sect):<7}{str(yr):<6}{str(subj):<10}{fees}")

print("\n--- EMPTY my-subjects accounts ---")
for u in empty_subj:
    print(" ", u)
print("--- my-subjects ERRORS ---")
for u, tb in fail_subj:
    print(f"  {u}:\n{tb}")
print("--- FEES ERRORS ---")
for u, code, info in fail_fees:
    print(f"  {u} [{code}]: {info}")
