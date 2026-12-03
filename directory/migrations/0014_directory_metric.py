from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("directory", "0013_chamber_booking_rules")]
    operations = [migrations.CreateModel(name="DirectoryMetric", fields=[
        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
        ("day", models.DateField()), ("kind", models.CharField(max_length=24)),
        ("entity_id", models.PositiveBigIntegerField()), ("count", models.PositiveBigIntegerField(default=0)),
    ], options={"constraints": [models.UniqueConstraint(fields=["day", "kind", "entity_id"], name="unique_directory_metric")]})]
