from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="product",
            name="background",
            field=models.ImageField("Фон страницы товара", upload_to="catalog/backgrounds/", blank=True),
        ),
    ]
