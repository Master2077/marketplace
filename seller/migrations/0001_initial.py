from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import seller.models


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="SellerProfile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nickname", models.CharField("Никнейм", max_length=150)),
                ("description", models.TextField("О себе", blank=True)),
                ("avatar", models.ImageField("Аватар", upload_to=seller.models.avatar_upload_path, max_length=500, blank=True)),
                ("youtube", models.URLField("YouTube", blank=True)),
                ("telegram", models.URLField("Telegram", blank=True)),
                ("twitch", models.URLField("Twitch", blank=True)),
                ("vk", models.URLField("VK", blank=True)),
                ("user", models.OneToOneField(to=settings.AUTH_USER_MODEL, on_delete=django.db.models.deletion.CASCADE, related_name="seller_profile")),
            ],
        ),
    ]
