import threading
from django.db import models

_context = threading.local()

def set_current_institution(institution):
    _context.institution = institution
    _context.allow_all = False

def set_allow_all(value=True):
    # Allow-all must not keep a stale institution from a previous request
    # on the same thread - clear it so the manager really returns everything
    _context.allow_all = value
    _context.institution = None

def get_current_allow_all():
    return getattr(_context, 'allow_all', False)

def get_current_institution():
    return getattr(_context, 'institution', None)

def clear_institution():
    _context.institution = None
    _context.allow_all = False


class Institution(models.Model):
    name = models.CharField(max_length=255)
    short_name = models.CharField(max_length=50, unique=True)
    email = models.EmailField(blank=True, default='')
    address = models.TextField(blank=True, default='')
    logo = models.ImageField(upload_to='institution/logos/', null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class InstitutionAwareManager(models.Manager):
    def get_queryset(self):
        qs = super().get_queryset()
        institution = get_current_institution()
        if institution is not None:
            return qs.filter(institution=institution)
        # No institution set — fail closed unless explicitly allowed
        if get_current_allow_all():
            return qs
        return qs.none()


class InstitutionAwareModel(models.Model):
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE)

    objects = InstitutionAwareManager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self.institution_id:
            institution = get_current_institution()
            if institution:
                self.institution = institution
            else:
                # Fallback: use the first available institution
                # This ensures data integrity even when context is not properly set
                first_institution = Institution.objects.first()
                if first_institution:
                    self.institution = first_institution
                else:
                    # No institution exists at all - this is a data issue
                    from django.core.exceptions import ValidationError
                    raise ValidationError("No institution found in the system. Please create at least one institution first.")
        super().save(*args, **kwargs)
