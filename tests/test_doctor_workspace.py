from datetime import time, timedelta
from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.forms import model_to_dict
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from care.models import Appointment, AppointmentPayment, Notification
from care.services import update_booking, visible_appointments
from directory.chambers import check_schedule
from directory.models import Chamber, Doctor, ProfileChange, Schedule, Specialty
from directory.views import EditForm


class DoctorWorkspaceTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("workspace", role="doctor", email_verified=True)
        self.client.force_login(self.owner)
        self.client.get("/language/en/")
        self.doctor = Doctor.objects.create(owner=self.owner, name="Clinic Doctor", slug="workspace",
            specialty=Specialty.objects.create(name="Medicine", slug="workspace"), status="approved")
        self.chamber = Chamber.objects.create(doctor=self.doctor, name="Town clinic", fee=500)
        self.visit = Appointment.objects.create(chamber=self.chamber, start=timezone.now()+timedelta(days=1),
            name="Private name", status="confirmed", consultation="In-Clinic Visit", fee=500)
        self.payment = AppointmentPayment.objects.create(appointment=self.visit, amount=500,
            payment_method="chamber", status="unpaid")

    def test_dashboard_filters_and_revenue(self):
        Notification.objects.create(user=self.owner, event="appointment_created", message="Confidential")
        response = self.client.get("/dashboard/")
        self.assertContains(response, "Pay at Chamber")
        self.assertContains(response, "Unpaid")
        self.assertNotContains(response, "Confidential")
        self.assertNotContains(response, "doctor-cta")
        self.assertEqual(response.context["collected"], 0)
        self.assertEqual(response.context["dm"]["unread"], 1)
        self.assertFalse(self.client.get("/dashboard/?show=online").context["visits"].object_list)
        self.payment.status = "settled"
        self.payment.save()
        self.assertEqual(self.client.get("/dashboard/").context["collected"], 500)
        self.client.get("/language/bn/")
        self.assertContains(self.client.get("/dashboard/"), "চেম্বারে পেমেন্ট")

    def test_restricted_and_unrelated_doctor(self):
        other = User.objects.create_user("different", email="other@example.invalid", role="doctor", email_verified=True)
        for status in ("approved", "pending", "rejected", "suspended", "inactive"):
            Doctor.objects.filter(pk=self.doctor.pk).update(status=status)
            user = other if status == "approved" else self.owner
            self.client.force_login(user)
            self.assertNotContains(self.client.get("/dashboard/"), "Private name")
            self.assertFalse(visible_appointments(user, set()).exists())
            with self.assertRaises(PermissionDenied):
                update_booking(self.visit.pk, user, "cancelled")
            self.assertEqual(self.client.get(reverse("consultation-session", args=[self.visit.pk])).status_code, 403)
            self.assertEqual(self.client.get("/dashboard/chambers/").status_code, 404)
            self.assertEqual(self.client.get("/dashboard/profile/").status_code, 404)

    def test_consultation_uses_dashboard_eligibility_and_private_cache(self):
        url = reverse("consultation-session", args=[self.visit.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.visit.consultation = "Telehealth"
        self.visit.save(update_fields=["consultation"])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.payment.payment_method = "online"
        self.payment.status = "settled"
        self.payment.save()
        response = self.client.get(url)
        self.assertContains(response, 'name="body"')
        self.assertIn("no-store", response["Cache-Control"])
        self.assertRedirects(self.client.post(url, {"body": "Test message"}), url)
        self.assertContains(self.client.get(url), "Test message")
        self.visit.session.is_active = False
        self.visit.session.save()
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_pro_requires_current_settled_membership(self):
        from billing.models import Plan, Subscription, Payment
        now = timezone.now()
        term = Subscription.objects.create(doctor=self.doctor, plan=Plan.objects.get(code="pro"),
                                           starts=now - timedelta(days=1), expires=now + timedelta(days=1))
        self.assertFalse(self.doctor.is_pro)
        payment = Payment.objects.create(subscription=term, status="settled", amount=1500, reference="pro-membership")
        self.assertTrue(self.doctor.is_pro)
        payment.status = "refunded"
        payment.save()
        self.assertFalse(self.doctor.is_pro)
        payment.status = "settled"
        payment.save()
        term.expires = now
        term.save()
        self.assertFalse(self.doctor.is_pro)

    def test_sqlite_subscription_at_microsecond_boundaries(self):
        from unittest.mock import patch
        from django.db import connection
        from billing.models import Plan, Subscription

        if connection.vendor != "sqlite":
            self.skipTest("SQLite timestamp precision")
        start = timezone.now().replace(microsecond=123456)
        end = start + timedelta(days=1)
        term = Subscription.objects.create(doctor=self.doctor, plan=Plan.objects.get(code="basic"),
                                           starts=start, expires=end)
        active = Subscription.active().filter(pk=term.pk)
        with patch("billing.models.timezone.now", return_value=start):
            self.assertTrue(active.exists())
        with patch("billing.models.timezone.now", return_value=end):
            self.assertFalse(active.exists())

    def test_logout_requires_csrf_and_ends_access(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.owner)
        browser.get("/dashboard/")
        self.assertEqual(browser.post(reverse("logout")).status_code, 403)
        self.assertRedirects(browser.post(reverse("logout"), {"csrfmiddlewaretoken": browser.cookies["csrftoken"].value}), "/")
        self.assertEqual(browser.get("/dashboard/").status_code, 302)
        self.assertContains(browser.get("/"), "doctor-cta")

    def test_password_change_keeps_doctor_session(self):
        from secrets import token_urlsafe
        old, new = token_urlsafe(24), token_urlsafe(24)
        self.owner.set_password(old)
        self.owner.save()
        self.client.force_login(self.owner)
        self.client.get("/language/bn/")
        self.assertContains(self.client.get(reverse("password_change")), "বর্তমান পাসওয়ার্ড")
        response = self.client.post(reverse("password_change"), {
            "old_password": old, "new_password1": new, "new_password2": new,
        })
        self.assertRedirects(response, reverse("password_change_done"))
        self.assertContains(self.client.get("/dashboard/"), "dw-layout")

    def test_old_signup_can_resume_verification(self):
        from uuid import uuid4
        from secrets import token_urlsafe
        from django.core import mail
        password = token_urlsafe(24)
        user = User.objects.create_user("doctor-" + uuid4().hex, email="old@example.invalid",
                                        password=password, role="doctor")
        self.client.logout()
        self.assertRedirects(self.client.post(reverse("doctor-login"), {
            "username": user.email, "password": password,
        }), reverse("dashboard"))
        self.client.post(reverse("resend-activation"), {"email": user.email})
        self.assertEqual(mail.outbox[-1].to, [user.email])
        self.client.post(reverse("doctor-onboarding"), {"plan": "basic"})
        user.refresh_from_db()
        self.assertEqual(user.onboarding_plan.code, "basic")

    def test_overlapping_overnight_windows_and_booked_slot(self):
        Schedule.objects.create(chamber=self.chamber, weekday=6, opens=time(22), closes=time(2))
        Schedule.objects.create(chamber=self.chamber, weekday=0, opens=time(1), closes=time(3))
        with self.assertRaisesMessage(ValidationError, "overlap"):
            check_schedule(self.doctor, self.chamber, "en")
        self.chamber.schedules.all().delete()
        with self.assertRaisesMessage(ValidationError, "Reschedule"):
            check_schedule(self.doctor, self.chamber, "en")

    def test_bio_publishes_but_credentials_require_review(self):
        data = model_to_dict(self.doctor, fields=EditForm.Meta.fields)
        data = {key: value for key, value in data.items() if value is not None}
        data.update(about="Updated introduction", degrees="Changed degree")
        self.client.post("/dashboard/profile/", data)
        self.doctor.refresh_from_db()
        self.assertEqual(self.doctor.about, data["about"])
        self.assertNotEqual(self.doctor.degrees, data["degrees"])
        self.assertEqual(ProfileChange.objects.get().changes["degrees"], data["degrees"])

    def test_profile_photo_stays_private_until_review(self):
        data = model_to_dict(self.doctor, fields=EditForm.Meta.fields)
        data = {key: value for key,value in data.items() if value is not None}
        self.assertContains(self.client.get("/dashboard/profile/"), "data-photo-preview")
        self.client.post("/dashboard/profile/", {**data, "new_photo": SimpleUploadedFile("bad.png", b"invalid")})
        self.assertFalse(ProfileChange.objects.exists())
        source = BytesIO()
        Image.new("RGB", (40, 32)).save(source, "PNG")
        with TemporaryDirectory() as folder:
            from django.core.files.storage import FileSystemStorage
            from unittest.mock import patch
            with patch.object(ProfileChange._meta.get_field("photo"), "storage", FileSystemStorage(location=folder)):
                response = self.client.post("/dashboard/profile/", {**data, "new_photo": SimpleUploadedFile("new.png", source.getvalue())})
                self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["form"].errors)
                self.assertTrue(ProfileChange.objects.get().photo.name.endswith(".jpg"))
        self.doctor.refresh_from_db()
        self.assertFalse(self.doctor.photo)
