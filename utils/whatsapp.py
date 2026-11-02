import logging
import re

import requests
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

WHATSAPP_API_BASE = "https://graph.facebook.com"


def _api_url(endpoint):
    version = getattr(settings, "WHATSAPP_API_VERSION", "v21.0")
    phone_number_id = getattr(settings, "WHATSAPP_PHONE_NUMBER_ID", "")
    return f"{WHATSAPP_API_BASE}/{version}/{phone_number_id}/{endpoint}"


def _headers():
    token = getattr(settings, "WHATSAPP_ACCESS_TOKEN", "")
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


def _is_configured():
    if not getattr(settings, "WHATSAPP_ACCESS_TOKEN", ""):
        logger.warning("WHATSAPP_ACCESS_TOKEN is not configured.")
        return False
    if not getattr(settings, "WHATSAPP_PHONE_NUMBER_ID", ""):
        logger.warning("WHATSAPP_PHONE_NUMBER_ID is not configured.")
        return False
    return True


def normalize_phone(phone):
    """Normalize an Indian mobile number to E.164 format for the WhatsApp API."""
    if not phone:
        return None
    digits = re.sub(r"[^\d]", "", str(phone))
    if digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if digits.startswith("91") and len(digits) == 12:
        return f"+{digits}"
    if len(digits) == 10 and digits[0] in "6789":
        return f"+91{digits}"
    if re.fullmatch(r"\+?\d{10,15}", str(phone)):
        return f"+{digits}"
    return None


def send_text_message(phone, message):
    """Send a free-form text message via the WhatsApp Cloud API."""
    if not _is_configured():
        return {"success": False, "error": "WhatsApp is not configured"}

    recipient = normalize_phone(phone)
    if not recipient:
        return {"success": False, "error": f"Invalid phone number: {phone}"}

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient,
        "type": "text",
        "text": {"preview_url": False, "body": message},
    }

    try:
        response = requests.post(_api_url("messages"), headers=_headers(), json=payload, timeout=30)
        data = response.json()
        if response.status_code >= 200 and response.status_code < 300 and data.get("messages"):
            return {
                "success": True,
                "message_id": data["messages"][0]["id"],
                "status": data["messages"][0].get("message_status") or data["messages"][0].get("status") or "sent",
                "recipient": recipient,
            }
        return {"success": False, "error": data.get("error", {}).get("message", "Unknown error"), "response": data}
    except requests.RequestException as exc:
        logger.error("WhatsApp text message request failed for %s: %s", recipient, exc)
        return {"success": False, "error": str(exc)}


IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}


def _media_kind(filename):
    """Return (kind, mime) for a filename: ('image', 'image/png') or
    ('document', 'application/pdf')."""
    name = (filename or "").rsplit('/', 1)[-1].rsplit('\\', 1)[-1]
    extension = f".{name.rsplit('.', 1)[-1].lower()}" if '.' in name else ""
    if extension in IMAGE_EXTENSIONS:
        mime = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.webp': 'image/webp',
        }[extension]
        return "image", mime
    return "document", "application/pdf"


def _upload_media(file_bytes, filename, mime="application/pdf"):
    """Upload a media file to the WhatsApp Cloud API and return its media id."""
    if not _is_configured():
        return {"success": False, "error": "WhatsApp is not configured"}
    try:
        response = requests.post(
            _api_url("media"),
            headers={"Authorization": _headers().get("Authorization", "")},
            data={"messaging_product": "whatsapp", "type": mime},
            files={"file": (filename, file_bytes, mime)},
            timeout=60,
        )
        data = response.json()
        if response.status_code >= 200 and response.status_code < 300 and data.get("id"):
            return {"success": True, "media_id": data["id"]}
        return {"success": False, "error": data.get("error", {}).get("message", "Unknown error"), "response": data}
    except requests.RequestException as exc:
        logger.error("WhatsApp media upload failed for %s: %s", filename, exc)
        return {"success": False, "error": str(exc)}


def _load_attachment(notification):
    """Return (file_bytes, filename) for a notification's attachment, or None."""
    field = getattr(notification, "attachment", None)
    if not field:
        return None
    try:
        with field.open("rb") as fh:
            data = fh.read()
        filename = field.name.rsplit("/", 1)[-1]
        return data, filename
    except Exception as exc:
        logger.error("Failed to read attachment for notification %s: %s", notification.id, exc)
        return None


def send_document_message(phone, media_id, filename, caption):
    """Send a WhatsApp document (PDF/image) message via the Cloud API."""
    if not _is_configured():
        return {"success": False, "error": "WhatsApp is not configured"}

    recipient = normalize_phone(phone)
    if not recipient:
        return {"success": False, "error": f"Invalid phone number: {phone}"}

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient,
        "type": "document",
        "document": {"id": media_id, "filename": filename, "caption": caption},
    }

    try:
        response = requests.post(_api_url("messages"), headers=_headers(), json=payload, timeout=30)
        data = response.json()
        if response.status_code >= 200 and response.status_code < 300 and data.get("messages"):
            return {
                "success": True,
                "message_id": data["messages"][0]["id"],
                "status": data["messages"][0].get("message_status") or data["messages"][0].get("status") or "sent",
                "recipient": recipient,
            }
        return {"success": False, "error": data.get("error", {}).get("message", "Unknown error"), "response": data}
    except requests.RequestException as exc:
        logger.error("WhatsApp document message request failed for %s: %s", recipient, exc)
        return {"success": False, "error": str(exc)}


def send_image_message(phone, media_id, caption=""):
    """Send a WhatsApp image message via the Cloud API (renders inline)."""
    if not _is_configured():
        return {"success": False, "error": "WhatsApp is not configured"}

    recipient = normalize_phone(phone)
    if not recipient:
        return {"success": False, "error": f"Invalid phone number: {phone}"}

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient,
        "type": "image",
        "image": {"id": media_id, "caption": caption},
    }

    try:
        response = requests.post(_api_url("messages"), headers=_headers(), json=payload, timeout=30)
        data = response.json()
        if response.status_code >= 200 and response.status_code < 300 and data.get("messages"):
            return {
                "success": True,
                "message_id": data["messages"][0]["id"],
                "status": data["messages"][0].get("message_status") or data["messages"][0].get("status") or "sent",
                "recipient": recipient,
            }
        return {"success": False, "error": data.get("error", {}).get("message", "Unknown error"), "response": data}
    except requests.RequestException as exc:
        logger.error("WhatsApp image message request failed for %s: %s", recipient, exc)
        return {"success": False, "error": str(exc)}


def send_whatsapp_template(phone, template_name, params=None, language_code="en",
                          header_image_url=None, header_document_url=None,
                          header_text=None, header_media_id=None):
    """Send a WhatsApp template message - simple, no DB setup required.

    Supports optional header media for templates with IMAGE/DOCUMENT/TEXT headers.
    """
    components = []

    # Header component (for templates with media/text headers)
    if header_image_url or (header_media_id and not header_document_url):
        media_obj = {"link": header_image_url} if header_image_url else {"id": header_media_id}
        components.append({
            "type": "header",
            "parameters": [{"type": "image", "image": media_obj}],
        })
    elif header_document_url or (header_media_id and header_document_url):
        media_obj = {"link": header_document_url} if header_document_url else {"id": header_media_id}
        components.append({
            "type": "header",
            "parameters": [{"type": "document", "document": media_obj}],
        })
    elif header_text:
        components.append({
            "type": "header",
            "parameters": [{"type": "text", "text": str(header_text)}],
        })

    # Body component
    if params:
        components.append({
            "type": "body",
            "parameters": [{"type": "text", "text": str(p)} for p in params],
        })

    return send_template_message(phone, template_name, language_code, components if components else None)


def get_whatsapp_template(name):
    """Resolve an active WhatsAppTemplate by name (institution-aware). Falls back gracefully."""
    try:
        from notification.models import WhatsAppTemplate
        return WhatsAppTemplate.objects.filter(name=name, is_active=True).first()
    except Exception:
        return None


def send_whatsapp_template_or_text(phone, template_name=None, params=None, fallback_text=None,
                                  language_code="en", components=None):
    """Send a template message if configured, else fall back to free-form text."""
    if template_name:
        result = send_template_message(phone, template_name, language_code, components)
        if components is None and (params or []):
            comps = [{"type": "body", "parameters": [{"type": "text", "text": str(p)} for p in (params or [])]}]
            result = send_template_message(phone, template_name, language_code, comps)
        if result.get("success"):
            return result
    if fallback_text:
        return send_text_message(phone, fallback_text)
    return {"success": False, "error": "No template or fallback text"}
def send_template_message(phone, template_name, language_code="en", components=None):
    """Send an approved template message via the WhatsApp Cloud API."""
    if not _is_configured():
        return {"success": False, "error": "WhatsApp is not configured"}

    recipient = normalize_phone(phone)
    if not recipient:
        return {"success": False, "error": f"Invalid phone number: {phone}"}

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language_code},
        },
    }
    if components:
        payload["template"]["components"] = components

    try:
        response = requests.post(_api_url("messages"), headers=_headers(), json=payload, timeout=30)
        data = response.json()
        if response.status_code >= 200 and response.status_code < 300 and data.get("messages"):
            return {
                "success": True,
                "message_id": data["messages"][0]["id"],
                "status": data["messages"][0].get("message_status") or data["messages"][0].get("status") or "sent",
                "recipient": recipient,
            }
        return {"success": False, "error": data.get("error", {}).get("message", "Unknown error"), "response": data}
    except requests.RequestException as exc:
        logger.error("WhatsApp template message request failed for %s: %s", recipient, exc)
        return {"success": False, "error": str(exc)}


def get_user_phone(user):
    """Best-effort phone resolution for a recipient.

    Checks, in order: the account's phone, the student profile's phone,
    the employee profile's phone, and finally (for students) parent info
    guardian/father/mother numbers.
    """
    account_phone = getattr(user, "phone", "") or ""
    if account_phone.strip():
        return account_phone.strip()

    student = getattr(user, "student_profile", None)
    if student is not None:
        student_phone = getattr(student, "phone", "") or ""
        if student_phone.strip():
            return student_phone.strip()

    employee = getattr(user, "employee_profile", None)
    if employee is not None:
        employee_phone = getattr(employee, "phone", "") or ""
        if employee_phone.strip():
            return employee_phone.strip()

    if student is not None:
        parent_info = getattr(student, "parent_info", None)
        if parent_info is not None:
            for field in ("guardian_phone", "father_phone", "mother_phone"):
                value = getattr(parent_info, field, "") or ""
                if value.strip():
                    return value.strip()

    return None


def _dedupe_by_phone(users):
    """Keep only one recipient per phone number (first match wins).

    Students without a mobile fall back to a parent's number in
    ``get_user_phone``, so several accounts can share one inbox. Without this
    the fan-out would deliver the same notification once per account to the
    same phone. Recipients without any phone are kept so the caller still logs
    them as failed (rather than silently dropping them).
    """
    seen = set()
    unique = []
    for user in users:
        phone = get_user_phone(user)
        if not phone:
            unique.append(user)
            continue
        key = normalize_phone(phone) or str(phone).strip()
        if key in seen:
            continue
        seen.add(key)
        unique.append(user)
    return unique


def resolve_notification_users(notification):
    from utils.audience import resolve_users_for_targets

    if notification.notification_type == 'event':
        return list(
            resolve_users_for_targets(
                institution=getattr(notification, 'institution', None),
                is_global=False,
                target_users=notification.target_users or [],
            )
        )

    return list(
        resolve_users_for_targets(
            institution=getattr(notification, 'institution', None),
            is_global=notification.is_global,
            target_users=notification.target_users or [],
            target_roles=notification.target_roles or [],
            target_departments=notification.target_departments or [],
            target_sections=notification.target_sections or [],
        )
    )


def send_notification_via_whatsapp(notification, force=False, attachment=None):
    """
    Send a notification to all resolved recipients over WhatsApp as free-form text.

    Auto-sends are exactly-once: the notification's ``whatsapp_sent_at`` is
    claimed before any fan-out, and recipients who already have a successful
    WhatsAppMessage row for this notification are skipped, so repeated calls
    from different code paths (create + publish, list auto-send + resend,
    duplicate requests) can never double-deliver to the same user.

    Pass ``force=True`` for explicit button-driven re-sends
    (e.g. ``/notifications/<pk>/send-whatsapp/``), which intentionally bypass
    both guards and re-send to every recipient.

    ``attachment`` is an optional ``(file_bytes, filename)`` pair to attach
    as a WhatsApp document, bypassing the notification's FileField. This lets
    callers that generate a file in-memory (e.g. the fee receipt PDF) carry it
    on the message even when the media disk write failed on the host, so a
    media-dir permission/disk failure can no longer silently strip the receipt.
    When ``None``, the notification's ``attachment`` FileField is used.

    Note: Meta requires an approved template message for the first contact with a
    recipient outside the 24-hour customer-service window. Use the template helpers
    (send_template_message) for that scenario; this helper is best used for
    notifications within the 24-hour window.
    """
    if not getattr(settings, "WHATSAPP_AUTO_SEND", True):
        return {"success": False, "error": "WhatsApp auto-send is disabled"}
    if not _is_configured():
        return {"success": False, "error": "WhatsApp is not configured"}

    if not notification.pk:
        logger.warning("Notification has no id (deleted or unsaved); skipping WhatsApp send")
        return {"success": False, "error": "Notification no longer exists"}

    from notification.models import Notification as NotificationModel
    from notification.models import WhatsAppMessage

    if not NotificationModel._base_manager.filter(pk=notification.pk).exists():
        logger.warning("Notification %s no longer exists; skipping WhatsApp send", notification.pk)
        return {"success": False, "error": "Notification no longer exists"}

    if not force:
        # Exactly-once claim: try to stamp the notification as WhatsApp-sent.
        # Only one concurrent fan-out wins; losers skip cleanly.
        claimed = NotificationModel._base_manager.filter(
            pk=notification.pk, whatsapp_sent_at__isnull=True
        ).update(whatsapp_sent_at=timezone.now())
        if not claimed:
            return {"success": True, "skipped": True, "total": 0, "sent": 0,
                    "details": [], "error": "", "message": "already-sent"}

    recipients = resolve_notification_users(notification)
    # Student-addressed notifications also target admin roles for in-app
    # visibility; when whatsapp_audience is 'target_users_only' those extra
    # roles must not receive the personalized WhatsApp text.
    if getattr(notification, "whatsapp_audience", "all_targets") == "target_users_only":
        allowed = set(notification.target_users or [])
        recipients = [u for u in recipients if u.id in allowed]

    # Several recipients can resolve to the same phone (students without a
    # mobile fall back to a parent's number, so siblings share one inbox).
    # Collapse them so one send never delivers the same message twice to a
    # single number.
    recipients = _dedupe_by_phone(recipients)

    body = f"{notification.title}\n\n{notification.message}"

    if not recipients:
        # Persist a failed log row so silent drops are visible to admins.
        try:
            WhatsAppMessage.objects.create(
                notification=notification,
                recipient=None,
                phone="",
                direction="outbound",
                message_type="text",
                message_body=body,
                status="failed",
                message_id="",
                error_detail="No recipients with phone numbers found",
            )
        except Exception as exc:
            logger.error("Failed to log WhatsApp failure for notification %s: %s", notification.id, exc)
        return {"success": False, "error": "No recipients with phone numbers found"}

    if not force:
        # Per-recipient dedupe: drop users who already have a successful
        # outbound message for this notification (e.g. a re-send racing us).
        already_sent = set(
            WhatsAppMessage.objects.filter(
                notification_id=notification.pk,
                recipient_id__isnull=False,
                direction="outbound",
                status__in=["sent", "delivered", "read"],
            ).values_list("recipient_id", flat=True)
        )
        recipients = [u for u in recipients if u.id not in already_sent]
        if not recipients:
            return {"success": True, "skipped": True, "total": 0, "sent": 0,
                    "details": [], "error": "", "message": "already-sent"}

    # When the notification carries a file (e.g. a receipt PDF), attach it as
    # a WhatsApp document. The media upload happens once per send.
    # An in-memory ``attachment`` overrides the stored FileField so generated
    # files ride along even if the media disk write failed on the host.
    if attachment:
        attachment_data, attachment_filename = attachment
    else:
        stored = _load_attachment(notification)
        attachment_data = stored[0] if stored else None
        attachment_filename = stored[1] if stored else ""
    media_id = None
    upload_error = ""
    media_kind = "document"
    if attachment_data:
        media_kind, media_mime = _media_kind(attachment_filename)
        upload = _upload_media(attachment_data, attachment_filename, media_mime)
        if upload.get("success"):
            media_id = upload["media_id"]
        else:
            upload_error = upload.get("error") or "media upload failed"
            logger.error(
                "WhatsApp media upload failed for notification %s (%s); falling back to text",
                notification.id, upload_error,
            )

    from utils.notify import run_parallel

    def _send_one(user):
        try:
            phone = get_user_phone(user)
            if not phone:
                return {"user_id": user.id, "phone": "", "success": False,
                        "error": "No phone number on user profile"}
            used_type = "text"
            # Exactly one message per recipient: when an attachment is available
            # send it with the body as its caption, otherwise send plain text.
            # Text is only used as a fallback if the media send fails, so a
            # notification carrying an attachment never reaches a recipient twice.
            if media_id:
                if media_kind == "image":
                    result = send_image_message(phone, media_id, body)
                else:
                    result = send_document_message(phone, media_id, attachment_filename, body)
                if result.get("success"):
                    used_type = media_kind
                else:
                    logger.warning(
                        "WhatsApp %s send failed for notification %s to %s (%s); falling back to text",
                        media_kind, notification.id, phone, result.get("error"),
                    )
                    result = send_text_message(phone, body)
                    used_type = "text"
            else:
                result = send_text_message(phone, body)
            error_detail = result.get("error") or ""
            if upload_error:
                error_detail = f"attachment upload failed: {upload_error}" + (f"; {error_detail}" if error_detail else "")
            try:
                WhatsAppMessage.objects.create(
                    notification=notification,
                    recipient=user,
                    phone=result.get("recipient") or normalize_phone(phone) or "",
                    message_type=used_type,
                    direction="outbound",
                    message_body=body,
                    status=result.get("status") or ("sent" if result["success"] else "failed"),
                    message_id=result.get("message_id") or "",
                    error_detail=error_detail,
                )
            except Exception as exc:
                logger.error(
                    "Failed to log WhatsApp message for notification %s, user %s: %s",
                    notification.id, user.id, exc,
                )
            return {"user_id": user.id, "phone": phone, **result}
        except Exception as exc:
            logger.exception("WhatsApp send failed for user %s", getattr(user, "id", None))
            return {"user_id": getattr(user, "id", None), "phone": "",
                    "success": False, "error": str(exc)}

    # Fan out concurrently so a notification addressed to a whole section (e.g.
    # the timetable message) does not serialize one Meta Graph call per student.
    institution = getattr(notification, "institution", None)
    raw_results = run_parallel(institution, [lambda u=u: _send_one(u) for u in recipients])
    results = [
        r if r is not None else {"user_id": None, "phone": "", "success": False, "error": "send failed"}
        for r in raw_results
    ]

    successes = sum(1 for r in results if r.get("success"))
    return {"success": True, "total": len(results), "sent": successes, "details": results}


def process_whatsapp_payload(payload):
    """Process an incoming webhook payload from Meta and log any messages.

    Handles both inbound messages (``messages``) and outbound delivery
    updates (``statuses``). Status updates are matched back to the outbound
    ``WhatsAppMessage`` row by its stored ``message_id`` and stored on the
    same row so the real ``delivered``/``failed`` outcome is visible to admins.
    """
    from notification.models import WhatsAppMessage

    entries = payload.get("entry", [])
    processed = []

    for entry in entries:
        for change in entry.get("changes", []):
            value = change.get("value", {})

            for status in value.get("statuses", []):
                message_id = status.get("id") or ""
                new_status = status.get("status") or ""
                recipient_id = status.get("recipient_id") or ""
                error_text = ""
                for err in status.get("errors") or []:
                    error_text = err.get("message") or f"Error code {err.get('code')}"
                    break
                try:
                    row = WhatsAppMessage.objects.filter(message_id=message_id).order_by("-id").first()
                    if row is None:
                        WhatsAppMessage.objects.create(
                            recipient=None,
                            phone=recipient_id,
                            message_type="text",
                            direction="outbound",
                            message_body="",
                            status=new_status or "delivered",
                            message_id=message_id,
                            error_detail=error_text or "Delivery update received for unknown message",
                            inbound_metadata={"status": new_status},
                        )
                        processed.append(
                            {"message_id": message_id, "status": new_status, "matched": False, "error": error_text}
                        )
                        continue
                    row.status = new_status or row.status
                    if error_text:
                        row.error_detail = error_text
                    row.inbound_metadata = {"status": new_status, "recipient_id": recipient_id}
                    row.save(update_fields=["status", "error_detail", "inbound_metadata"])
                    processed.append(
                        {"message_id": message_id, "status": new_status, "matched": True, "error": error_text}
                    )
                except Exception as exc:
                    logger.error("Failed to process WhatsApp status update %s: %s", message_id, exc)

            for contact in value.get("contacts", []):
                phone = contact.get("wa_id")
                for message in value.get("messages", []):
                    body = ""
                    msg_type = message.get("type", "unknown")
                    if msg_type == "text":
                        body = message.get("text", {}).get("body", "")
                    elif msg_type in ("image", "video", "audio", "document"):
                        body = message.get(msg_type, {}).get("caption", "") or f"[{msg_type} attachment received]"
                    else:
                        body = f"[{msg_type} message received]"

                    try:
                        WhatsAppMessage.objects.create(
                            recipient=None,
                            phone=phone or contact.get("phone_metadata", {}).get("display_phone", ""),
                            message_type=msg_type,
                            direction="inbound",
                            message_body=body,
                            status="received",
                            message_id=message.get("id") or "",
                            inbound_metadata={
                                "profile_name": contact.get("profile", {}).get("name"),
                                "timestamp": message.get("timestamp"),
                                "from": message.get("from"),
                            },
                        )
                    except Exception as exc:
                        logger.error("Failed to log inbound WhatsApp message: %s", exc)
                    processed.append({"from": phone, "type": msg_type, "body": body, "message_id": message.get("id")})

    return processed


def verify_webhook(hub_mode, hub_verify_token, hub_challenge):
    """Verify a Meta webhook subscription request, returning the challenge or None."""
    expected_token = getattr(settings, "WHATSAPP_VERIFY_TOKEN", "")
    if hub_mode == "subscribe" and expected_token and hub_verify_token == expected_token:
        return hub_challenge
    return None