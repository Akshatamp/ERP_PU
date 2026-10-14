from .models import set_current_institution, set_allow_all, clear_institution


class InstitutionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Handle session-authenticated users (Django admin, template pages)
        if request.user.is_authenticated:
            institution = getattr(request.user, 'institution', None)
            if institution:
                set_current_institution(institution)
            else:
                # Check if user has a role and is not platform admin
                if hasattr(request.user, 'role') and request.user.role:
                    if request.user.role.name == 'platform_admin':
                        # Platform admin with no institution — allow all
                        set_allow_all(True)
                    else:
                        # Check student_profile or employee_profile for institution
                        user_institution = None
                        if hasattr(request.user, 'student_profile') and request.user.student_profile and request.user.student_profile.institution:
                            user_institution = request.user.student_profile.institution
                        elif hasattr(request.user, 'employee_profile') and request.user.employee_profile and hasattr(request.user.employee_profile, 'institution') and request.user.employee_profile.institution:
                            user_institution = request.user.employee_profile.institution
                        elif hasattr(request.user, 'alumni_profile') and request.user.alumni_profile:
                            alumni = request.user.alumni_profile
                            user_institution = getattr(alumni, 'institution', None)
                            if not user_institution:
                                alumni_student = getattr(alumni, 'student', None)
                                if alumni_student is not None:
                                    user_institution = getattr(alumni_student, 'institution', None)

                        if user_institution:
                            set_current_institution(user_institution)
                        elif request.user.role.name in {'platform_admin', 'super_admin'}:
                            set_allow_all(True)
                        else:
                            clear_institution()
                else:
                    clear_institution()
        else:
            # Not authenticated - set first active institution as default
            from .models import Institution
            first_institution = Institution.objects.filter(is_active=True).first()
            if first_institution:
                set_current_institution(first_institution)

        # NOTE: JWT-authenticated API users are handled by
        # InstitutionAwareJWTAuthentication which runs inside DRF's
        # dispatch() lifecycle, after this middleware has passed.

        try:
            return self.get_response(request)
        finally:
            clear_institution()
