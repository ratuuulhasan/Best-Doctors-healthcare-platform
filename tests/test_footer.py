from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from publishing.models import WebsiteNotice, Setting, Article


class FooterTests(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.data = dict(title="Clinic update", title_bn="নতুন সময়", message="<script>unsafe()</script>",
                         message_bn="সময় পরিবর্তন", kind="warning", priority=4)
        self.url = reverse("admin:publishing_websitenotice_changelist")

    def test_timing_priority_languages_and_escaping(self):
        self.assertNotContains(self.client.get("/"), 'class="bd-notices"')
        notice = WebsiteNotice.objects.create(**self.data)
        self.assertEqual(notice.status, "Inactive")
        for delta, status in [(1, "Scheduled"), (-1, "Expired")]:
            notice.active = True
            notice.publish_at = self.now + timedelta(days=delta)
            notice.expires_at = self.now if delta < 0 else None
            notice.save()
            self.assertEqual(notice.status, status)
            self.assertNotContains(self.client.get("/"), 'class="bd-notices"')
        notice.expires_at = None
        notice.save()
        other = WebsiteNotice.objects.create(**{**self.data, "title": "First priority", "priority": 10}, active=True)
        self.client.get("/language/en/")
        for path in ("/", "/doctors/", "/hospitals/", "/specialties/", "/diseases/", "/blog/",
                     "/plans/", "/services/", "/contact/", "/faq/", "/about/", "/doctors/?q=test"):
            page = self.client.get(path)
            self.assertContains(page, "&lt;script&gt;unsafe()&lt;/script&gt;")
            self.assertLess(page.content.index(b"First priority"), page.content.index(b"Clinic update"))
            self.assertNotContains(page, 'action="/newsletter/"')
        other.delete()
        self.client.get("/language/bn/")
        page = self.client.get("/")
        self.assertContains(page, "সময় পরিবর্তন")
        self.assertNotContains(page, "Clinic update")

    def test_admin_and_preview(self):
        self.assertNotEqual(self.client.get(self.url).status_code, 200)
        self.client.force_login(User.objects.create_user("patient", role="patient"))
        self.assertNotEqual(self.client.get(self.url).status_code, 200)
        admin = User.objects.create_superuser("editor", "editor@example.invalid")
        self.client.force_login(admin)
        add = reverse("admin:publishing_websitenotice_add")
        protected = Client(enforce_csrf_checks=True)
        protected.force_login(admin)
        self.assertEqual(protected.post(add, self.data).status_code, 403)
        data = dict(self.data, publish_at_0="2025-01-01", publish_at_1="10:00:00", _save="Save")
        self.assertEqual(self.client.post(add, data).status_code, 302)
        notice = WebsiteNotice.objects.get()
        self.assertEqual(notice.created_by, admin)
        edit = reverse("admin:publishing_websitenotice_change", args=[notice.pk])
        self.assertContains(self.client.get(edit), "Clinic update")
        self.assertEqual(self.client.post(edit, {**data, "title_bn": "পরিবর্তন"}).status_code, 302)
        for action, visible in [("publish", True), ("unpublish", False)]:
            self.client.post(self.url, {"action": action, "_selected_action": notice.pk})
            self.assertEqual(WebsiteNotice.objects.get().active, visible)
            self.assertEqual('class="bd-notices"' in self.client.get("/").content.decode(), visible)
        delete = reverse("admin:publishing_websitenotice_delete", args=[notice.pk])
        self.client.post(delete, {"post": "yes"})
        self.assertFalse(WebsiteNotice.objects.exists())

    def test_links(self):
        for link in ("javascript:alert(1)", "//unsafe.invalid", "/\\unsafe.invalid", "http://unsafe.invalid"):
            with self.assertRaises(ValidationError):
                WebsiteNotice(**self.data, link=link).full_clean()
        with self.assertRaises(ValidationError):
            WebsiteNotice(**self.data, expires_at=self.now).full_clean()
        WebsiteNotice(**self.data, link="/contact/").full_clean()
        Setting.objects.create(key="social_facebook", value="javascript:alert(1)")
        Article.objects.create(kind="pages", slug="privacy-policy", name="Privacy", body="Policy", published=True)
        page = self.client.get("/")
        self.assertContains(page, "/pages/privacy-policy/")
        self.assertNotContains(page, "javascript:alert")
