from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("care", "0005_review_feedback")]
    operations = [migrations.AddField(model_name="appointment", name="duration_minutes",
                  field=models.PositiveSmallIntegerField(default=30))]
