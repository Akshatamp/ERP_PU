from django.core.management.base import BaseCommand
from accounts.models import Role, ModulePermission
from institution.models import Institution


MODULES = [
    'academic_years', 'departments', 'programs', 'semesters', 'sections',
    'subjects', 'course_subjects', 'faculty_allocations', 'students', 'student_documents',
    'promotions', 'timetable', 'attendance', 'assignments', 'submissions', 'examinations',
    'marks_entry', 'results', 'fee_structures', 'fee_collections', 'scholarships',
    'employees', 'payroll', 'leave_management', 'notifications', 'events', 'reports', 'users',
    'roles', 'permissions', 'audit_logs'
]

ALL = {m: {'can_create': True, 'can_view': True, 'can_update': True, 'can_delete': True, 'can_approve': True, 'can_export': True} for m in MODULES}

NONE = {m: {'can_create': False, 'can_view': False, 'can_update': False, 'can_delete': False, 'can_approve': False, 'can_export': False} for m in MODULES}


def _view_only(modules):
    return {m: {'can_create': False, 'can_view': True, 'can_update': False, 'can_delete': False, 'can_approve': False, 'can_export': False} for m in modules}


def _base_perm(modules, create=False, view=True, update=False, delete=False, approve=False, export=False):
    return {m: {'can_create': create, 'can_view': view, 'can_update': update, 'can_delete': delete, 'can_approve': approve, 'can_export': export} for m in modules}


def merge(base, overrides):
    result = {}
    for m in MODULES:
        base_perm = base.get(m, NONE.get(m, {}))
        over_perm = overrides.get(m, {})
        result[m] = {**base_perm, **over_perm}
    return result


STUDENT_MODULES = ['assignments', 'submissions', 'timetable', 'attendance', 'results', 'notifications']
FACULTY_MODULES = ['assignments', 'submissions', 'attendance', 'marks_entry', 'results', 'examinations', 'study_materials']
HR_MODULES = ['employees', 'payroll', 'leave_management', 'designations', 'recruitments', 'notifications', 'reports']
FEE_MODULES = ['fee_structures', 'fee_collections', 'fee_assignments', 'scholarships', 'fee_refunds', 'reports']
ACADEMIC_MODULES = ['academic_years', 'departments', 'programs', 'semesters', 'sections', 'subjects', 'course_subjects', 'faculty_allocations']

DEFAULT_PERMISSIONS = {
    'super_admin': ALL,
    'platform_admin': ALL,

    'principal': merge(_view_only(MODULES), {
        'academic_years':       {'can_create': True, 'can_update': True},
        'departments':          {'can_create': True, 'can_update': True},
        'programs':             {'can_create': True, 'can_update': True},
        'semesters':            {'can_create': True, 'can_update': True},
        'sections':             {'can_create': True, 'can_update': True},
        'subjects':             {'can_create': True, 'can_update': True},
        'course_subjects':      {'can_create': True, 'can_update': True},
        'faculty_allocations':  {'can_create': True, 'can_update': True, 'can_delete': True},
        'students':             {'can_create': True, 'can_update': True},
        'student_documents':    {'can_update': True},
        'promotions':           {'can_create': True, 'can_approve': True},
        'timetable':            {'can_create': True, 'can_update': True, 'can_delete': True},
        'attendance':           {'can_update': True, 'can_approve': True},
        'assignments':          {'can_create': True, 'can_update': True, 'can_delete': True},
        'examinations':         {'can_create': True, 'can_update': True, 'can_delete': True},
        'marks_entry':          {'can_approve': True},
        'results':              {'can_create': True, 'can_approve': True, 'can_export': True},
        'fee_structures':       {'can_create': True, 'can_update': True},
        'fee_collections':      {'can_approve': True, 'can_export': True},
        'scholarships':         {'can_create': True, 'can_approve': True},
        'employees':            {'can_create': True, 'can_update': True},
        'payroll':              {'can_approve': True, 'can_export': True},
        'leave_management':     {'can_approve': True},
        'notifications':        {'can_create': True, 'can_update': True, 'can_delete': True},
        'reports':              {'can_export': True},
        'users':                {'can_create': True, 'can_update': True},
        'events':               {'can_create': True, 'can_update': True, 'can_delete': True},
        'roles':                {'can_update': True},
        'permissions':          {'can_update': True},
        'audit_logs':           {'can_export': True},
    }),

    'hod': merge(_view_only(MODULES), {
        'departments':          {'can_update': True},
        'sections':             {'can_create': True, 'can_update': True},
        'subjects':             {'can_view': True, 'can_create': True, 'can_update': True},
        'course_subjects':      {'can_create': True, 'can_update': True},
        'faculty_allocations':  {'can_create': True, 'can_update': True, 'can_delete': True},
        'students':             {'can_update': True},
        'student_documents':    {'can_update': True, 'can_approve': True},
        'promotions':           {'can_create': True, 'can_approve': True},
        'timetable':            {'can_create': True, 'can_update': True, 'can_delete': True},
        'attendance':           {'can_update': True, 'can_approve': True, 'can_export': True},
        'assignments':          {'can_create': True, 'can_update': True, 'can_delete': True},
        'examinations':         {'can_create': True, 'can_update': True},
        'marks_entry':          {'can_approve': True, 'can_export': True},
        'results':              {'can_create': True, 'can_approve': True, 'can_export': True},
        'reports':              {'can_export': True},
        'notifications':        {'can_create': True},
        'events':               {'can_create': True, 'can_update': True, 'can_delete': True},
        'leave_management':     {'can_approve': True},
    }),

    'faculty': merge(NONE, {
        'academic_years':       {'can_view': True},
        'departments':          {'can_view': True},
        'programs':             {'can_view': True},
        'semesters':            {'can_view': True},
        'sections':             {'can_view': True},
        'subjects':             {'can_view': True},
        'course_subjects':      {'can_view': True},
        'faculty_allocations':  {'can_view': True},
        'students':             {'can_view': True},
        'student_documents':    {'can_view': True},
        'timetable':            {'can_view': True},
        'attendance':           {'can_create': True, 'can_update': True, 'can_export': True},
        'assignments':          {'can_create': True, 'can_update': True, 'can_delete': True},
        'submissions':          {'can_update': True, 'can_approve': True},
        'examinations':         {'can_view': True},
        'marks_entry':          {'can_create': True, 'can_update': True},
        'results':              {'can_view': True},
        'notifications':        {'can_view': True},
        'events':               {'can_create': True, 'can_update': True, 'can_delete': True},

    }),

    'admin_staff': merge(_view_only(MODULES), {
        'academic_years':       {'can_create': True, 'can_update': True},
        'departments':          {'can_create': True, 'can_update': True},
        'programs':             {'can_create': True, 'can_update': True},
        'semesters':            {'can_create': True, 'can_update': True},
        'sections':             {'can_create': True, 'can_update': True},
        'subjects':             {'can_create': True, 'can_update': True},
        'course_subjects':      {'can_create': True, 'can_update': True},
        'faculty_allocations':  {'can_create': True, 'can_update': True},
        'students':             {'can_create': True, 'can_update': True},
        'student_documents':    {'can_update': True, 'can_approve': True},
        'promotions':           {'can_create': True, 'can_approve': True},
        'timetable':            {'can_create': True, 'can_update': True, 'can_delete': True},
        'attendance':           {'can_update': True},
        'assignments':          {'can_create': True, 'can_update': True},
        'examinations':         {'can_create': True, 'can_update': True},
        'results':              {'can_create': True, 'can_export': True},
        'fee_structures':       {'can_create': True, 'can_update': True},
        'fee_collections':      {'can_create': True},
        'scholarships':         {'can_create': True, 'can_update': True},
        'notifications':        {'can_create': True, 'can_update': True, 'can_delete': True},
        'events':               {'can_create': True, 'can_update': True, 'can_delete': True},
        'reports':              {'can_export': True},
        'users':                {'can_create': True, 'can_update': True},
    }),

    'accountant': merge(NONE, {
        'academic_years':       {'can_view': True},
        'programs':             {'can_view': True},
        'students':             {'can_view': True},
        'fee_structures':       {'can_create': True, 'can_view': True, 'can_update': True},
        'fee_collections':      {'can_create': True, 'can_view': True, 'can_update': True},
        'scholarships':         {'can_create': True, 'can_view': True, 'can_update': True, 'can_approve': True},
        'fee_refunds':          {'can_create': True, 'can_view': True, 'can_approve': True},
        'reports':              {'can_view': True, 'can_export': True},
        'notifications':        {'can_view': True},
        'events':               {'can_create': True, 'can_update': True, 'can_delete': True},
    }),

    'hr_manager': merge(NONE, {
        'academic_years':       {'can_view': True},
        'departments':          {'can_view': True},
        'employees':            {'can_create': True, 'can_view': True, 'can_update': True},
        'designations':         {'can_create': True, 'can_view': True, 'can_update': True},
        'recruitments':         {'can_create': True, 'can_view': True, 'can_update': True, 'can_delete': True},
        'leave_management':     {'can_create': True, 'can_view': True, 'can_update': True, 'can_approve': True},
        'payroll':              {'can_create': True, 'can_view': True, 'can_update': True},
        'reports':              {'can_view': True, 'can_export': True},
        'notifications':        {'can_create': True, 'can_view': True},
        'events':               {'can_create': True, 'can_update': True, 'can_delete': True},
        'users':                {'can_create': True, 'can_view': True, 'can_update': True},
    }),

    'student': merge(NONE, {
        'academic_years':       {'can_view': True},
        'programs':             {'can_view': True},
        'semesters':            {'can_view': True},
        'sections':             {'can_view': True},
        'subjects':             {'can_view': True},
        'course_subjects':      {'can_view': True},
        'timetable':            {'can_view': True},
        'attendance':           {'can_view': True},
        'assignments':          {'can_view': True},
        'submissions':          {'can_create': True, 'can_view': True, 'can_update': True},
        'examinations':         {'can_view': True},
        'results':              {'can_view': True, 'can_export': True},
        'fee_structures':       {'can_view': True},
        'fee_collections':      {'can_view': True},
        'notifications':        {'can_view': True},
        'events':               {'can_view': True},
    }),
}


class Command(BaseCommand):
    help = 'Seed default module permissions for all roles'

    def handle(self, *args, **options):
        institutions = list(Institution.objects.filter(is_active=True))
        if not institutions:
            institutions = list(Institution.objects.all())
        if not institutions:
            self.stdout.write(
                self.style.ERROR(
                    'No institution found. Create at least one institution before seeding permissions.'
                )
            )
            return

        created_count = 0
        skipped_count = 0

        for role_name, module_perms in DEFAULT_PERMISSIONS.items():
            try:
                role = Role.objects.get(name=role_name)
            except Role.DoesNotExist:
                self.stdout.write(self.style.WARNING(f'Role "{role_name}" not found, skipping'))
                continue

            for institution in institutions:
                for module, perms in module_perms.items():
                    obj, created = ModulePermission.objects.update_or_create(
                        role=role,
                        institution=institution,
                        module=module,
                        defaults=perms
                    )
                    if created:
                        created_count += 1
                    else:
                        skipped_count += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f'  [OK] {role.display_name} - {len(module_perms)} modules x {len(institutions)} institutions'
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                f'\nDone: {created_count} permissions created, {skipped_count} updated'
            )
        )
