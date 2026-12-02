from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import catalog.uploads


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0002_product_background"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="product", name="owner",
            field=models.ForeignKey(
                to=settings.AUTH_USER_MODEL, on_delete=django.db.models.deletion.PROTECT,
                related_name="products", verbose_name="Автор", null=True, blank=True,
            ),
        ),
        migrations.AlterField(
            model_name="product", name="image",
            field=models.ImageField("Картинка", upload_to=catalog.uploads.product_image_path, max_length=500),
        ),
        migrations.AlterField(
            model_name="product", name="background",
            field=models.ImageField("Фон страницы товара", upload_to=catalog.uploads.product_background_path, max_length=500, blank=True),
        ),
    ]
