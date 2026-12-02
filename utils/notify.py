import logging
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger(__name__)

# Bounded fan-out width for bulk sends. Small enough to stay polite to the
# Meta Graph API and the DB, large enough to turn a long serial batch
# (which used to time out the reverse proxy) into a couple of seconds.
DEFAULT_MAX_WORKERS = 5


def _run_job(institution, allow_all, job):
    """Run one job on a worker thread with the institution context restored.

    The current institution lives in a ``threading.local`` (see
    ``institution.models``), so it does NOT propagate into a worker thread.
    Each worker must set it before touching institution-scoped managers, and
    must close its own DB connection when done so the pool cannot leak
    connections.
    """
    try:
        from institution.models import set_allow_all, set_current_institution

        if institution is not None:
            set_current_institution(institution)
        elif allow_all:
            set_allow_all(True)
        return job()
    except Exception:
        logger.exception("Parallel job failed")
        return None
    finally:
        try:
            from django.db import connection

            connection.close()
        except Exception:
            pass


def _run_inline(job):
    """Run one job on the caller's thread, keeping its connection intact.

    Used for the single-job case and whenever the caller is already inside an
    atomic block (e.g. ``ATOMIC_REQUESTS``, an ``@transaction.atomic`` view, or
    Django's ``TestCase``): a worker would use a separate connection that cannot
    see the uncommitted rows and would deadlock on their locks, so serial is the
    only correct option there.
    """
    try:
        return job()
    except Exception:
        logger.exception("Notification job failed")
        return None


def run_parallel(institution, jobs, max_workers=DEFAULT_MAX_WORKERS):
    """Run best-effort jobs concurrently, returning results in order.

    ``jobs`` is an ordered iterable of zero-argument callables; each should
    return a result dict. A job that raises yields ``None``. Jobs run with the
    given ``institution`` set on their thread (falling back to allow-all only
    when the caller had no institution), each closing its DB connection after.
    Never raises.

    Jobs run inline on the caller's thread when there is only one, when
    ``max_workers <= 1``, or when the caller is inside an atomic block (test /
    ``ATOMIC_REQUESTS``), where threading would break the transaction.
    """
    jobs = list(jobs)
    if not jobs:
        return []

    from django.db import connection

    if max_workers <= 1 or len(jobs) == 1 or connection.in_atomic_block:
        return [_run_inline(job) for job in jobs]

    from institution.models import get_current_allow_all

    allow_all = get_current_allow_all()

    results = [None] * len(jobs)
    workers = min(max_workers, len(jobs))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(_run_job, institution, allow_all, job) for job in jobs]
        for index, future in enumerate(futures):
            try:
                results[index] = future.result()
            except Exception:
                logger.exception("Parallel job raised")
                results[index] = None
    return results


def notification_recipient_ids(notification_type, title, since=None):
    """User ids already targeted by notifications of this type/title.

    Used as the idempotency guard for bulk sends: a re-run (or a retry after a
    timed-out request) skips users who already received this exact message.
    ``since`` optionally limits the lookup to a window; notifications store
    recipients as a JSON list, read here in Python for portability.
    """
    from notification.models import Notification

    qs = Notification.objects.filter(notification_type=notification_type, title=title)
    if since is not None:
        qs = qs.filter(created_at__gte=since)

    ids = set()
    for targets in qs.values_list("target_users", flat=True):
        if isinstance(targets, list):
            for value in targets:
                try:
                    ids.add(int(value))
                except (TypeError, ValueError):
                    continue
    return ids


def create_student_notification(
    student,
    title,
    message,
    notification_type='general',
    sent_by=None,
    priority='medium',
    whatsapp=False,
    email=False,
    email_context=None,
    email_template_name=None,
    attachment=None,
    target_roles=None,
    send_at=None,
    force=False,
    whatsapp_template_name=None,
    whatsapp_template_params=None,
):
    """Create a notification addressed to a single student and fan it out.

    Used by the personalized WhatsApp flows (pending fees, monthly attendance,
    exam marks) where each student has different content, so one Notification
    row per student is needed. ``whatsapp_audience`` is forced to
    ``target_users_only`` so any extra ``target_roles`` kept for in-app
    visibility never receive the student-addressed WhatsApp text.

    ``attachment`` is an optional ``(file_bytes, filename)`` pair; it is saved
    onto the Notification's FileField so a later force-resend (button) carries
    the same file. Returns the created Notification, or ``None`` if the student
    has no linked user account. Never raises on send failures.

    ``whatsapp_template_name`` and ``whatsapp_template_params`` send a
    Meta-approved WhatsApp template instead of free-form text.
    ``whatsapp_template_params`` can be a static list of body parameter strings,
    or a callable ``(student) -> [params]`` for per-student personalization.
    """
    user_id = getattr(student, 'user_id', None)
    if not user_id:
        return None

    from django.utils import timezone
    from notification.models import Notification

    notification = Notification.objects.create(
        title=title,
        message=message,
        notification_type=notification_type,
        priority=priority,
        sent_by=sent_by,
        target_users=[user_id],
        target_roles=target_roles or [],
        whatsapp_audience='target_users_only',
        sent_at=send_at or timezone.now(),
        # Persist up front so the later button-driven send reuses the approved
        # Meta template instead of dropping to free-form text outside the 24h
        # customer-service window. Callables are intentionally not stored.
        whatsapp_template_name=whatsapp_template_name or "",
        whatsapp_template_params=(
            list(whatsapp_template_params)
            if isinstance(whatsapp_template_params, (list, tuple))
            else []
        ),
    )

    if attachment:
        try:
            from django.core.files.base import ContentFile
            data, filename = attachment
            notification.attachment.save(filename, ContentFile(data), save=True)
        except Exception:
            logger.exception(
                "Failed to save attachment for notification %s", notification.pk
            )

    if whatsapp:
        send_whatsapp_auto(
            notification,
            force=force,
            template_name=whatsapp_template_name,
            template_params=whatsapp_template_params,
        )
    if email:
        send_email_auto(
            notification,
            context=email_context,
            template_name=email_template_name,
        )

    return notification


def send_whatsapp_auto(notification, attachment=None, force=False,
                       template_name=None, template_params=None,
                       template_kwargs=None):
    """Best-effort guarded auto-send of a notification over WhatsApp.

    Exactly-once: the underlying send_notification_via_whatsapp claims
    whatsapp_sent_at and dedupe per-recipient, so duplicate triggers from
    different code paths never double-deliver. Never raises.

    ``attachment`` is an optional ``(file_bytes, filename)`` pair that, when
    given, bypasses the notification's FileField so a file generated in-memory
    (e.g. a fee receipt PDF) rides along even if the media disk write failed.
    """
    try:
        from utils.whatsapp import send_notification_via_whatsapp

        result = send_notification_via_whatsapp(
            notification, force=force, attachment=attachment,
            template_name=template_name, template_params=template_params,
            template_kwargs=template_kwargs,
        )
        if not result.get("success"):
            logger.warning(
                "WhatsApp send for notification %s did not succeed: %s",
                notification.pk, result.get("error"),
            )
        return result
    except Exception:
        logger.exception("WhatsApp auto-send failed for notification %s", notification.pk)
        return {"success": False, "error": "whatsapp-auto-send-exception"}


def send_email_auto(notification, attachment=None, context=None, template_name=None):
    """Best-effort guarded auto-send of a notification over email.

    Exactly-once: the underlying send_email_notification claims email_sent_at
    and dedupes per-recipient. Never raises.

    ``attachment`` is an optional ``(filename, file_bytes)`` pair that, when
    given, bypasses the notification's FileField so a file generated in-memory
    (e.g. a fee receipt PDF) rides along even if the media disk write failed.
    ``context`` / ``template_name`` are forwarded to the email renderer.
    """
    try:
        from utils.email import send_email_notification

        result = send_email_notification(
            notification,
            force=False,
            attachment=attachment,
            context=context,
            template_name=template_name,
        )
        if not result.get("success"):
            logger.warning(
                "Email send for notification %s did not succeed: %s",
                notification.pk, result.get("error"),
            )
        return result
    except Exception:
        logger.exception("Email auto-send failed for notification %s", notification.pk)
        return {"success": False, "error": "email-auto-send-exception"}


def resend_whatsapp_forced(notification, attachment=None,
                           template_name=None, template_params=None,
                           template_kwargs=None):
    """Force a WhatsApp re-send to every recipient (button-driven).

    Bypasses the exactly-once guards so an admin re-sending a failed or
    missed notification reaches all recipients again. Never raises.
    """
    try:
        from utils.whatsapp import send_notification_via_whatsapp

        return send_notification_via_whatsapp(
            notification, force=True, attachment=attachment,
            template_name=template_name, template_params=template_params,
            template_kwargs=template_kwargs,
        )
    except Exception:
        logger.exception("WhatsApp forced send failed for notification %s", notification.pk)
        return {"success": False, "error": "whatsapp-forced-send-exception"}