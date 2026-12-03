from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("care", "0003_consultationsession_consultationmessage")]
    operations = [
        migrations.AlterField(model_name="appointment", name="patient", field=models.ForeignKey(
            to=settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=django.db.models.deletion.PROTECT)),
        migrations.AddField(model_name="appointment", name="reference",
            field=models.UUIDField(null=True, blank=True, unique=True, editable=False)),
        migrations.AddField(model_name="appointment", name="consent_at", field=models.DateTimeField(null=True, blank=True)),
        migrations.AddField(model_name="appointment", name="email", field=models.EmailField(blank=True, max_length=254)),
    ]
