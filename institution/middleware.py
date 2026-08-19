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

                        if user_institution:
                            set_current_institution(user_institution)
                        else:
                            # Other roles (super_admin, etc.) should have an institution
                            # If they don't, use the first available ACTIVE institution as fallback
                            from .models import Institution
                            first_institution = Institution.objects.filter(is_active=True).first()
                            if first_institution:
                                set_current_institution(first_institution)
                            else:
                                # No active institution exists - try any institution
                                any_institution = Institution.objects.first()
                                if any_institution:
                                    set_current_institution(any_institution)
                                else:
                                    # No institution exists at all - allow all
                                    set_allow_all(True)
                else:
                    # User without role - try to set first active institution
                    from .models import Institution
                    first_institution = Institution.objects.filter(is_active=True).first()
                    if first_institution:
                        set_current_institution(first_institution)
                    else:
                        # No institution exists at all - allow all
                        set_allow_all(True)
        else:
            # Not authenticated - set first active institution as default
            from .models import Institution
            first_institution = Institution.objects.filter(is_active=True).first()
            if first_institution:
                set_current_institution(first_institution)

        # NOTE: JWT-authenticated API users are handled by
        # InstitutionAwareJWTAuthentication which runs inside DRF's
        # dispatch() lifecycle, after this middleware has passed.

        response = self.get_response(request)
        clear_institution()
        return response
