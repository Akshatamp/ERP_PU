from django.db.models import Q


def parse_multi_value(param_value):
    """Parse a comma-separated query parameter value.
    
    Returns a list of values if comma-separated, or None if empty/None.
    """
    if not param_value:
        return None
    values = [v.strip() for v in str(param_value).split(',') if v.strip()]
    return values if values else None


def apply_in_filter(queryset, field, param_value):
    """Apply __in lookup for comma-separated values, exact match for single value.
    
    Usage in views:
        status = self.request.query_params.get('status')
        queryset = apply_in_filter(queryset, 'status', status)
    
    Args:
        queryset: Django queryset
        field: Model field name (e.g., 'status', 'department__name')
        param_value: Raw query parameter value (may be comma-separated)
    
    Returns:
        Filtered queryset
    """
    values = parse_multi_value(param_value)
    if values is None:
        return queryset
    if len(values) == 1:
        return queryset.filter(**{field: values[0]})
    return queryset.filter(**{f'{field}__in': values})


def apply_in_filter_q(field, param_value):
    """Build a Q object for comma-separated values.
    
    Useful for OR conditions combining with other filters.
    
    Returns:
        Q object or None if no filtering needed
    """
    values = parse_multi_value(param_value)
    if values is None:
        return None
    if len(values) == 1:
        return Q(**{field: values[0]})
    return Q(**{f'{field}__in': values})
