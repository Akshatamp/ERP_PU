from django.core.management.base import BaseCommand
from django.db import transaction

from institution.models import clear_institution, set_allow_all
from student.models import Student


class Command(BaseCommand):
    help = (
        'Backfill CustomUser.institution for student accounts from their linked '
        'Student profile. Accounts with a missing or mismatched institution are '
        'hidden from institution-scoped lists such as User Management.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))

        # Students are institution-scoped; allow this command to see every one.
        set_allow_all(True)
        fixed = 0
        skipped = 0
        missing_user = 0
        try:
            students = (
                Student.objects.select_related('user', 'institution')
                .order_by('student_id')
            )

            for student in students:
                user = student.user
                if user is None:
                    missing_user += 1
                    self.stdout.write(
                        self.style.WARNING(
                            f'  Skipping {student.student_id} (no linked user account)'
                        )
                    )
                    continue

                if user.institution_id == student.institution_id:
                    skipped += 1
                    continue

                self.stdout.write(
                    f'  {student.student_id}: user {user.email} '
                    f'institution {user.institution_id} -> {student.institution_id}'
                )

                if not dry_run:
                    with transaction.atomic():
                        user.institution_id = student.institution_id
                        user.save(update_fields=['institution'])
                fixed += 1
        finally:
            clear_institution()

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f'\nDry run complete. Would fix {fixed} account(s); '
                    f'{skipped} already correct, {missing_user} missing a user.'
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f'\nComplete! Fixed {fixed} account(s); '
                    f'{skipped} already correct, {missing_user} missing a user.'
                )
            )
