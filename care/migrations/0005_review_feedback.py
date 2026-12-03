from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("care", "0004_guest_booking")]
    operations = [
        migrations.AlterField(model_name="review", name="patient", field=models.ForeignKey(
            blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
        migrations.AddField(model_name="review", name="feedback", field=models.JSONField(blank=True, default=dict)),
        migrations.CreateModel(name="VisitSurvey", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("answers", models.JSONField(default=dict)),
            ("wait_minutes", models.PositiveSmallIntegerField(blank=True, null=True)),
            ("created", models.DateTimeField(auto_now_add=True)),
            ("appointment", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="survey", to="care.appointment")),
        ]),
        migrations.CreateModel(name="HelpfulVote", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("review", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="helpful_votes", to="care.review")),
            ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
        ], options={"constraints": [models.UniqueConstraint(fields=("user", "review"), name="one_helpful_review_vote")]}),
    ]
