from django.core.management.base import BaseCommand
from django.db import transaction

from examination.models import (
    ExamSchedule, HallTicket, SeatingArrangement,
    InvigilatorAssignment, MarksEntry
)
from result.models import Result, GradeCard


class Command(BaseCommand):
    help = 'Clear all examination related data (schedules, hall tickets, marks, grade cards, seating)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Skip confirmation prompt',
        )

    def handle(self, *args, **options):
        force = options.get('force', False)

        # Display current counts
        self.stdout.write(self.style.WARNING('Current data counts:'))
        self.stdout.write(f'  - ExamSchedule: {ExamSchedule.objects.count()}')
        self.stdout.write(f'  - HallTicket: {HallTicket.objects.count()}')
        self.stdout.write(f'  - SeatingArrangement: {SeatingArrangement.objects.count()}')
        self.stdout.write(f'  - InvigilatorAssignment: {InvigilatorAssignment.objects.count()}')
        self.stdout.write(f'  - MarksEntry: {MarksEntry.objects.count()}')
        self.stdout.write(f'  - Result: {Result.objects.count()}')
        self.stdout.write(f'  - GradeCard: {GradeCard.objects.count()}')

        if not force:
            self.stdout.write(self.style.WARNING('\n⚠️  This will DELETE ALL the above data!'))
            confirm = input('Type "yes" to confirm deletion: ')
            if confirm.lower() != 'yes':
                self.stdout.write(self.style.ERROR('Operation cancelled.'))
                return

        with transaction.atomic():
            # Delete in correct order to respect foreign key constraints
            # SeatingArrangement has CASCADE to ExamSchedule and HallTicket
            # InvigilatorAssignment has CASCADE to ExamSchedule

            deleted = {}

            # GradeCard - no dependencies on exam models
            deleted['GradeCard'] = GradeCard.objects.all().delete()[0]

            # Result - has PROTECT on exam_schedule
            deleted['Result'] = Result.objects.all().delete()[0]

            # MarksEntry - has PROTECT on exam_schedule
            deleted['MarksEntry'] = MarksEntry.objects.all().delete()[0]

            # HallTicket - has PROTECT on exam_schedule
            deleted['HallTicket'] = HallTicket.objects.all().delete()[0]

            # SeatingArrangement - will be CASCADE deleted with ExamSchedule
            # But we can delete explicitly for clarity
            deleted['SeatingArrangement'] = SeatingArrangement.objects.all().delete()[0]

            # InvigilatorAssignment - will be CASCADE deleted with ExamSchedule
            deleted['InvigilatorAssignment'] = InvigilatorAssignment.objects.all().delete()[0]

            # ExamSchedule - delete last
            deleted['ExamSchedule'] = ExamSchedule.objects.all().delete()[0]

            self.stdout.write(self.style.SUCCESS('\nData cleared successfully!'))
            for model, count in deleted.items():
                self.stdout.write(f'  - Deleted {count} {model} records')
