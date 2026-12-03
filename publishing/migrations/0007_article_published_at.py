from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("publishing","0006_ads")]
    operations = [migrations.AddField(model_name="article", name="published_at",field=models.DateTimeField(null=True,blank=True))]
