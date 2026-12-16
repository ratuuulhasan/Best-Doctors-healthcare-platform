from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator, URLValidator
from django.utils import timezone
from urllib.parse import urlsplit
from directory.models import Named, Specialty


class Category(Named):
    pass


class Article(Named):
    kind = models.CharField(
        max_length=10,
        choices=[(x, x.title()) for x in ("blog", "services", "pages", "faq")],
    )
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True
    )
    specialty = models.ForeignKey(
        Specialty, on_delete=models.SET_NULL, null=True, blank=True
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    tags = models.CharField(max_length=250, blank=True)
    image = models.ImageField(upload_to="articles/", blank=True)
    body = models.TextField()
    description = models.TextField(blank=True)
    published = models.BooleanField(default=False)
    updated = models.DateTimeField(auto_now=True)


class Contact(models.Model):
    name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=32, blank=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()
    created = models.DateTimeField(auto_now_add=True)


class Subscriber(models.Model):
    email = models.EmailField(unique=True)
    active = models.BooleanField(default=False)


class Setting(models.Model):
    key = models.SlugField(unique=True)
    value = models.TextField()


class NavigationLink(models.Model):
    label = models.CharField(max_length=100)
    path = models.CharField(
        max_length=300,
        validators=[
            RegexValidator(
                r"^/(?!/)[^\\\s]*$", "Use an internal path beginning with one slash."
            )
        ],
    )
    position = models.PositiveSmallIntegerField(default=0)
    placement = models.CharField(
        max_length=10, choices=[("header", "Header"), ("footer", "Footer")]
    )
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["placement", "position", "pk"]

    def __str__(self):
        return self.label



def validate_notice_link(value):
    if not value:
        return
    if any(c.isspace() or ord(c) < 32 or c == chr(92) for c in value):
        raise ValidationError("Invalid link.")
    if value.startswith("/") and not value.startswith("//"):
        return
    URLValidator(schemes=["https"])(value)
    if urlsplit(value).username is not None:
        raise ValidationError("Links must not include credentials.")


class WebsiteNotice(models.Model):
    TYPES = [(k, k.title()) for k in ("general", "success", "warning", "urgent")]
    title = models.CharField(max_length=160)
    title_bn = models.CharField("Bengali title", max_length=160)
    message = models.TextField(max_length=4000)
    message_bn = models.TextField("Bengali message", max_length=4000)
    kind = models.CharField("Notice type", choices=TYPES, max_length=10, default="general")
    link = models.CharField(max_length=500, blank=True, validators=[validate_notice_link],
                            help_text="Use a path beginning with / or an HTTPS URL.")
    button = models.CharField(max_length=60, blank=True)
    button_bn = models.CharField("Bengali button", max_length=60, blank=True)
    active = models.BooleanField(default=False)
    publish_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(blank=True, null=True)
    priority = models.PositiveIntegerField(default=0)
    dismissible = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, editable=False, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-priority", "-publish_at", "-pk"]
        indexes = [models.Index(fields=["active", "publish_at"])]

    def __str__(self):
        return self.title

    def clean(self):
        if self.expires_at and self.publish_at and self.expires_at <= self.publish_at:
            raise ValidationError({"expires_at": "Expiry must be after publication."})
        if (self.button or self.button_bn) and not self.link:
            raise ValidationError({"link": "Provide a destination for this button."})

    @classmethod
    def states(cls):
        now = timezone.now()
        return {
            "Inactive": models.Q(active=False),
            "Scheduled": models.Q(active=True, publish_at__gt=now),
            "Expired": models.Q(active=True, expires_at__lte=now),
            "Active": models.Q(active=True, publish_at__lte=now) & (
                models.Q(expires_at__isnull=True) | models.Q(expires_at__gt=now)),
        }

    @property
    def status(self):
        if not self.active:
            return "Inactive"
        now = timezone.now()
        if self.expires_at and self.expires_at <= now:
            return "Expired"
        return "Scheduled" if self.publish_at > now else "Active"

    @property
    def safe_link(self):
        try:
            validate_notice_link(self.link)
        except ValidationError:
            return ""
        return self.link
