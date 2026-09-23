import random
from datetime import time
from django.core.management.base import BaseCommand
from django.contrib.auth.hashers import make_password
from accounts.models import CustomUser, Role
from academic.models import Department, Program, CourseYear, Section, AcademicYear, CourseSubject, FacultySubjectAllocation
from timetable.models import Classroom, Laboratory, TimeSlot, TimetableEntry

class Command(BaseCommand):
    help = 'Seed classrooms, labs, slots, and timetable entries for PUC'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding timetable data...")

        classrooms_created = 0
        for i in range(101, 110):
            _, created = Classroom.objects.get_or_create(
                room_number=str(i),
                defaults={
                    'building': 'Main Block',
                    'floor': 1, 'capacity': 60, 'room_type': 'lecture', 'has_projector': True
                }
            )
            if created:
                classrooms_created += 1
        self.stdout.write(f"  Created {classrooms_created} classrooms")

        labs_data = [
            ('PHY-LAB', 'Physics Lab', 'Science Block', 30, True, 30),
            ('CHM-LAB', 'Chemistry Lab', 'Science Block', 30, True, 30),
            ('BIO-LAB', 'Biology Lab', 'Science Block', 30, True, 30),
            ('CS-LAB', 'Computer Science Lab', 'IT Block', 30, True, 35),
        ]
        labs_created = 0
        for code, name, building, capacity, has_systems, sys_count in labs_data:
            _, created = Laboratory.objects.get_or_create(
                lab_code=code,
                defaults={
                    'name': name,
                    'building': building,
                    'capacity': capacity,
                    'has_systems': has_systems,
                    'system_count': sys_count
                }
            )
            if created:
                labs_created += 1
        self.stdout.write(f"  Created {labs_created} laboratories")

        slots_data = [
            (1, time(9, 0), time(9, 50), 'none'),
            (2, time(9, 50), time(10, 40), 'none'),
            (3, time(10, 40), time(11, 30), 'short_break'),
            (4, time(11, 30), time(12, 20), 'none'),
            (5, time(12, 20), time(13, 0), 'lunch'),
            (6, time(13, 0), time(13, 50), 'none'),
            (7, time(13, 50), time(14, 40), 'none'),
            (8, time(14, 40), time(15, 30), 'none'),
        ]
        slots_created = 0
        for num, start, end, btype in slots_data:
            _, created = TimeSlot.objects.get_or_create(
                slot_number=num,
                defaults={'start_time': start, 'end_time': end, 'break_type': btype}
            )
            if created:
                slots_created += 1
        self.stdout.write(f"  Created {slots_created} time slots")

        try:
            faculty_role = Role.objects.get(name='faculty')
            super_admin = CustomUser.objects.filter(role__name='super_admin').first()
            academic_year = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
            if not super_admin or not academic_year:
                self.stdout.write(self.style.ERROR("super_admin user or current academic year not found"))
                return
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Prerequisite data missing: {e}"))
            return

        classrooms = list(Classroom.objects.all())
        labs = list(Laboratory.objects.all())
        theory_slots = list(TimeSlot.objects.filter(break_type='none'))

        depts_to_process = []

        for dept in Department.objects.filter(is_active=True):
            for prog in Program.objects.filter(department=dept, is_active=True):
                for cy in CourseYear.objects.filter(program=prog, academic_year=academic_year).order_by('year_number'):
                    sections = list(Section.objects.filter(course_year=cy))
                    if not sections:
                        continue

                    course_subjects = list(CourseSubject.objects.filter(course_year=cy))
                    if not course_subjects:
                        continue

                    depts_to_process.append((dept, prog, cy, sections, course_subjects))

        if not depts_to_process:
            self.stdout.write(self.style.WARNING("No departments/programs/course years found. Run seed_academic_data first."))
            return

        total_entries = 0
        entries_skipped = 0
        days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']

        for dept, prog, cy, sections, course_subjects in depts_to_process:
            self.stdout.write(f"  Processing {dept.name} - {prog.code} - {cy.name} ({len(sections)} sections)")

            for section in sections:
                for i, cs in enumerate(course_subjects):
                    alloc = FacultySubjectAllocation.objects.filter(
                        course_subject=cs, section=section, academic_year=academic_year, is_active=True
                    ).first()
                    if not alloc:
                        email = f"faculty.{dept.code.lower()}.{cy.year_number}.{i+1}@example.com"
                        faculty_user, _ = CustomUser.objects.get_or_create(
                            email=email,
                            defaults={
                                'username': f"faculty_{dept.code.lower()}_{cy.year_number}_{i+1}",
                                'first_name': "Prof",
                                'last_name': f"{dept.code}-{cy.year_number}-{i+1}",
                                'role': faculty_role,
                                'password': make_password('password123'),
                                'is_active': True,
                                'is_verified': True
                            }
                        )
                        FacultySubjectAllocation.objects.get_or_create(
                            course_subject=cs,
                            faculty=faculty_user,
                            section=section,
                            academic_year=academic_year,
                            defaults={'allocated_by': super_admin}
                        )

            for section in sections:
                section_subjects = list(CourseSubject.objects.filter(course_year=cy))
                random.shuffle(section_subjects)

                used_slots = {day: set() for day in days}

                for day in days:
                    day_slots = theory_slots[:]
                    random.shuffle(day_slots)
                    slot_idx = 0

                    subjects_for_day = [s for s in section_subjects if not s.is_practical]
                    random.shuffle(subjects_for_day)

                    for subj in subjects_for_day:
                        if slot_idx >= len(day_slots):
                            break

                        alloc = FacultySubjectAllocation.objects.filter(
                            course_subject=subj, section=section, academic_year=academic_year, is_active=True
                        ).first()
                        if not alloc:
                            continue

                        ts = day_slots[slot_idx]

                        if TimetableEntry.objects.filter(
                            day=day, time_slot=ts, section=section
                        ).exists():
                            slot_idx += 1
                            continue

                        try:
                            TimetableEntry.objects.create(
                                course_year=cy,
                                section=section,
                                faculty=alloc.faculty,
                                course_subject=subj,
                                classroom=random.choice(classrooms),
                                day=day,
                                time_slot=ts,
                                academic_year=academic_year,
                                is_published=True,
                                created_by=super_admin
                            )
                            used_slots[day].add(ts.id)
                            total_entries += 1
                            slot_idx += 1
                        except Exception as e:
                            entries_skipped += 1

                lab_eligible = [cs for cs in section_subjects if cs.is_practical]
                if lab_eligible:
                    for i, lab_subj in enumerate(lab_eligible):
                        lab_day = days[i % len(days)]

                        lab_slot_pairs = [
                            theory_slots[2:4] if len(theory_slots) >= 4 else None,
                            theory_slots[5:7] if len(theory_slots) >= 7 else None,
                        ]

                        for pair in lab_slot_pairs:
                            if pair and len(pair) >= 2:
                                ts1, ts2 = pair[0], pair[1]

                                if TimetableEntry.objects.filter(
                                    day=lab_day, time_slot=ts1, section=section
                                ).exists() or TimetableEntry.objects.filter(
                                    day=lab_day, time_slot=ts2, section=section
                                ).exists():
                                    continue

                                alloc = FacultySubjectAllocation.objects.filter(
                                    course_subject=lab_subj, section=section, academic_year=academic_year, is_active=True
                                ).first()
                                if not alloc:
                                    continue

                                lab_room = random.choice(labs)
                                try:
                                    TimetableEntry.objects.create(
                                        course_year=cy,
                                        section=section,
                                        faculty=alloc.faculty,
                                        course_subject=lab_subj,
                                        laboratory=lab_room,
                                        day=lab_day,
                                        time_slot=ts1,
                                        academic_year=academic_year,
                                        is_published=True,
                                        created_by=super_admin
                                    )
                                    total_entries += 1

                                    TimetableEntry.objects.create(
                                        course_year=cy,
                                        section=section,
                                        faculty=alloc.faculty,
                                        course_subject=lab_subj,
                                        laboratory=lab_room,
                                        day=lab_day,
                                        time_slot=ts2,
                                        academic_year=academic_year,
                                        is_published=True,
                                        created_by=super_admin
                                    )
                                    total_entries += 1
                                except Exception as e:
                                    entries_skipped += 1

        self.stdout.write(self.style.SUCCESS(f"Timetable seeded: {total_entries} entries created, {entries_skipped} skipped."))
