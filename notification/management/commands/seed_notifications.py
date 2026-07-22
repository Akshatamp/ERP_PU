from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import CustomUser
from academic.models import Department, Section
from notification.models import Notification
import random

class Command(BaseCommand):
    help = 'Seed sample notifications'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding notifications...")
        
        admin = CustomUser.objects.filter(role__name='super_admin').first()
        cse_dept = Department.objects.filter(code='CSE').first()
        section_a = Section.objects.filter(name__icontains='A').first()

        notifications_data = [
            {
                'title': 'College Annual Fest 2026',
                'message': 'We are excited to announce the annual fest scheduled for next month!',
                'type': 'announcement',
                'is_global': True,
                'roles': []
            },
            {
                'title': 'Mid-Semester Exam Schedule',
                'message': 'The mid-semester examination schedule for CSE department has been published.',
                'type': 'exam',
                'is_global': False,
                'roles': ['student'],
                'depts': [str(cse_dept.id)] if cse_dept else []
            },
            {
                'title': 'Fee Payment Deadline Reminder',
                'message': 'Last date to pay semester fees is 30th June 2026 to avoid late fees.',
                'type': 'fee',
                'is_global': False,
                'roles': ['student'],
                'priority': 'high'
            },
            {
                'title': 'Attendance Low Alert',
                'message': 'This is a reminder for students of Section A with attendance below 75%.',
                'type': 'attendance',
                'is_global': False,
                'roles': ['student'],
                'sections': [str(section_a.id)] if section_a else [],
                'priority': 'urgent'
            },
            {
                'title': 'Faculty Meeting on NAAC Accreditation',
                'message': 'All faculty members are requested to attend the NAAC prep meeting today at 4 PM.',
                'type': 'general',
                'is_global': False,
                'roles': ['faculty'],
                'priority': 'medium'
            }
        ]

        for data in notifications_data:
            Notification.objects.create(
                title=data['title'],
                message=data['message'],
                notification_type=data['type'],
                priority=data.get('priority', 'medium'),
                sent_by=admin,
                is_global=data['is_global'],
                target_roles=data.get('roles', []),
                target_departments=data.get('depts', []),
                target_sections=data.get('sections', []),
                sent_at=timezone.now()
            )

        self.stdout.write(self.style.SUCCESS("All sample notifications seeded successfully."))
