from urllib.parse import urlsplit
from PIL import Image, UnidentifiedImageError

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, URLValidator
from django.db import models
from django.utils import timezone


def validate_ad_url(value):
    URLValidator(schemes=["https", "http"])(value)
    if urlsplit(value).username is not None:
        raise ValidationError("Use a public destination without embedded credentials.")


image_extensions = FileExtensionValidator(["jpg", "jpeg", "png", "webp"])


def validate_creative(value):
    if value.size > 5 * 1024 * 1024:
        raise ValidationError("Choose a banner image smaller than 5 MB.")
    if getattr(value, "_committed", False):
        return
    try:
        value.seek(0)
        image = Image.open(value)
        if image.format not in {"JPEG", "PNG", "WEBP"}:
            raise ValidationError("Choose a JPEG, PNG or WebP banner.")
        if image.width * image.height > 12_000_000:
            raise ValidationError("Choose a banner with at most 12 megapixels.")
        image.verify()
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ValidationError("Upload a readable banner image.") from exc
    finally:
        value.seek(0)


class Advertisement(models.Model):
    PLACEMENTS = [
        ("hero", "Homepage below hero"), ("home", "Between homepage sections"),
        ("filters", "Doctor listing filters"), ("results", "Between doctor results"),
        ("profile_side", "Doctor profile sidebar"), ("profile", "Below profile information"),
        ("hospital", "Hospital directory"), ("service", "Healthcare services"),
        ("article", "Health advice"), ("footer", "Page footer"),
    ]
    title = models.CharField(max_length=160, help_text="A short accessible description of the offer.")
    title_bn = models.CharField(max_length=160, blank=True)
    advertiser = models.CharField(max_length=160)
    details = models.TextField(blank=True, help_text="Internal campaign notes.")
    desktop_image = models.ImageField(upload_to="campaigns/%Y/%m/", validators=[image_extensions, validate_creative])
    mobile_image = models.ImageField(upload_to="campaigns/%Y/%m/", blank=True, validators=[image_extensions, validate_creative])
    destination = models.URLField(max_length=500, validators=[validate_ad_url])
    placement = models.CharField(max_length=20, choices=PLACEMENTS)
    starts = models.DateTimeField(default=timezone.now)
    ends = models.DateTimeField(null=True, blank=True)
    active = models.BooleanField(default=False)
    priority = models.PositiveSmallIntegerField(default=0, help_text="Higher numbers take precedence.")

    class Meta:
        indexes = [models.Index(fields=["placement", "active", "-priority"], name="publishing_ad_slot")]
        constraints = [
            models.CheckConstraint(condition=models.Q(ends__isnull=True) | models.Q(ends__gt=models.F("starts")), name="publishing_ad_window")
        ]

    def __str__(self):
        return self.title

    @classmethod
    def live(cls):
        now = timezone.now()
        return cls.objects.filter(active=True, starts__lte=now).filter(models.Q(ends__isnull=True) | models.Q(ends__gt=now))


class AdvertisementDay(models.Model):
    advertisement = models.ForeignKey(Advertisement, related_name="daily", on_delete=models.CASCADE)
    day = models.DateField()
    impressions = models.PositiveBigIntegerField(default=0)
    clicks = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["advertisement", "day"], name="publishing_campaign_day")]

    @classmethod
    def increment(cls, campaign, field):
        row, _ = cls.objects.get_or_create(advertisement=campaign, day=timezone.localdate())
        cls.objects.filter(pk=row.pk).update(**{field: models.F(field) + 1})
