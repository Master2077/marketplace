from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import migrations, models


def preserve_display_names(apps, schema_editor):
    Profile = apps.get_model("seller", "SellerProfile")
    Profile.objects.using(schema_editor.connection.alias).update(display_name=models.F("nickname"))


class Migration(migrations.Migration):
    dependencies = [("seller", "0001_initial")]
    operations = [
        migrations.AddField(
            model_name="sellerprofile", name="display_name",
            field=models.CharField("Имя", max_length=150, default=""), preserve_default=False,
        ),
        migrations.RunPython(preserve_display_names, migrations.RunPython.noop),
        migrations.AddField(
            model_name="sellerprofile", name="avatar_x",
            field=models.FloatField("По горизонтали", default=50, validators=[MinValueValidator(0), MaxValueValidator(100)]),
        ),
        migrations.AddField(
            model_name="sellerprofile", name="avatar_y",
            field=models.FloatField("По вертикали", default=50, validators=[MinValueValidator(0), MaxValueValidator(100)]),
        ),
        migrations.AddField(
            model_name="sellerprofile", name="avatar_zoom",
            field=models.FloatField("Масштаб", default=1, validators=[MinValueValidator(1), MaxValueValidator(3)]),
        ),
    ]
