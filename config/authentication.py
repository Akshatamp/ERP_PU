from rest_framework_simplejwt.authentication import JWTAuthentication
from institution.models import clear_institution, set_current_institution, set_allow_all


class InstitutionAwareJWTAuthentication(JWTAuthentication):
    """JWT authentication that also sets the current institution context.

    After successful authentication this class calls ``set_current_institution``
    (or ``set_allow_all`` for platform admins with no institution) so that
    every ``InstitutionAwareManager`` queryset is automatically scoped.

    This runs inside DRF's ``dispatch()`` → ``initial()`` →
    ``perform_authentication()`` lifecycle, which is BEFORE the view's
    ``get_queryset()`` / ``get()`` / ``post()`` methods execute.
    """

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            user, _token = result
            if hasattr(user, 'institution') and user.institution:
                set_current_institution(user.institution)
            elif hasattr(user, 'student_profile') and user.student_profile and user.student_profile.institution:
                # Student users have institution on their student_profile
                set_current_institution(user.student_profile.institution)
            elif hasattr(user, 'employee_profile') and user.employee_profile and hasattr(user.employee_profile, 'institution') and user.employee_profile.institution:
                # Employee users have institution on their employee_profile
                set_current_institution(user.employee_profile.institution)
            elif hasattr(user, 'alumni_profile') and user.alumni_profile and user.alumni_profile.student.institution:
                # Alumni users have institution on their alumni_profile.student.institution
                set_current_institution(user.alumni_profile.student.institution)
            else:
                role_name = getattr(getattr(user, 'role', None), 'name', None)
                if role_name in {'platform_admin', 'super_admin'}:
                    set_allow_all(True)
                else:
                    clear_institution()
        return result


class QueryParamsJWTAuthentication(InstitutionAwareJWTAuthentication):
    """Institution-aware JWT auth that also accepts a ``?token=<access>`` query
    parameter. Used for direct file-download links (e.g. Excel import templates)
    where the Authorization header cannot be sent.
    """

    def get_header(self, request):
        token = request.query_params.get('token')
        if token:
            return ('Bearer ' + token).encode('utf-8')
        return super().get_header(request)
