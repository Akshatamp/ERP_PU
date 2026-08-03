from rest_framework_simplejwt.authentication import JWTAuthentication
from institution.models import set_current_institution, set_allow_all, clear_institution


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
        # Temporarily allow all institutions during user lookup
        # (JWT needs to fetch user from DB without institution context)
        set_allow_all(True)
        try:
            result = super().authenticate(request)
            if result is not None:
                user, _token = result
                if hasattr(user, 'institution') and user.institution:
                    # Set the actual institution for this request
                    set_current_institution(user.institution)
                # else: keep allow_all=True for platform admins
            return result
        except Exception:
            # Clear context on error
            clear_institution()
            raise
