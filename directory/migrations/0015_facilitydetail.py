from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("directory","0014_directory_metric")]
    operations = [migrations.CreateModel(name="FacilityDetail", fields=[
        ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
        ("kind",models.CharField(max_length=12,choices=[(k,k.title()) for k in ("hours","service","gallery")])),
        ("title",models.CharField(max_length=180)), ("description",models.TextField(blank=True)),
        ("fee",models.PositiveIntegerField(null=True,blank=True)),
        ("image",models.ImageField(upload_to="facilities/gallery/",blank=True)),
        ("hospital",models.ForeignKey(to="directory.hospital",related_name="details",on_delete=django.db.models.deletion.CASCADE)),
    ])]
