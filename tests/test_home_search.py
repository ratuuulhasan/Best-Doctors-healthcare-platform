from django.test import TestCase
from django.urls import reverse

from directory.models import District, Division, Doctor, Hospital, Specialty


class PatientHomeSearchTests(TestCase):
    def setUp(self):
        self.ent, _ = Specialty.objects.get_or_create(slug="ent", defaults={"name": "ENT Specialist"})
        self.cardio, _ = Specialty.objects.get_or_create(slug="cardiology", defaults={"name": "Cardiologist"})
        division, _ = Division.objects.get_or_create(slug="dhaka", defaults={"name": "Dhaka"})
        district, _ = District.objects.get_or_create(slug="dhaka", defaults={"name": "Dhaka", "division": division})
        self.hospital, _ = Hospital.objects.get_or_create(slug="dhaka-medical", defaults={"name": "Dhaka Medical"})

        self.ent_doc = Doctor.objects.create(
            name="Dr. ENT Approved", slug="dr-ent-approved",
            registration_id="BMDC-ENT-1", specialty=self.ent,
            hospital=self.hospital,
            degrees="MBBS, FCPS (ENT)", experience=10,
            status="approved", active=True,
        )
        self.pending_ent = Doctor.objects.create(
            name="Dr. ENT Pending", slug="dr-ent-pending",
            registration_id="BMDC-ENT-2", specialty=self.ent,
            hospital=self.hospital,
            status="pending", active=True,
        )
        self.cardio_doc = Doctor.objects.create(
            name="Dr. Cardio Approved", slug="dr-cardio-approved",
            registration_id="BMDC-CARDIO-1", specialty=self.cardio,
            hospital=self.hospital,
            degrees="MBBS, MD (Cardiology)", experience=12,
            status="approved", active=True,
        )

    def test_english_problem_search_returns_matching_approved_doctors(self):
        resp = self.client.get(reverse("home"), {"q": "sore throat"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Dr. ENT Approved")
        self.assertNotContains(resp, "Dr. ENT Pending")
        self.assertNotContains(resp, "Dr. Cardio Approved")

    def test_bangla_problem_search_returns_matching_approved_doctors(self):
        resp = self.client.get(reverse("home"), {"q": "গলা ব্যথা"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Dr. ENT Approved")
        self.assertNotContains(resp, "Dr. Cardio Approved")

    def test_quick_search_links_keep_language_and_results_layout(self):
        from urllib.parse import quote
        for lang, label, heading in (("en", "Heart Problem", "Quick searches"),
                                     ("bn", "হৃদরোগ", "দ্রুত খুঁজুন")):
            self.client.get(f"/language/{lang}/")
            home = self.client.get("/")
            self.assertContains(home, 'class="home-quick"')
            self.assertContains(home, heading)
            self.assertContains(home, f'/?q={quote(label)}#results')
            result = self.client.get("/", {"q": label})
            self.assertContains(result, 'class="symptom-shortcuts"')
            self.assertContains(result, f'aria-current="true">{label}</a>')
            self.assertIn(self.cardio_doc, result.context["page"])

    def test_homepage_counts_match_filtered_directory(self):
        from directory.models import Chamber, Upazila

        place = Upazila.objects.create(name="Test place", slug="test-place",
                                      district=District.objects.get(slug="dhaka"))
        self.hospital.location = place
        self.hospital.save(update_fields=["location"])
        self.ent_doc.additional_specialties.add(self.cardio)
        Chamber.objects.create(doctor=self.ent_doc, name="Second practice", location=place)
        home = self.client.get(reverse("home"))
        self.assertEqual(home.context["doctor_total"], 2)
        self.assertEqual(dict(home.context["home_divisions"])[place.district.division], 2)
        pairs = {(specialty.pk, district.pk): n for specialty, district, n in home.context["home_pairs"]}
        self.assertEqual(pairs[self.cardio.pk, place.district_id], 2)
        for (specialty, district), count in pairs.items():
            result = self.client.get(reverse("doctors"), {"district": district, "specialty": specialty})
            self.assertEqual(result.context["page"].paginator.count, count)

    def test_no_matching_doctor_shows_clear_empty_state(self):
        resp = self.client.get(reverse("home"), {"q": "xyznonexistentproblem123"})
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, "Dr. ENT Approved")
        self.assertNotContains(resp, "Dr. Cardio Approved")
