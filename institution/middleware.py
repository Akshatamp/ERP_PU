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
                # Platform admin with no institution — allow all
                set_allow_all(True)
        # NOTE: JWT-authenticated API users are handled by
        # InstitutionAwareJWTAuthentication which runs inside DRF's
        # dispatch() lifecycle, after this middleware has passed.

        response = self.get_response(request)
        clear_institution()
        return response
