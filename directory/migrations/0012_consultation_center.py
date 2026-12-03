from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("directory", "0011_profileentry")]
    categories = ("Government Hospital", "Private Hospital", "Medical College Hospital", "Specialized Hospital",
        "Diagnostic Center", "Clinic", "Consultation Center", "Community Hospital", "Eye Hospital", "Cardiac Hospital",
        "Cancer Hospital", "Dental Hospital", "Other Specialized Center")
    operations = [migrations.AlterField(model_name="hospital", name="kind", field=models.CharField(
        max_length=100, blank=True, choices=[(name, name) for name in categories]))]
