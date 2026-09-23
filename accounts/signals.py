import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)


@receiver(post_save, sender="accounts.CustomUser")
def mirror_user_active_state(sender, instance, **kwargs):
    """Block a deactivated user from every list automatically.

    A deactivated account (is_active=False) is mirrored onto the linked
    Student / Employee profile so it stops appearing in student, employee,
    attendance, marks and roster lists. Re-activating the account restores
    the profiles. Standalone statuses that exist independently of the
    account (resigned/terminated/suspended/alumni/withdrawn) are never
    overwritten.
    """
    from hr.models import Employee
    from student.models import Student

    if instance.is_active:
        Student.objects.filter(user_id=instance.pk, is_active=False).update(is_active=True)
        Employee.objects.filter(user_id=instance.pk, status="inactive").update(
            status="active", is_active=True
        )
    else:
        Student.objects.filter(user_id=instance.pk, is_active=True).update(is_active=False)
        Employee.objects.filter(user_id=instance.pk, status="active").update(
            status="inactive", is_active=False
        )