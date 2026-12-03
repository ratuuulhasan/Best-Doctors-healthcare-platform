from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("directory", "0012_consultation_center")]
    operations = [
        migrations.AddField(model_name="chamber", name="slot_minutes", field=models.PositiveSmallIntegerField(
            choices=[(15, "15"), (30, "30"), (60, "60")], default=30)),
        migrations.AddField(model_name="chamber", name="cutoff_minutes", field=models.PositiveSmallIntegerField(default=0)),
        migrations.AddField(model_name="chamber", name="daily_limit", field=models.PositiveSmallIntegerField(null=True, blank=True)),
        migrations.AddField(model_name="schedule", name="special_date", field=models.DateField(
            null=True, blank=True, help_text="Overrides weekly sessions on this date.")),
    ]
