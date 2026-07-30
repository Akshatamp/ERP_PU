import sys
from django.apps import AppConfig


class InstitutionConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'institution'

    def ready(self):
        # Management commands (seeds, migrations, etc.) run outside the web
        # request cycle, so no institution context is ever set.  Allow all
        # data access automatically so seed scripts don't break.
        # IMPORTANT: ``runserver`` also uses manage.py, so exclude it.
        if len(sys.argv) >= 2 and 'manage.py' in (sys.argv[0] or ''):
            web_commands = {'runserver', 'gunicorn', 'daphne', 'uwsgi', 'test'}
            if sys.argv[1] not in web_commands:
                from .models import set_allow_all
                set_allow_all(True)

        # Patch DRF's GenericAPIView.get_queryset so that class-level
        # ``queryset = Model.objects.all()`` attributes are re-evaluated
        # from the manager at REQUEST TIME (not import time).  This ensures
        # the current institution context is always picked up.
        self._patch_drf_get_queryset()

    def _patch_drf_get_queryset(self):
        from rest_framework.generics import GenericAPIView
        from .models import InstitutionAwareManager

        _original_get_queryset = GenericAPIView.get_queryset

        def _institution_aware_get_queryset(self):
            if self.queryset is not None:
                model = self.queryset.model
                # Use scoped_objects for models that have it (CustomUser)
                if hasattr(model, 'scoped_objects'):
                    return model.scoped_objects.all()
                # Use the default manager (InstitutionAwareManager auto-filters)
                manager = model._default_manager
                if isinstance(manager, InstitutionAwareManager):
                    return manager.all()
            return _original_get_queryset(self)

        GenericAPIView.get_queryset = _institution_aware_get_queryset
