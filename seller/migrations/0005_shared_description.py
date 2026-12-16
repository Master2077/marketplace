from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("seller", "0004_remove_sellerprofile_avatar_and_more"),
        ("user_profile", "0004_shared_description"),
    ]
    operations = [migrations.RemoveField(model_name="sellerprofile", name="description")]
