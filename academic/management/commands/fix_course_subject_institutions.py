from django.core.management.base import BaseCommand
from academic.models import CourseSubject

class Command(BaseCommand):
    help = 'Fix course subject institution mismatches where course_year.institution != course_subject.institution'

    def handle(self, *args, **kwargs):
        # Find all mismatched course subjects
        mismatched = CourseSubject.objects.select_related('course_year').filter(
            institution_id__course_year__institution_id
        ).exclude(institution_id__course_year__institution_id)

        if not mismatched.exists():
            self.stdout.write(self.style.SUCCESS('No institution mismatches found.'))
            return

        self.stdout.write(f'Found {mismatched.count()} mismatched course subjects:')
        for cs in mismatched:
            self.stdout.write(
                f'  - {cs.subject.code} (ID {cs.id}): '
                f'Current Inst {cs.institution_id}, '
                f'Should be Inst {cs.course_year.institution_id}'
            )

        # Ask for confirmation
        confirm = input('\nDo you want to fix these mismatches? (yes/no): ')
        if confirm.lower() != 'yes':
            self.stdout.write(self.style.WARNING('Aborted.'))
            return

        # Fix by setting institution to match course_year
        count = 0
        for cs in mismatched:
            old_inst = cs.institution_id
            cs.institution_id = cs.course_year.institution_id
            cs.save()
            count += 1
            self.stdout.write(
                f'  Fixed {cs.subject.code}: {old_inst} -> {cs.institution_id}'
            )

        self.stdout.write(
            self.style.SUCCESS(f'\nSuccessfully fixed {count} course subjects.')
        )
