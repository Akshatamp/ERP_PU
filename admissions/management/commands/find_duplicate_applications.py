from django.core.management.base import BaseCommand
from admissions.models import AdmissionApplication
from student.models import Student


class Command(BaseCommand):
    help = 'Find and report duplicate admission applications (same person in same cycle)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--enrolled-only',
            action='store_true',
            help='Only show enrolled duplicates',
        )
        parser.add_argument(
            '--fix',
            action='store_true',
            help='Prompt to cancel extra enrolled applications (keep the first one)',
        )

    def handle(self, *args, **options):
        enrolled_only = options.get('enrolled_only', False)
        fix_mode = options.get('fix', False)

        # Find all admission cycles
        from admissions.models import AdmissionCycle
        cycles = AdmissionCycle.objects.all()

        self.stdout.write(self.style.WARNING("Scanning for duplicate applications..."))
        self.stdout.write("")

        total_duplicates = 0
        total_to_cancel = 0

        for cycle in cycles:
            # Get all applications in this cycle, excluding rejected/cancelled
            applications = AdmissionApplication.objects.filter(
                admission_cycle=cycle
            ).exclude(
                status__in=['rejected', 'cancelled']
            ).select_related('student')

            # Group by person (email + phone + DOB)
            person_groups = {}
            for app in applications:
                key = (app.email.lower(), app.phone, str(app.date_of_birth))
                if key not in person_groups:
                    person_groups[key] = []
                person_groups[key].append(app)

            # Find groups with more than 1 application
            duplicates = {k: v for k, v in person_groups.items() if len(v) > 1}

            if not duplicates:
                continue

            self.stdout.write(self.style.ERROR(f"\nCycle: {cycle.name}"))
            self.stdout.write(f"Program: {cycle.program.name}")
            self.stdout.write("-" * 80)

            for (email, phone, dob), apps in duplicates.items():
                # Filter by status if --enrolled-only is specified
                if enrolled_only:
                    enrolled_apps = [a for a in apps if a.status == 'enrolled']
                    if not enrolled_apps:
                        continue
                    apps_to_show = enrolled_apps
                else:
                    apps_to_show = apps

                total_duplicates += len(apps_to_show)

                self.stdout.write(f"\nPerson: {apps[0].get_full_name()}")
                self.stdout.write(f"Email: {email}")
                self.stdout.write(f"Phone: {phone}")
                self.stdout.write(f"DOB: {dob}")
                self.stdout.write(f"Total applications: {len(apps)}")
                self.stdout.write("-" * 40)

                for app in apps_to_show:
                    student_info = f"Student: {app.student.student_id}" if app.student else "Student: None"
                    self.stdout.write(
                        f"  • {app.application_number} - Status: {app.status.upper()} - {student_info}"
                    )

                # Check for enrolled duplicates
                enrolled_apps = [a for a in apps if a.status == 'enrolled']
                if len(enrolled_apps) > 1:
                    self.stdout.write(self.style.ERROR(f"  ⚠️  MULTIPLE ENROLLED APPLICATIONS ({len(enrolled_apps)})"))

                    if fix_mode:
                        # Keep the first enrolled application, cancel the rest
                        keep_app = enrolled_apps[0]
                        cancel_apps = enrolled_apps[1:]

                        self.stdout.write(f"\n  Keeping: {keep_app.application_number}")
                        for cancel_app in cancel_apps:
                            self.stdout.write(f"  Cancelling: {cancel_app.application_number}")
                            cancel_app.status = 'cancelled'
                            cancel_app.remarks = f"[AUTO-CANCELLED] Duplicate of {keep_app.application_number}"
                            cancel_app.save()
                            total_to_cancel += 1

                        self.stdout.write(self.style.SUCCESS(f"  ✓ Cancelled {len(cancel_apps)} duplicate(s)"))

        self.stdout.write("")
        self.stdout.write("=" * 80)
        self.stdout.write(f"Total duplicate applications found: {total_duplicates}")

        if fix_mode:
            self.stdout.write(f"Total applications cancelled: {total_to_cancel}")
            self.stdout.write(self.style.SUCCESS("Fix completed successfully"))
        else:
            self.stdout.write("\nTo automatically cancel extra enrolled applications, run:")
            self.stdout.write("  python manage.py find_duplicate_applications --enrolled-only --fix")
