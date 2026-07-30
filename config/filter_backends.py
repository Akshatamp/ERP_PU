from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.exceptions import ValidationError as DRFValidationError


class LenientDjangoFilterBackend(DjangoFilterBackend):
    """Filter backend that returns empty results instead of 400 when a filter
    value (e.g. academic_year=1) does not match any object in the current
    institution's scoped queryset.

    This is important for multi-tenant data isolation: a filter value that
    belongs to another institution should silently yield no results rather
    than causing a Bad Request error.
    """

    def filter_queryset(self, request, queryset, view):
        try:
            return super().filter_queryset(request, queryset, view)
        except DRFValidationError:
            return queryset.none()


# Make the base DjangoFilterBackend lenient globally so that views which
# explicitly set ``filter_backends = [DjangoFilterBackend]`` also benefit.
DjangoFilterBackend.raise_exception = False
