import hashlib
import hmac
import logging

from django.conf import settings
from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework.response import Response
from rest_framework.status import HTTP_403_FORBIDDEN, HTTP_400_BAD_REQUEST
from rest_framework.views import APIView

from utils.whatsapp import verify_webhook, process_whatsapp_payload

logger = logging.getLogger(__name__)


def _verify_signature(request):
    """Verify the X-Hub-Signature-256 header using the WhatsApp app secret."""
    app_secret = getattr(settings, "WHATSAPP_APP_SECRET", "")
    if not app_secret:
        return True
    signature = request.headers.get("X-Hub-Signature-256", "")
    if not signature.startswith("sha256="):
        return False
    expected = hmac.new(
        app_secret.encode("utf-8"),
        request.body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(signature[7:], expected)


class WebhookVerifyView(APIView):
    """GET endpoint Meta calls to verify a webhook subscription."""
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge")
        result = verify_webhook(mode, token, challenge)
        if result is not None:
            return HttpResponse(challenge, content_type="text/plain")
        return HttpResponse("Verification failed", status=HTTP_403_FORBIDDEN)


class WebhookMessageView(APIView):
    """POST endpoint Meta uses to deliver incoming WhatsApp messages and status updates."""
    authentication_classes = []
    permission_classes = []

    @method_decorator(csrf_exempt)
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)

    def post(self, request):
        if not _verify_signature(request):
            return Response({"error": "Invalid signature"}, status=HTTP_403_FORBIDDEN)

        payload = request.data
        if not isinstance(payload, dict) or not payload.get("entry"):
            return Response({"error": "Invalid payload"}, status=HTTP_400_BAD_REQUEST)

        try:
            processed = process_whatsapp_payload(payload)
            logger.info("Processed %d inbound WhatsApp messages", len(processed))
        except Exception as exc:
            logger.exception("Failed to process WhatsApp webhook payload: %s", exc)
            return Response({"error": str(exc)}, status=HTTP_400_BAD_REQUEST)

        return Response({"status": "received", "processed": processed})