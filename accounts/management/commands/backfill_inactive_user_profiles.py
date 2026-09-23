from django.core.management.base import BaseCommand

from accounts.models import CustomUser
from hr.models import Employee
from student.models import Student


class Command(BaseCommand):
    help = (
        "Mirror existing CustomUser.is_active onto Student/Employee profiles "
        "so users deactivated before the auto-sync signal also stop "
        "appearing in lists."
    )

    def handle(self, *args, **options):
        students = 0
        employees = 0
        for user in CustomUser.objects.filter(is_active=False).iterator():
            students += Student.objects.filter(user_id=user.pk, is_active=True).update(is_active=False)
            employees += Employee.objects.filter(user_id=user.pk, status="active").update(
                status="inactive", is_active=False
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"Synced {students} student profile(s) and {employees} employee profile(s)."
            )
        )