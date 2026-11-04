"""Diagnose the WhatsApp Cloud API configuration and send test messages.

Run on the same machine that hosts the ERP so it reads the very environment
variables the app uses:

    # 1. Config + token check only (sends nothing, costs nothing):
    python manage.py whatsapp_test +919876543210

    # 2. Send a free-form text (works only inside the 24-hour customer window):
    python manage.py whatsapp_test +919876543210 --message "test from ERP"

    # 3. Send an approved template (works outside the 24h window):
    python manage.py whatsapp_test +919876543210 \
        --template fee_due_reminder --param "Name" --param "Tuition" \
        --param "Rs 5000" --param "2026-11-10"

    # 4. Same, with an explicit template language and a header image:
    python manage.py whatsapp_test +919876543210 \
        --template timetable_published --image-id 1234567890 --language en
"""
from pprint import pformat

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from utils.whatsapp import (
    WHATSAPP_API_BASE,
    _headers,
    normalize_phone,
    send_text_message,
    send_whatsapp_template,
)


HINTS = {
    190: (
        "OAuthException 190 - the access token is expired, revoked or invalid. "
        "Dashboard tokens are temporary (24h). Create a permanent token: "
        "Meta Business Settings > System Users > generate token with "
        "'whatsapp_business_messaging', add 'whatsapp_business_management' too."
    ),
    131026: (
        "131026 - the recipient phone number is not on WhatsApp, or the app is "
        "in Development mode and the number is not in the test-recipient "
        "allow-list (Meta App > WhatsApp > API Setup > 'To')."
    ),
    131047: (
        "131047 - outside the 24-hour customer service window for free-form "
        "text. Use an approved template (pass --template) instead."
    ),
    131030: (
        "131030 - recipient phone number does not allow such a message "
        "(marketing/opt-out)."
    ),
    132000: (
        "132000 - template parameter mismatch: count/order of --param values "
        "must match the approved template exactly."
    ),
    132001: (
        "132001 - template name does not exist for this WhatsApp account. "
        "Check the template name and its approved language (try --language en_US)."
    ),
    132005: (
        "132005 - the template with this name does not exist for the requested "
        "language. Try the locale the template was approved in, e.g. en_US."
    ),
    470: "470 - permission error: token lacks the required WhatsApp scopes.",
    400: "400 - bad request: check payload parameters.",
}


class Command(BaseCommand):
    help = (
        "Verify WhatsApp Cloud API configuration, optionally send a test "
        "text or approved template message, and explain any error returned "
        "by Meta. Read-only until --message or --template is supplied."
    )

    def add_arguments(self, parser):
        parser.add_argument("phone", help="Recipient number, any formats: 9876543210, +919876543210")
        parser.add_argument("--message", help="Free-form text to send (requires an open 24h window).")
        parser.add_argument("--template", help="Name of a Meta-approved template to send.")
        parser.add_argument(
            "--param", action="append", default=[],
            help="Template body parameter; repeat for each, in approved order.",
        )
        parser.add_argument("--language", default="en", help="Template language code (default: en).")
        parser.add_argument("--image-id", help="Media ID for a template IMAGE header (e.g. timetable_published).")
        parser.add_argument("--document-id", help="Media ID for a template DOCUMENT header instead of image.")

    def handle(self, *args, **options):
        self._print_config_summary()

        phone = normalize_phone(options["phone"])
        if not phone:
            raise CommandError(f"Could not normalize phone number: {options['phone']}")
        self.stdout.write(f"Recipient normalized: {phone}")

        self._check_number_profile()

        template_name = options["template"]
        message_text = options["message"]

        if template_name:
            self.stdout.write(f"Sending template '{template_name}' ({options['language']})...")
            result = send_whatsapp_template(
                phone=phone,
                template_name=template_name,
                params=options["param"] or None,
                language_code=options["language"],
                header_media_id=options["image_id"] or options["document_id"],
                header_document_url=bool(options["document_id"]),
            )
        elif message_text:
            self.stdout.write("Sending free-form text...")
            result = send_text_message(phone, message_text)
        else:
            self._finish_config_only()
            return

        self._report_send(result)

    # ------------------------------------------------------------------
    def _print_config_summary(self):
        token = settings.WHATSAPP_ACCESS_TOKEN or ""
        phone_id = settings.WHATSAPP_PHONE_NUMBER_ID or ""
        masked = ""
        if token:
            masked = f"{token[:6]}...{token[-4:]} ({len(token)} chars)"
        else:
            self.stdout.write(self.style.ERROR("WHATSAPP_ACCESS_TOKEN is NOT SET"))

        self.stdout.write(self.style.SUCCESS("WhatsApp configuration summary"))
        self.stdout.write(f"  API version:          {settings.WHATSAPP_API_VERSION}")
        if not phone_id:
            self.stdout.write(self.style.ERROR("  WHATSAPP_PHONE_NUMBER_ID is NOT SET"))
        else:
            self.stdout.write(f"  Phone number ID:      {phone_id}")
        self.stdout.write(f"  Access token:         {masked or '-'}")
        self.stdout.write(f"  Business account ID:  {settings.WHATSAPP_BUSINESS_ACCOUNT_ID or '-'}")
        self.stdout.write(f"  Verify token set:     {bool(settings.WHATSAPP_VERIFY_TOKEN)}")
        self.stdout.write(f"  App secret set:       {bool(settings.WHATSAPP_APP_SECRET)}")
        self.stdout.write(f"  Auto-send:            {settings.WHATSAPP_AUTO_SEND}")
        if settings.WHATSAPP_API_VERSION.startswith(("v15", "v16", "v17", "v18", "v19", "v20")):
            self.stdout.write(self.style.WARNING(
                f"  API version {settings.WHATSAPP_API_VERSION} is deprecated by Meta - "
                "set WHATSAPP_API_VERSION to v21.0 or newer; messages on sunset "
                "versions are ACCEPTED but dropped before delivery."
            ))

    def _check_number_profile(self):
        """GET the phone-number profile: validates both token and phone ID."""
        self.stdout.write("Checking token + phone number with Meta...")
        try:
            response = requests.get(
                f"{WHATSAPP_API_BASE}/{settings.WHATSAPP_API_VERSION}"
                f"/{settings.WHATSAPP_PHONE_NUMBER_ID}",
                params={"fields": "verified_name,display_phone_number,quality_rating"},
                headers=_headers(),
                timeout=30,
            )
        except requests.RequestException as exc:
            raise CommandError(f"Network error reaching Meta: {exc}")

        try:
            data = response.json()
        except ValueError:
            data = {"raw": response.text[:500]}

        if 200 <= response.status_code < 300:
            self.stdout.write(self.style.SUCCESS("  Token works, phone number reachable:"))
            self.stdout.write("    " + pformat(data, width=100))
            return

        error = data.get("error", {}) if isinstance(data, dict) else {}
        code = error.get("code")
        hint = HINTS.get(code, "")
        self.stdout.write(self.style.ERROR(
            f"  Graph API rejected the check (HTTP {response.status_code}):"
        ))
        self.stdout.write("    " + pformat(error or data, width=100))
        if hint:
            self.stdout.write(self.style.WARNING(f"    Hint: {hint}"))
        raise CommandError("Token/phone-number check failed; fix the configuration above first.")

    def _finish_config_only(self):
        self.stdout.write(self.style.SUCCESS(
            "Config check passed. Pass --message \"...\" (24h-window text) or "
            "--template name [--param ...] to send a real test message."
        ))

    def _report_send(self, result):
        if result.get("success"):
            self.stdout.write(self.style.SUCCESS(
                f"  Accepted by Meta: message_id={result.get('message_id')} "
                f"status={result.get('status')} recipient={result.get('recipient')}"
            ))
            self.stdout.write(
                "  'Accepted' means Meta passed it to WhatsApp delivery. If it "
                "still does not arrive within a few minutes, check Meta App "
                "> WhatsApp > Message logs for the delivery status of this "
                "message id, and confirm the webhook subscription so failures "
                "appear in the ERP's WhatsApp Messages page."
            )
            return

        response = result.get("response") or {}
        code = None
        if isinstance(response, dict):
            error = response.get("error") or {}
            code = error.get("code") if isinstance(error, dict) else None
            if code is None and response.get("messages"):
                for status_error in response["messages"][0].get("errors", []) or []:
                    code = status_error.get("code")
                    break

        self.stdout.write(self.style.ERROR(f"  FAILED: {result.get('error')}"))
        if response:
            self.stdout.write("  Raw Meta response:")
            self.stdout.write("    " + pformat(response, width=100))
        hint = HINTS.get(code, "")
        if hint:
            self.stdout.write(self.style.WARNING(f"  Hint: {hint}"))
        else:
            self.stdout.write(self.style.WARNING(
                "  Look up this error at https://developers.facebook.com/docs/whatsapp/cloud-api/support/error-codes"
            ))
