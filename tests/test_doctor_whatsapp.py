import hashlib
import hmac
import json
import os
from datetime import timedelta
from unittest.mock import patch

from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import User
from care.doctor_whatsapp import destination
from care.models import Appointment, Notification, NotificationDelivery, NotificationPreference
from care.notifications import dispatch_queued, notify
from care.services import reserve
from directory.models import Chamber, Doctor, Schedule, Specialty


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class DoctorWhatsAppTests(TestCase):
    def setUp(self):
        env = patch.dict(os.environ, WHATSAPP_ENABLED="true", WHATSAPP_ACCESS_TOKEN="mock",
                         WHATSAPP_PHONE_NUMBER_ID="123", WHATSAPP_API_VERSION="v23.0",
                         WHATSAPP_TEMPLATE_NAME="booking", WHATSAPP_API_TOKEN="", WHATSAPP_APP_SECRET="mock")
        env.start()
        self.addCleanup(env.stop)
        api = patch("care.doctor_whatsapp.HTTPSConnection")
        self.http = api.start().return_value
        self.addCleanup(api.stop)
        self.response = self.http.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = b'{"messages":[{"id":"wamid.test"}]}'
        self.patient = User.objects.create_user("wa-patient", "patient@example.invalid")
        self.admin = User.objects.create_superuser("wa-admin", "admin@example.invalid", "test-only")
        self.start = (timezone.localtime() + timedelta(days=3)).replace(hour=10, minute=0, second=0, microsecond=0)
        self.spec = Specialty.objects.create(name="WA Test", slug="wa-test")
        self.a = self.chamber("A", "01700000001", "bn")
        self.b = self.chamber("B", "+44 7700 900123", "en")

    def chamber(self, name, phone, lang):
        owner = User.objects.create_user(name, name + "@example.invalid", role="doctor")
        doctor = Doctor.objects.create(owner=owner, name=name, name_bn="চিকিৎসক " + name,
                                       specialty=self.spec, slug="wa-" + name, status="approved", whatsapp=phone)
        NotificationPreference.objects.create(user=owner, language=lang, booking_consent=destination(doctor)[1])
        chamber = Chamber.objects.create(doctor=doctor, name="Office " + name, address="Test", fee=100)
        Schedule.objects.create(chamber=chamber, weekday=self.start.weekday(), opens="09:00", closes="12:00")
        return chamber

    def book(self, chamber):
        booking = reserve(self.patient, dict(chamber=chamber, start=self.start, name="NotForMeta",
                          phone="01900000000", message="Private medical notes", visit="New patient",
                          consultation="In-Clinic Visit"), require_plan=False)
        return NotificationDelivery.objects.get(doctor_booking=booking)

    def test_routing_privacy_languages_and_duplicates(self):
        job = self.book(self.a)
        self.http.request.assert_not_called()
        self.assertFalse(Notification.objects.filter(user=self.b.doctor.owner).exists())
        for user in (self.patient, self.admin, self.a.doctor.owner):
            self.assertTrue(Notification.objects.filter(user=user, event="appointment_booked").exists())
        self.assertEqual(set(job.notification.deliveries.values_list("channel", flat=True)), {"whatsapp", "sms", "email"})
        notify(self.a.doctor.owner, event="appointment_booked", doctor_booking=job.doctor_booking)
        dispatch_queued()
        dispatch_queued()
        self.http.request.assert_called_once()
        data = json.loads(self.http.request.call_args.args[2])
        self.assertEqual(data["to"], "8801700000001")
        self.assertEqual(data["template"]["language"]["code"], "bn")
        self.assertNotIn("NotForMeta", str(data))
        self.assertNotIn("Private medical", str(data))
        self.assertNotIn("01900000000", str(data))
        job.refresh_from_db()
        self.assertEqual(job.status, "submitted")
        self.response.read.return_value = b'{"messages":[{"id":"wamid.other"}]}'
        self.book(self.b)
        dispatch_queued()
        data = json.loads(self.http.request.call_args.args[2])
        self.assertEqual((data["to"], data["template"]["language"]["code"]), ("447700900123", "en"))

    def test_rollback(self):
        with transaction.atomic():
            self.book(self.a)
            transaction.set_rollback(True)
        self.assertFalse(Appointment.objects.filter(chamber=self.a).exists())
        dispatch_queued()
        self.http.request.assert_not_called()

    def test_missing_and_invalid(self):
        for chamber, number in ((self.a, ""), (self.b, "+8801200000000")):
            Doctor.objects.filter(pk=chamber.doctor_id).update(whatsapp=number)
            self.assertEqual(self.book(chamber).status, "skipped")
        dispatch_queued()
        self.http.request.assert_not_called()

    def test_no_credentials(self):
        os.environ["WHATSAPP_ACCESS_TOKEN"] = ""
        job = self.book(self.a)
        dispatch_queued()
        job.refresh_from_db()
        self.assertEqual(job.status, "skipped")
        self.http.request.assert_not_called()

    def test_disabled_and_revoked(self):
        with patch.dict(os.environ, WHATSAPP_ENABLED="false"):
            self.assertEqual(self.book(self.a).status, "skipped")
        job = self.book(self.b)
        NotificationPreference.objects.filter(user=self.b.doctor.owner).update(whatsapp=False)
        dispatch_queued()
        job.refresh_from_db()
        self.assertEqual(job.status, "skipped")
        self.http.request.assert_not_called()

    def test_free_booking_retry_then_success(self):
        Chamber.objects.filter(pk=self.a.pk).update(fee=0)
        job = self.book(self.a)
        self.assertEqual(job.doctor_booking.status, "confirmed")
        self.response.status = 429
        dispatch_queued()
        self.response.status = 200
        NotificationDelivery.objects.filter(pk=job.pk).update(retry_at=None)
        dispatch_queued()
        job.refresh_from_db()
        self.assertEqual(job.status, "submitted")
        self.assertEqual([attempt["http"] for attempt in job.attempts], [429, 200])

    def test_missing_owner(self):
        Doctor.objects.filter(pk=self.a.doctor_id).update(owner=None)
        booking = reserve(self.patient, dict(chamber=self.a, start=self.start, name="Example",
                          phone="01900000000", visit="New patient", consultation="In-Clinic Visit"),
                          require_plan=False)
        self.assertFalse(NotificationDelivery.objects.filter(doctor_booking=booking).exists())
        dispatch_queued()
        self.http.request.assert_not_called()

    def test_preference_and_number_change(self):
        NotificationPreference.objects.filter(user=self.a.doctor.owner).update(booking_consent="")
        self.assertEqual(self.book(self.a).status, "skipped")
        self.client.force_login(self.a.doctor.owner)
        path = "/notifications/preferences/"
        key = self.client.get(path).context["form"].fields["recipient"].initial
        self.assertEqual(self.client.post(path, {"alerts":"on", "whatsapp":"on", "language":"bn", "recipient":key}).status_code, 302)
        self.assertEqual(NotificationPreference.objects.get(user=self.a.doctor.owner).booking_consent, key)
        job = self.book(self.b)
        Doctor.objects.filter(pk=self.b.doctor_id).update(whatsapp=self.a.doctor.whatsapp)
        dispatch_queued()
        job.refresh_from_db()
        self.assertEqual(job.status, "skipped")
        self.http.request.assert_not_called()

    def test_retry_limit(self):
        job = self.book(self.a)
        self.response.status = 503
        for state in ["queued", "queued", "failed"]:
            NotificationDelivery.objects.filter(pk=job.pk).update(retry_at=None)
            dispatch_queued()
            dispatch_queued()
            job.refresh_from_db()
            self.assertEqual(job.status, state)
        self.assertEqual(len(job.attempts), 3)
        self.assertEqual(self.http.request.call_count, 3)

    def test_permanent_and_ambiguous(self):
        for chamber, status, failure in [(self.a, "failed", None), (self.b, "unknown", TimeoutError())]:
            job = self.book(chamber)
            self.response.status = 400
            self.http.request.side_effect = failure
            dispatch_queued()
            dispatch_queued()
            job.refresh_from_db()
            self.assertEqual(job.status, status)
        self.assertEqual(self.http.request.call_count, 2)

    def test_signed_status(self):
        job = self.book(self.a)
        dispatch_queued()
        for state, signed, expected in [("delivered", False, "submitted"), ("sent", True, "sent"),
                                        ("delivered", True, "delivered"), ("sent", True, "delivered")]:
            value = {"metadata":{"phone_number_id":"123"}, "statuses":[{"id":"wamid.test","status":state}]}
            body = json.dumps({"entry":[{"changes":[{"value":value}]}]}).encode()
            signature = "sha256=" + hmac.new(b"mock", body, hashlib.sha256).hexdigest()
            response = self.client.post("/webhooks/whatsapp/", body, content_type="application/json",
                                        HTTP_X_HUB_SIGNATURE_256=signature if signed else "invalid")
            self.assertEqual(response.status_code, 200 if signed else 403)
            job.refresh_from_db()
            self.assertEqual(job.status, expected)
