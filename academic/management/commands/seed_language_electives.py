from django.core.management.base import BaseCommand
from academic.models import CourseSubject

LANGUAGE_NAMES = ['Kannada', 'Hindi', 'Sanskrit']


class Command(BaseCommand):
    help = 'Mark Kannada, Hindi and Sanskrit CourseSubjects as optional language electives'

    def handle(self, *args, **kwargs):
        updated = 0
        skipped = 0
        for name in LANGUAGE_NAMES:
            subjects = CourseSubject.objects.filter(
                subject__name__icontains=name,
                is_elective=False
            )
            for subject in subjects:
                subject.is_elective = True
                subject.save()
                updated += 1
                self.stdout.write(f"  Marked {subject} as elective")
            if not subjects.exists():
                self.stdout.write(self.style.WARNING(f"  No CourseSubject found for '{name}'. Create it under course-subjects first."))
            skipped += CourseSubject.objects.filter(
                subject__name__icontains=name,
                is_elective=True
            ).count()
        self.stdout.write(self.style.SUCCESS(f"Language electives: {updated} updated, {skipped} already marked."))
