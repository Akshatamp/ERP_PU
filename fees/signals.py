from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.db.models import Sum
from .models import FeePayment, FeeRefund, FeeAssignment


@receiver(post_save, sender=FeePayment)
def update_fee_assignment_status_on_payment(sender, instance, created, **kwargs):
    """
    Automatically update FeeAssignment status when a payment is created or updated.
    """
    if not created or instance.status != 'successful':
        return

    assignment = instance.fee_assignment
    if not assignment:
        return

    # Calculate total paid amount
    total_paid = assignment.payments.filter(status='successful').aggregate(
        total=Sum('amount_paid')
    )['total'] or 0

    # Update assignment status based on payment
    if total_paid >= assignment.amount:
        assignment.status = 'paid'
    elif total_paid > 0:
        assignment.status = 'partially_paid'
    else:
        assignment.status = 'pending'

    assignment.save(update_fields=['status'])


@receiver(post_save, sender=FeeRefund)
def update_payment_status_on_refund_processed(sender, instance, created, **kwargs):
    """
    Automatically update FeePayment and FeeAssignment when a refund is processed.
    This ensures data consistency across the payment chain.
    """
    # Only act on processed refunds
    if instance.status != 'processed':
        return

    fee_payment = instance.fee_payment
    if not fee_payment:
        return

    # Calculate total refunds for this payment
    total_refunded = fee_payment.refunds.filter(status='processed').aggregate(
        total=Sum('refund_amount')
    )['total'] or 0

    # Update payment status if fully refunded
    if total_refunded >= fee_payment.amount_paid:
        fee_payment.status = 'refunded'
        fee_payment.save(update_fields=['status'])

        # Update the fee assignment
        assignment = fee_payment.fee_assignment
        if assignment:
            # Recalculate paid amount for the assignment
            paid_amount = assignment.payments.filter(status='successful').aggregate(
                total=Sum('amount_paid')
            )['total'] or 0

            # Update assignment status
            if paid_amount <= 0:
                assignment.status = 'refunded'
            elif paid_amount < assignment.amount:
                assignment.status = 'partially_paid'
            else:
                assignment.status = 'paid'

            assignment.save(update_fields=['status'])


@receiver(pre_save, sender=FeePayment)
def prevent_payment_modification_for_refunded(sender, instance, **kwargs):
    """
    Prevent modification of payments that have been refunded.
    """
    if instance.pk:
        try:
            old_instance = FeePayment.objects.get(pk=instance.pk)
            # If payment was refunded, prevent status changes back to successful
            if old_instance.status == 'refunded' and instance.status == 'successful':
                raise ValueError("Cannot modify a refunded payment back to successful status. Create a new payment instead.")
        except FeePayment.DoesNotExist:
            pass
