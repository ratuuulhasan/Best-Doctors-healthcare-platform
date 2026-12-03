import hashlib
import hmac
import json
import os
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from directory.contact import phone_digits
from django.core.exceptions import ValidationError
from .models import BookingDelivery


def send_request_template(booking):
    # This recipient is the platform's opted-in business support contact.
    recipient = os.getenv("WHATSAPP_BOOKING_RECIPIENT", "")
    template = os.getenv("WHATSAPP_BOOKING_TEMPLATE", "")
    token = os.getenv("WHATSAPP_API_TOKEN", "")
    phone_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    if not all((recipient, template, token, phone_id, os.getenv("WHATSAPP_APP_SECRET"),
                os.getenv("WHATSAPP_VERIFY_TOKEN"))) or os.getenv("WHATSAPP_RECIPIENT_OPT_IN") != "1":
        return
    row, created = BookingDelivery.objects.get_or_create(appointment=booking)
    if not created:
        return
    try:
        recipient = phone_digits(recipient)
        stamp = timezone.localtime(booking.start)
        params = [str(booking.chamber.doctor), stamp.strftime("%d/%m/%Y"), stamp.strftime("%H:%M"),
                  str(booking.chamber), booking.reference.hex[:12].upper()]
        payload = {"messaging_product": "whatsapp", "to":recipient, "type":"template",
                   "template":{"name":template, "language":{"code":os.getenv("WHATSAPP_TEMPLATE_LANGUAGE", "bn")},
                   "components":[{"type":"body", "parameters":[{"type":"text", "text":v} for v in params]}]}}
        endpoint = "https://graph.facebook.com/{}/{}/messages".format(os.getenv("WHATSAPP_API_VERSION", "v21.0"), phone_id)
        req = Request(endpoint, data=json.dumps(payload).encode(), headers={"Authorization":"Bearer "+token,
                      "Content-Type":"application/json"}, method="POST")
        with urlopen(req, timeout=8) as response:
            row.provider_id = json.load(response)["messages"][0]["id"]
        row.state = "accepted"
    except (URLError, TimeoutError, ValueError, KeyError, IndexError, ValidationError):
        row.state = "failed"
    row.save(update_fields=["provider_id", "state"])


@csrf_exempt
@require_http_methods(["GET", "POST"])
def webhook(request):
    if request.method == "GET":
        token = os.getenv("WHATSAPP_VERIFY_TOKEN", "")
        if token and request.GET.get("hub.mode") == "subscribe" and hmac.compare_digest(
                token.encode(), request.GET.get("hub.verify_token", "").encode()):
            return HttpResponse(request.GET.get("hub.challenge", ""), content_type="text/plain")
        return HttpResponse(status=403)
    secret = os.getenv("WHATSAPP_APP_SECRET", "")
    if not secret:
        return HttpResponse(status=403)
    expected = "sha256=" + hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), request.headers.get("X-Hub-Signature-256", "").encode()):
        return HttpResponse(status=403)
    previous = {"sent": ["accepted"], "delivered":["accepted","sent"], "read":["accepted","sent","delivered"],
                "failed":["accepted","sent"]}
    try:
        for entry in json.loads(request.body)["entry"]:
            for change in entry["changes"]:
                for status in change["value"].get("statuses", []):
                    state = status["status"]
                    if state in previous and status.get("id"):
                        BookingDelivery.objects.filter(provider_id=status["id"], state__in=previous[state]).update(state=state)
    except (TypeError, ValueError, KeyError, AttributeError):
        return HttpResponse(status=400)
    return HttpResponse(status=200)
