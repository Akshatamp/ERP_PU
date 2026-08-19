# Generated migration for AuditLog institution scoping

from django.db import migrations, models


def assign_institution_to_existing_logs(apps, schema_editor):
    """Assign institution to existing audit logs based on the user's institution."""
    AuditLog = apps.get_model('audit', 'AuditLog')
    Institution = apps.get_model('institution', 'Institution')

    # Get the first active institution as default
    default_institution = Institution.objects.filter(is_active=True).first()

    if default_institution:
        # Update all logs with NULL institution
        AuditLog.objects.filter(institution__isnull=True).update(institution=default_institution)


class Migration(migrations.Migration):

    dependencies = [
        ('audit', '0005_alter_auditlog_institution'),
    ]

    operations = [
        # Step 1: Assign institution to existing logs
        migrations.RunPython(assign_institution_to_existing_logs, migrations.RunPython.noop),

        # Step 2: Alter the institution field to non-nullable
        migrations.AlterField(
            model_name='auditlog',
            name='institution',
            field=models.ForeignKey(on_delete=models.CASCADE, to='institution.institution'),
        ),
    ]
