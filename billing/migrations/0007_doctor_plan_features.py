from django.db import migrations, models


def default_features(apps, schema_editor):
    apps.get_model("billing", "Plan").objects.filter(code__in=["standard", "pro"]).update(
        public_booking=True, enhanced_profile=True, direct_contact=True
    )


class Migration(migrations.Migration):
    dependencies = [("billing", "0006_paymenttransaction_and_more")]
    operations = [
        migrations.AddField(model_name="plan", name=name, field=models.BooleanField(default=False))
        for name in ("public_booking", "enhanced_profile", "direct_contact")
    ] + [migrations.RunPython(default_features, migrations.RunPython.noop)]
