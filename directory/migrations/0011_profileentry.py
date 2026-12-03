from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("directory", "0010_department_alter_hospital_kind_doctor_department_and_more")]
    operations = [
        migrations.CreateModel(
            name="ProfileEntry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(max_length=16, choices=[
                    ("condition", "Condition treated"), ("procedure", "Procedure or service"),
                    ("experience", "Experience"), ("credential", "Education, training or certification"),
                    ("video", "Professional video"), ("insurance", "Insurance or corporate arrangement"),
                    ("faq", "Profile FAQ"),
                ])),
                ("name", models.CharField(max_length=240)),
                ("name_bn", models.CharField(blank=True, max_length=240)),
                ("description", models.TextField(blank=True)),
                ("description_bn", models.TextField(blank=True)),
                ("year", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("fee", models.PositiveIntegerField(blank=True, null=True)),
                ("url", models.URLField(blank=True)),
                ("published", models.BooleanField(default=False)),
                ("chamber", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="directory.chamber")),
                ("doctor", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="profile_entries", to="directory.doctor")),
            ],
            options={"ordering": ("kind", "-year", "name", "pk")},
        ),
    ]
