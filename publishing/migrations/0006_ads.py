import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models

import publishing.ads


class Migration(migrations.Migration):
    dependencies = [("publishing", "0005_directory_services")]
    operations = [
        migrations.CreateModel(
            name="Advertisement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(help_text="A short accessible description of the offer.", max_length=160)),
                ("title_bn", models.CharField(blank=True, max_length=160)),
                ("advertiser", models.CharField(max_length=160)),
                ("details", models.TextField(blank=True, help_text="Internal campaign notes.")),
                ("desktop_image", models.ImageField(upload_to="campaigns/%Y/%m/", validators=[django.core.validators.FileExtensionValidator(["jpg", "jpeg", "png", "webp"]), publishing.ads.validate_creative])),
                ("mobile_image", models.ImageField(blank=True, upload_to="campaigns/%Y/%m/", validators=[django.core.validators.FileExtensionValidator(["jpg", "jpeg", "png", "webp"]), publishing.ads.validate_creative])),
                ("destination", models.URLField(max_length=500, validators=[publishing.ads.validate_ad_url])),
                ("placement", models.CharField(choices=[("hero", "Homepage below hero"), ("home", "Between homepage sections"), ("filters", "Doctor listing filters"), ("results", "Between doctor results"), ("profile_side", "Doctor profile sidebar"), ("profile", "Below profile information"), ("hospital", "Hospital directory"), ("service", "Healthcare services"), ("article", "Health advice"), ("footer", "Page footer")], max_length=20)),
                ("starts", models.DateTimeField(default=django.utils.timezone.now)),
                ("ends", models.DateTimeField(blank=True, null=True)),
                ("active", models.BooleanField(default=False)),
                ("priority", models.PositiveSmallIntegerField(default=0, help_text="Higher numbers take precedence.")),
            ],
            options={
                "indexes": [models.Index(fields=["placement", "active", "-priority"], name="publishing_ad_slot")],
                "constraints": [models.CheckConstraint(condition=models.Q(ends__isnull=True) | models.Q(ends__gt=models.F("starts")), name="publishing_ad_window")],
            },
        ),
        migrations.CreateModel(
            name="AdvertisementDay",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("day", models.DateField()),
                ("impressions", models.PositiveBigIntegerField(default=0)),
                ("clicks", models.PositiveBigIntegerField(default=0)),
                ("advertisement", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="daily", to="publishing.advertisement")),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("advertisement", "day"), name="publishing_campaign_day")]},
        ),
    ]
