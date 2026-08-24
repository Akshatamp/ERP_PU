from django.db import migrations
from django.db.models import F


def null_cash_transaction_ids(apps, schema_editor):
    """Cash payments historically stored the receipt number as the
    transaction id; blank it out so reports stop showing a bogus Transaction
    ID for cash. (Empty string, not NULL - the column is NOT NULL.)"""
    FeePayment = apps.get_model('fees', 'FeePayment')
    FeePayment.objects.filter(
        payment_mode='cash',
        transaction_id=F('receipt_number'),
    ).update(transaction_id='')


class Migration(migrations.Migration):

    dependencies = [
        ('fees', '0006_remove_global_unique_constraint_add_per_institution'),
    ]

    operations = [
        migrations.RunPython(null_cash_transaction_ids, migrations.RunPython.noop),
    ]
