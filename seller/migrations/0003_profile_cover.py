from django.db import migrations, models
import seller.models


class Migration(migrations.Migration):
    dependencies = [("seller", "0002_profile_name_and_avatar_crop")]
    operations = [
        migrations.AddField(
            model_name="sellerprofile", name="cover",
            field=models.FileField("Обложка", upload_to=seller.models.cover_upload_path, max_length=500, blank=True),
        ),
        migrations.AddField(
            model_name="sellerprofile", name="cover_kind",
            field=models.CharField(max_length=5, choices=[("image", "Изображение"), ("video", "Видео")], blank=True, editable=False),
        ),
    ]
