from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import date, timedelta
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear,
    Section, SubjectMaster, CourseSubject
)


class Command(BaseCommand):
    help = 'Seed PUC academic data'

    def handle(self, *args, **options):
        self.stdout.write('Seeding PUC academic data...')

        try:
            super_admin = CustomUser.objects.get(email='admin@collegeerp.com')
        except CustomUser.DoesNotExist:
            self.stdout.write(self.style.ERROR('Super admin not found. Please run seed_superadmin first.'))
            return

        # Academic Years
        self.stdout.write('Creating Academic Years...')
        ay_2025_2026, created = AcademicYear.objects.get_or_create(
            year='2025-2026',
            defaults={
                'start_date': date(2025, 6, 1),
                'end_date': date(2026, 5, 31),
                'is_current': True,
                'status': 'active',
                'created_by': super_admin
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f'  Created: {ay_2025_2026.year}'))

        # Streams (Departments)
        self.stdout.write('Creating Streams...')
        streams_data = [
            {
                'code': 'SCI',
                'name': 'Science',
                'short_name': 'SCI',
                'description': 'Science Stream',
                'created_by': super_admin
            },
            {
                'code': 'COM',
                'name': 'Commerce',
                'short_name': 'COM',
                'description': 'Commerce Stream',
                'created_by': super_admin
            }
        ]

        stream_map = {}
        for s_data in streams_data:
            stream, created = Department.objects.get_or_create(
                code=s_data['code'],
                defaults=s_data
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'  Created: {stream.code} - {stream.name}'))
            stream_map[stream.code] = stream

        # Programs / Subject Combinations
        self.stdout.write('Creating Subject Combinations...')
        programs_data = [
            {
                'department': stream_map['SCI'],
                'code': 'PCMB',
                'name': 'Physics, Chemistry, Mathematics, Biology',
                'short_name': 'PCMB',
                'created_by': super_admin
            },
            {
                'department': stream_map['SCI'],
                'code': 'PCMC',
                'name': 'Physics, Chemistry, Mathematics, Computer Science',
                'short_name': 'PCMC',
                'created_by': super_admin
            },
            {
                'department': stream_map['COM'],
                'code': 'EBAC',
                'name': 'Economics, Business Studies, Accountancy, Computer Science',
                'short_name': 'EBAC',
                'created_by': super_admin
            },
            {
                'department': stream_map['COM'],
                'code': 'EBBM',
                'name': 'Economics, Business Studies, Accountancy, Business Mathematics',
                'short_name': 'EBBM',
                'created_by': super_admin
            }
        ]

        program_map = {}
        for p_data in programs_data:
            prog, created = Program.objects.get_or_create(
                code=p_data['code'],
                department=p_data['department'],
                defaults=p_data
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'  Created: {prog.code} - {prog.name}'))
            program_map[prog.code] = prog

        # Subject Masters
        self.stdout.write('Creating Subject Masters...')
        subjects_data = [
            {'code': 'PHY_T', 'name': 'Physics', 'short_name': 'Physics', 'subject_type': 'theory'},
            {'code': 'PHY_P', 'name': 'Physics Practical', 'short_name': 'Phy Lab', 'subject_type': 'practical'},
            {'code': 'CHM_T', 'name': 'Chemistry', 'short_name': 'Chemistry', 'subject_type': 'theory'},
            {'code': 'CHM_P', 'name': 'Chemistry Practical', 'short_name': 'Chem Lab', 'subject_type': 'practical'},
            {'code': 'MAT_T', 'name': 'Mathematics', 'short_name': 'Mathematics', 'subject_type': 'theory'},
            {'code': 'BIO_T', 'name': 'Biology', 'short_name': 'Biology', 'subject_type': 'theory'},
            {'code': 'BIO_P', 'name': 'Biology Practical', 'short_name': 'Bio Lab', 'subject_type': 'practical'},
            {'code': 'CS_T', 'name': 'Computer Science', 'short_name': 'Comp Sci', 'subject_type': 'theory'},
            {'code': 'CS_P', 'name': 'Computer Science Practical', 'short_name': 'CS Lab', 'subject_type': 'practical'},
            {'code': 'ECO_T', 'name': 'Economics', 'short_name': 'Economics', 'subject_type': 'theory'},
            {'code': 'BST_T', 'name': 'Business Studies', 'short_name': 'Bus Studies', 'subject_type': 'theory'},
            {'code': 'ACC_T', 'name': 'Accountancy', 'short_name': 'Accountancy', 'subject_type': 'theory'},
            {'code': 'BMT_T', 'name': 'Business Mathematics', 'short_name': 'Bus Maths', 'subject_type': 'theory'},
        ]

        subject_map = {}
        for subj_data in subjects_data:
            subj, created = SubjectMaster.objects.get_or_create(
                code=subj_data['code'],
                defaults=subj_data
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'  Created: {subj.code} - {subj.name}'))
            subject_map[subj.code] = subj

        # Subjects per combination
        combo_subjects = {
            'PCMB': ['PHY_T', 'PHY_P', 'CHM_T', 'CHM_P', 'MAT_T', 'BIO_T', 'BIO_P'],
            'PCMC': ['PHY_T', 'PHY_P', 'CHM_T', 'CHM_P', 'MAT_T', 'CS_T', 'CS_P'],
            'EBAC': ['ECO_T', 'BST_T', 'ACC_T', 'CS_T', 'CS_P'],
            'EBBM': ['ECO_T', 'BST_T', 'ACC_T', 'BMT_T'],
        }

        # Course Years and Course Subjects for each program
        for prog_code, prog in program_map.items():
            self.stdout.write(f'Creating Course Years for {prog_code}...')
            subject_codes = combo_subjects[prog_code]

            for year_num, year_label in [(1, 'Year I'), (2, 'Year II')]:
                cy, created = CourseYear.objects.get_or_create(
                    program=prog,
                    year_number=year_num,
                    defaults={
                        'name': year_label,
                        'academic_year': ay_2025_2026,
                        'is_current': (year_num == 1),
                        'start_date': date(2025, 6, 1) if year_num == 1 else date(2026, 1, 1),
                        'end_date': date(2025, 12, 31) if year_num == 1 else date(2026, 5, 31),
                        'status': 'active' if year_num == 1 else 'upcoming'
                    }
                )
                if created:
                    self.stdout.write(self.style.SUCCESS(f'  Created: {prog.code} - {cy.name}'))

                # Sections
                for section_name in ['A', 'B']:
                    sec, created = Section.objects.get_or_create(
                        course_year=cy,
                        name=section_name,
                        defaults={'capacity': 60}
                    )
                    if created:
                        self.stdout.write(self.style.SUCCESS(f'    Section {section_name}'))

                # Course Subjects
                for subj_code in subject_codes:
                    subj = subject_map[subj_code]
                    is_prac = subj.subject_type == 'practical'
                    cs, created = CourseSubject.objects.get_or_create(
                        course_year=cy,
                        subject=subj,
                        defaults={
                            'is_elective': False,
                            'is_practical': is_prac,
                            'lecture_hours_per_week': 0 if is_prac else 6,
                            'practical_hours_per_week': 4 if is_prac else 0,
                        }
                    )
                    if created:
                        self.stdout.write(self.style.SUCCESS(f'    {cy.name} - {subj.code}'))

        self.stdout.write(self.style.SUCCESS('\nPUC academic data seeded successfully!'))
