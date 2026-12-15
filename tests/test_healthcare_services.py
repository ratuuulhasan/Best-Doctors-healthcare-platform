from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from care.models import Appointment
from care.services import reserve
from directory.models import Chamber, Doctor, Schedule, Specialty
from publishing.models import Article


class HealthcareServicesTests(TestCase):
    def setUp(self):
        self.patient = User.objects.create_user("visitor", "visitor@example.invalid")
        specialty = Specialty.objects.create(name="Example", name_bn="উদাহরণ", slug="example-care")
        self.doctor = Doctor.objects.create(name="Example Doctor", slug="remote-test", specialty=specialty,
                                            status="approved", consultation_types=["Online Video"])
        self.chamber = Chamber.objects.create(doctor=self.doctor, fee=500, name="Clinic")
        start = (timezone.localtime() + timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)
        Schedule.objects.create(chamber=self.chamber, weekday=start.weekday(), opens="09:00", closes="12:00")
        self.data = dict(chamber=self.chamber, start=start, consultation="Online Video", visit="New patient",
                         name="Example", phone="01700000000")

    def test_language_and_guides(self):
        Article.objects.update_or_create(kind="services", slug="clinic-visit",
                                         defaults=dict(name="চেম্বারে পরামর্শ", published=True))
        self.client.get("/language/en/")
        page = self.client.get("/services/")
        self.assertContains(page, "Physical Chamber Consultation")
        self.assertNotContains(page, "চেম্বারে পরামর্শ")
        self.assertContains(page, 'name="service-faq"', count=10)
        self.assertContains(page, '/doctors/?consultation=online')
        self.client.get("/language/bn/")
        self.assertContains(self.client.get("/services/"), "চেম্বারে সরাসরি পরামর্শ")

    def test_remote_filter(self):
        from directory.search import search
        for method in Appointment.ONLINE_TYPES:
            self.doctor.consultation_types = [method]
            self.doctor.save()
            self.assertTrue(search({"consultation": "online"}).filter(pk=self.doctor.pk).exists())
        self.doctor.consultation_types = ["In-Clinic Visit"]
        self.doctor.save()
        self.assertFalse(search({"consultation": "online"}).filter(pk=self.doctor.pk).exists())

    def test_payment_gate(self):
        with self.assertRaises(ValidationError):
            reserve(self.patient, dict(self.data, payment_method="chamber"), require_plan=False)
        self.assertFalse(Appointment.objects.filter(chamber=self.chamber).exists())
        booking = reserve(self.patient, self.data, require_plan=False)
        path = f"/appointments/{booking.pk}/session/"
        self.client.force_login(self.patient)
        self.assertEqual(self.client.get(path).status_code, 302)
        booking.status = "confirmed"
        booking.save()
        self.assertEqual(self.client.get(path).status_code, 403)
        booking.payment.status = "settled"
        booking.payment.save()
        self.assertEqual(self.client.get(path).status_code, 200)
        self.assertContains(self.client.get("/dashboard/"), path)
        self.client.logout()
        self.assertEqual(self.client.get(path).status_code, 302)
