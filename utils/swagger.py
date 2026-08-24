from decimal import Decimal

from django.db.models import ManyToManyField, OneToOneField
from django.db.models.fields.files import FieldFile

EXCLUDED_FIELD_NAMES = {'institution', 'password', 'last_login'}


def _json_safe(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    return str(value)


def _example_for_field(instance, field):
    if field.name in EXCLUDED_FIELD_NAMES:
        return None, False
    if isinstance(field, (ManyToManyField, OneToOneField)):
        return None, False
    if getattr(field, 'auto_now', False) or getattr(field, 'auto_now_add', False):
        return None, False
    if not field.editable and not field.primary_key:
        return None, False
    if field.is_relation:
        return getattr(instance, field.attname, None), True
    try:
        value = getattr(instance, field.name)
    except Exception:
        return None, False
    if isinstance(value, FieldFile):
        if value.name:
            return value.name, True
        return None, False
    return _json_safe(value), True


def _m2m_pks(instance, field):
    try:
        return list(getattr(instance, field.name).values_list('pk', flat=True))
    except Exception:
        return None


def build_live_example(model, fallback, field_names=None):
    """Build an example from the newest row of ``model``.

    When ``field_names`` (the serializer's Meta.fields) is given, only those
    fields are included so the example matches what the endpoint actually
    accepts. ManyToMany fields are included as lists of primary keys.
    """
    try:
        instance = model._base_manager.order_by('-pk').first()
    except Exception:
        instance = model.objects.order_by('-pk').first()
    if instance is None:
        return fallback

    if field_names is not None:
        field_names = set(field_names)

    example = {}
    for field in model._meta.concrete_fields:
        if field_names is not None and field.name not in field_names:
            continue
        value, ok = _example_for_field(instance, field)
        if ok:
            example[field.name] = value

    for field in model._meta.many_to_many:
        if field.name in EXCLUDED_FIELD_NAMES:
            continue
        if field_names is not None and field.name not in field_names:
            continue
        pks = _m2m_pks(instance, field)
        if pks is not None:
            example[field.name] = pks

    return example


class LiveExampleMeta(type):
    def __new__(mcs, name, bases, namespace):
        model = namespace.get('model')
        static = namespace.get('swagger_schema_fields')
        if model is not None and isinstance(static, dict):
            fields = namespace.get('fields')
            if isinstance(fields, str):  # e.g. '__all__'
                field_names = None
            elif isinstance(fields, (list, tuple)):
                field_names = list(fields)
            else:
                field_names = None

            def _get(meta_cls, _model=model, _static=static, _fields=field_names):
                try:
                    return {'example': build_live_example(_model, _static.get('example', {}), _fields)}
                except Exception:
                    return _static

            sub_mcs = type(mcs)(
                name + 'LiveExample',
                (mcs,),
                {'swagger_schema_fields': property(_get)},
            )
            return type.__new__(sub_mcs, name, bases, namespace)
        return type.__new__(mcs, name, bases, namespace)