from datetime import timedelta
from uuid import uuid4

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from billing.models import Plan
from care.models import Appointment
from directory.models import Chamber, Doctor, Schedule, Specialty


class PublicBookingTests(TestCase):
    def setUp(self):
        specialty = Specialty.objects.create(name="Medicine", slug="medical")
        self.doctor = Doctor.objects.create(name="Clinician", slug="clinician", specialty=specialty,
            status="approved", consultation_types=["In-Clinic Visit"])
        self.chamber = Chamber.objects.create(doctor=self.doctor, name="Chamber", address="Dhaka", slot_minutes=15)
        self.start = (timezone.localtime()+timedelta(days=2)).replace(hour=10, minute=15, second=0, microsecond=0)
        Schedule.objects.create(chamber=self.chamber, weekday=self.start.weekday(), opens="10:00", closes="11:00")
        Plan.objects.filter(code="basic").update(public_booking=True)
        self.url = reverse("public-booking", args=[self.doctor.slug])
        self.data = {"chamber": self.chamber.pk, "consultation":"In-Clinic Visit",
            "name":"Guest", "phone":"01700000000", "consent":"on", "start":self.start.strftime("%Y-%m-%dT%H:%M")}

    def test_guest_receipt_and_calendar_share_inventory(self):
        url = reverse("public-calendar", args=[self.chamber.pk])
        def times():
            data = self.client.get(url, {"date":self.start.date()}).json()
            return {x["time"]:x["available"] for x in data["days"][0]["slots"]}
        self.assertTrue(times()["10:15"])
        response = self.client.post(self.url, self.data)
        booking = Appointment.objects.get()
        self.assertRedirects(response, reverse("public-booking-status", args=[booking.reference]))
        self.assertIsNone(booking.patient_id)
        self.assertEqual(booking.status, "pending")
        self.assertIsNotNone(booking.consent_at)
        self.assertFalse(times()["10:15"])
        self.client.post(self.url, self.data)
        self.assertEqual(Appointment.objects.count(), 1)
        self.assertEqual(self.client.get(reverse("public-booking-status", args=[uuid4()])).status_code, 404)

    def test_consent_plan_and_chamber_scope(self):
        self.client.post(self.url, {**self.data, "consent":""})
        self.assertFalse(Appointment.objects.exists())
        Plan.objects.filter(code="basic").update(public_booking=False)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        self.assertFalse(Appointment.objects.exists())

    def test_override_and_capacity(self):
        self.chamber.daily_limit = 1
        self.chamber.save()
        Schedule.objects.create(chamber=self.chamber, special_date=self.start.date(), weekday=self.start.weekday(),
                                opens="12:00", closes="13:00")
        self.client.post(self.url, self.data)
        self.assertFalse(Appointment.objects.exists())
        for minute in (0,15):
            self.client.post(self.url, {**self.data, "start":self.start.replace(hour=12,minute=minute).strftime("%Y-%m-%dT%H:%M")})
        self.assertEqual(Appointment.objects.count(), 1)

    def test_open_filter_observes_dated_override(self):
        from unittest.mock import patch
        from directory.search import search
        Schedule.objects.create(chamber=self.chamber, special_date=self.start.date(), weekday=self.start.weekday(),
                                opens="14:00", closes="15:00")
        with patch("directory.search.timezone.localtime", return_value=self.start):
            self.assertFalse(search({"availability":"open"}).filter(pk=self.doctor.pk).exists())
        with patch("directory.search.timezone.localtime", return_value=self.start.replace(hour=14)):
            self.assertTrue(search({"availability":"open"}).filter(pk=self.doctor.pk).exists())

    def test_date_search_does_not_offer_a_full_chamber(self):
        from directory.search import search
        date_filter = {"date":self.start.date().isoformat(), "order":"earliest"}
        self.assertTrue(search(date_filter).filter(pk=self.doctor.pk).exists())
        self.chamber.daily_limit = 0
        self.chamber.save()
        self.assertFalse(search(date_filter).filter(pk=self.doctor.pk).exists())

    def test_facility_review_requires_completed_visit_and_moderation(self):
        from directory.models import Hospital
        from care.models import FacilityReview
        hospital = Hospital.objects.create(name="City Clinic", slug="city-clinic")
        self.chamber.hospital = hospital
        self.chamber.save()
        self.client.post(self.url, self.data)
        booking = Appointment.objects.get()
        url = reverse("guest-visit-feedback", args=[booking.reference])
        payload = {"action":"facility", "rating":"4", "body":"The reception team explained check-in."}
        self.assertEqual(self.client.post(url, payload).status_code, 404)
        Appointment.objects.filter(pk=booking.pk).update(status="completed")
        self.assertEqual(self.client.post(url, payload).status_code, 302)
        self.client.post(url, payload)
        self.assertEqual(FacilityReview.objects.count(), 1)
        self.assertNotContains(self.client.get("/hospitals/city-clinic/"), payload["body"])
        FacilityReview.objects.update(approved=True)
        response = self.client.get("/hospitals/city-clinic/")
        self.assertContains(response, payload["body"])
        self.assertNotContains(response, str(booking.reference))
        self.assertNotContains(response, booking.phone)
