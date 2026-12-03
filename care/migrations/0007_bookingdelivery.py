from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("care","0006_appointment_duration")]
    operations = [migrations.CreateModel(name="BookingDelivery", fields=[
        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
        ("provider_id", models.CharField(max_length=255, null=True, unique=True, blank=True)),
        ("state", models.CharField(max_length=20, default="pending")),
        ("appointment", models.OneToOneField(to="care.appointment", on_delete=django.db.models.deletion.CASCADE)),
    ])]
