from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Count, Q

from accounts.models import CustomUser

EXCLUDED_AUDIENCE_ROLES = {'platform_admin'}


def institution_for_user(user):
    if not user or not user.is_authenticated:
        return None
    institution = getattr(user, 'institution', None)
    if institution:
        return institution
    try:
        return user.student_profile.institution
    except (AttributeError, ObjectDoesNotExist):
        pass
    try:
        return user.employee_profile.institution
    except (AttributeError, ObjectDoesNotExist):
        pass
    try:
        alumni = user.alumni_profile
    except (AttributeError, ObjectDoesNotExist):
        alumni = None
    if alumni is not None:
        institution = getattr(alumni, 'institution', None)
        if institution:
            return institution
        student = getattr(alumni, 'student', None)
        if student is not None:
            return getattr(student, 'institution', None)
    return None


def active_users_for_institution(institution=None):
    users = CustomUser.objects.filter(is_active=True, role__isnull=False)
    if institution:
        institution_id = getattr(institution, 'pk', institution)
        users = users.filter(
            Q(institution_id=institution_id)
            | Q(student_profile__institution_id=institution_id)
            | Q(employee_profile__institution_id=institution_id)
        )
    return users.distinct()


def audience_role_options(institution=None):
    return (
        active_users_for_institution(institution)
        .exclude(role__name__in=EXCLUDED_AUDIENCE_ROLES)
        .values('role_id', 'role__name', 'role__display_name', 'role__hierarchy_level')
        .annotate(user_count=Count('id', distinct=True))
        .order_by('role__hierarchy_level', 'role__name')
    )


def _role_filter(target_roles):
    names = []
    ids = []
    for value in target_roles or []:
        role_name = getattr(value, 'name', None)
        if role_name:
            names.append(role_name)
            continue
        if isinstance(value, str) and not value.isdigit():
            names.append(value)
            continue
        try:
            ids.append(int(value))
        except (TypeError, ValueError):
            continue
    query = Q()
    if names:
        query |= Q(role__name__in=names)
    if ids:
        query |= Q(role_id__in=ids)
    return query


def _ids(values):
    result = []
    for value in values or []:
        value = getattr(value, 'pk', value)
        try:
            result.append(int(value))
        except (TypeError, ValueError):
            continue
    return result


def _section_filter(section_ids):
    if not section_ids:
        return Q(pk__in=[])
    return (
        Q(student_profile__current_section_id__in=section_ids)
        | Q(
            student_profile__academic_records__section_id__in=section_ids,
            student_profile__academic_records__result_status='in_progress',
        )
    )


def resolve_users_for_targets(
    institution=None,
    is_global=False,
    target_users=None,
    target_roles=None,
    target_departments=None,
    target_sections=None,
):
    users = active_users_for_institution(institution)
    if is_global:
        return users

    user_ids = _ids(target_users)
    role_filter = _role_filter(target_roles)
    department_ids = _ids(target_departments)
    section_filter = _section_filter(_ids(target_sections))
    condition = Q()
    has_target = False

    if user_ids:
        condition |= Q(pk__in=user_ids)
        has_target = True
    if role_filter:
        condition |= role_filter
        has_target = True
    if department_ids:
        condition |= Q(student_profile__department_id__in=department_ids)
        condition |= Q(employee_profile__department_id__in=department_ids)
        has_target = True
    if target_sections:
        condition |= section_filter
        has_target = True

    if not has_target:
        return users.none()
    return users.filter(condition).distinct()


def event_recipient_users(institution=None, is_global=False, **kwargs):
    users = resolve_users_for_targets(institution=institution, is_global=is_global, **kwargs)
    if is_global:
        users = users.exclude(role__name__in=EXCLUDED_AUDIENCE_ROLES)
    return users


def _student_section_ids(user):
    section_ids = []
    try:
        student = user.student_profile
    except (AttributeError, ObjectDoesNotExist):
        student = None
    if not student:
        return section_ids
    if student.current_section_id:
        section_ids.append(student.current_section_id)
    for section_id in student.academic_records.filter(result_status='in_progress').values_list('section_id', flat=True):
        if section_id:
            section_ids.append(section_id)
    return list(dict.fromkeys(section_ids))


def event_audience_filter(user):
    query = Q(is_global=True)
    role = getattr(user, 'role', None)
    if role:
        query |= Q(target_roles=role)

    try:
        student = user.student_profile
    except (AttributeError, ObjectDoesNotExist):
        student = None
    if student and student.department_id:
        query |= Q(target_departments=student.department_id)

    try:
        employee = user.employee_profile
    except (AttributeError, ObjectDoesNotExist):
        employee = None
    if employee and employee.department_id:
        query |= Q(target_departments=employee.department_id)

    section_ids = _student_section_ids(user)
    if section_ids:
        query |= Q(target_sections__in=section_ids)
    return query


def user_can_receive_event(user, event):
    if not user or not user.is_authenticated or not user.is_active:
        return False
    user_institution = institution_for_user(user)
    if not user_institution or user_institution.pk != event.institution_id:
        return False
    return event_audience_filter(user).filter(pk=event.pk).exists()


def event_has_audience(event):
    if event.is_global:
        return True
    return (
        event.target_roles.exists()
        or event.target_departments.exists()
        or event.target_sections.exists()
    )
