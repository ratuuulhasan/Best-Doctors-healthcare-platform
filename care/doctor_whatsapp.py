"""Transactional outbox for the first doctor notification, processed by notify_patients."""
import hashlib
import hmac
import json
import os
import re
from datetime import timedelta
from http.client import HTTPSConnection

from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from directory.contact import phone_digits
from .models import NotificationDelivery


def destination(doctor):
    try:
        digits = phone_digits(doctor.whatsapp)
    except ValidationError:
        return "", ""
    if digits.startswith("880") and not re.fullmatch(r"8801[3-9][0-9]{8}", digits):
        return "", ""
    number = "+" + digits
    key = salted_hmac("booking-wa", f"{doctor.pk}:{doctor.owner_id}:{number}", algorithm="sha256")
    return number, key.hexdigest()


def eligible(doctor, user):
    if doctor.owner_id != user.pk or not user.is_active or user.role != "doctor":
        return "", "", "Doctor account unavailable."
    number, key = destination(doctor)
    if not number:
        return "", "", "Missing or invalid doctor WhatsApp number."
    prefs = getattr(user, "notificationpreference", None)
    if not prefs or not prefs.whatsapp or prefs.booking_consent != key:
        return "", "", "Doctor WhatsApp consent required."
    return number, key, ""


def enabled():
    return os.getenv("WHATSAPP_ENABLED", "").lower() in ("1", "true", "yes", "on")


def prepare(job, booking):
    job.doctor_booking = booking
    _, job.recipient_key, job.error = eligible(booking.chamber.doctor, job.notification.user)
    if not enabled():
        job.error = "Doctor WhatsApp disabled."
    if job.error:
        job.status = "skipped"


def payload(booking, number, language, name):
    doctor = booking.chamber.doctor
    start = timezone.localtime(booking.start)
    label = doctor.name_bn if language == "bn" and doctor.name_bn else doctor.name
    values = [label, str(booking.pk), start.strftime("%d-%m-%Y"), start.strftime("%H:%M"), booking.chamber.name]
    return {
        "messaging_product": "whatsapp", "to": number[1:], "type": "template",
        "template": {
            "name": name, "language": {"code": language},
            "components": [{"type": "body", "parameters": [
                {"type": "text", "text": " ".join(value.split())} for value in values
            ]}],
        },
    }


def send(data, token, sender, version):
    # No redirects or automatic POST retries. A lost acknowledgement is ambiguous.
    conn = HTTPSConnection("graph.facebook.com", timeout=8)
    try:
        conn.request("POST", f"/{version}/{sender}/messages", json.dumps(data).encode(),
                     {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status == 429 or 500 <= response.status < 600:
            return "retry", "", response.status
        if not 200 <= response.status < 300:
            return "failed", "", response.status
        message_id = json.loads(response.read(65536))["messages"][0]["id"]
        if isinstance(message_id, str) and message_id.startswith("wamid.") and len(message_id) <= 255:
            return "submitted", message_id, response.status
        return "unknown", "", response.status
    finally:
        conn.close()


def submit(row):
    booking = row.doctor_booking
    user = row.notification.user
    number, key, error = eligible(booking.chamber.doctor, user)
    jobs = NotificationDelivery.objects.filter(pk=row.pk, status="sending")
    if not enabled() or error or key != row.recipient_key or booking.status not in ("confirmed", "pending"):
        jobs.update(status="skipped", error=error or "Disabled, changed recipient or inactive booking.", updated=timezone.now())
        return
    token = os.getenv("WHATSAPP_ACCESS_TOKEN") or os.getenv("WHATSAPP_API_TOKEN")
    sender = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    version = os.getenv("WHATSAPP_API_VERSION", "")
    name = os.getenv("WHATSAPP_TEMPLATE_NAME", "")
    if not (token and re.fullmatch(r"[0-9]+", sender) and re.fullmatch(r"v[0-9]+\.0", version)
            and re.fullmatch(r"[a-z0-9_]+", name)):
        jobs.update(status="skipped", error="Incomplete doctor WhatsApp configuration.", updated=timezone.now())
        return
    data = payload(booking, number, user.notificationpreference.language, name)
    try:
        state, message_id, code = send(data, token, sender, version)
    except ConnectionRefusedError:
        state, message_id, code = "retry", "", None
    except Exception:
        state, message_id, code = "unknown", "", None
    now = timezone.now()
    row.attempts.append({"at": now.isoformat(), "http": code, "outcome": state})
    retry = None
    if state == "retry":
        if len(row.attempts) < 3:
            retry = now + timedelta(minutes=1 if len(row.attempts) == 1 else 5)
            state = "queued"
        else:
            state = "failed"
    jobs.update(status=state, attempts=row.attempts, retry_at=retry, provider_id=message_id or None,
                error={"unknown": "Check provider before retrying.", "failed": "WhatsApp submission failed."}.get(state, ""),
                updated=now)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def webhook(request):
    if request.method == "GET":
        token = os.getenv("WHATSAPP_WEBHOOK_VERIFY_TOKEN")
        if token and request.GET.get("hub.mode") == "subscribe" and hmac.compare_digest(
            request.GET.get("hub.verify_token", "").encode(), token.encode()
        ):
            return HttpResponse(request.GET.get("hub.challenge", ""), content_type="text/plain")
        return HttpResponse(status=403)
    secret = os.getenv("WHATSAPP_APP_SECRET")
    sender = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
    if not secret or not sender:
        return HttpResponse(status=403)
    signature = "sha256=" + hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature.encode(), request.headers.get("X-Hub-Signature-256", "").encode()):
        return HttpResponse(status=403)
    previous = {"sent": ["submitted"], "delivered": ["submitted", "sent"],
                "read": ["submitted", "sent", "delivered"], "failed": ["submitted", "sent"]}
    try:
        for entry in json.loads(request.body)["entry"]:
            for change in entry["changes"]:
                value = change["value"]
                if value.get("metadata", {}).get("phone_number_id") != sender:
                    continue
                for item in value.get("statuses", []):
                    state = item["status"]
                    if state in previous and item.get("id"):
                        NotificationDelivery.objects.filter(
                            doctor_booking__isnull=False, provider_id=item["id"], status__in=previous[state]
                        ).update(status=state, updated=timezone.now(),
                                 error="Provider reported failure." if state == "failed" else "")
    except (ValueError, KeyError, TypeError, AttributeError):
        return HttpResponse(status=400)
    return HttpResponse(status=200)
