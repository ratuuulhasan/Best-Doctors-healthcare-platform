from datetime import timedelta
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.template import Context, Template
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from publishing.ads import Advertisement, AdvertisementDay, validate_ad_url, validate_creative


class AdvertisementTests(TestCase):
    def campaign(self, **values):
        return Advertisement.objects.create(**{
            "title": "Campaign details", "title_bn": "প্রচারাভিযান",
            "advertiser": "Example Clinic", "destination": "https://example.org/services",
            "placement": "service", "desktop_image": "campaigns/banner.png",
            "active": True, **values,
        })

    def render_placement(self):
        request = RequestFactory().get("/services/")
        return Template("{% load promotions %}{% advertisement 'service' %}").render(
            Context({"request": request, "lang": "bn"})
        )

    def test_only_scheduled_campaign_in_correct_placement_is_served(self):
        now = timezone.now()
        self.campaign(active=False)
        self.campaign(placement="profile")
        self.campaign(starts=now + timedelta(hours=1))
        self.campaign(starts=now - timedelta(days=2), ends=now - timedelta(days=1))
        self.assertFalse(self.render_placement().strip())
        self.assertFalse(AdvertisementDay.objects.exists())

        self.campaign(priority=1)
        selected = self.campaign(priority=2, mobile_image="campaigns/mobile.png")
        for _ in range(2):
            markup = self.render_placement()
            self.assertIn(reverse("ad-visit", args=[selected.pk]), markup)
            self.assertIn("বিজ্ঞাপন", markup)
            self.assertIn("mobile.png", markup)
        row = AdvertisementDay.objects.get()
        self.assertEqual((row.advertisement, row.impressions, row.clicks), (selected, 2, 0))

    def test_clicks_use_saved_destination_and_stop_after_deactivation(self):
        campaign = self.campaign()
        url = reverse("ad-visit", args=[campaign.pk])
        response = self.client.get(url, {"next": "https://ignored.example/"})
        self.assertEqual(response["Location"], campaign.destination)
        self.assertEqual(response["Referrer-Policy"], "no-referrer")
        self.assertEqual(AdvertisementDay.objects.get().clicks, 1)
        campaign.active = False
        campaign.save(update_fields=["active"])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(AdvertisementDay.objects.get().clicks, 1)

    def test_invalid_destinations_files_and_schedule(self):
        for url in ["javascript:alert(1)", "https://user@example.org", "ftp://example.org"]:
            with self.subTest(url=url), self.assertRaises(ValidationError):
                validate_ad_url(url)
        with self.assertRaises(ValidationError):
            validate_creative(SimpleUploadedFile("bad.png", b"invalid image"))
        image = BytesIO()
        Image.new("RGB", (4, 4)).save(image, format="PNG")
        upload = SimpleUploadedFile("good.png", image.getvalue())
        validate_creative(upload)
        self.assertEqual(upload.tell(), 0)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.campaign(ends=timezone.now() - timedelta(days=1))
