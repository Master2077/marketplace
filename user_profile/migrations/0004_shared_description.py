from django.db import migrations, models


def copy_to_common(apps, schema_editor):
    Seller = apps.get_model("seller", "SellerProfile")
    Profile = apps.get_model("user_profile", "UserProfile")
    alias = schema_editor.connection.alias
    for seller in Seller.objects.using(alias).all().iterator():
        Profile.objects.using(alias).filter(user_id=seller.user_id).update(description=seller.description)


def copy_to_seller(apps, schema_editor):
    Seller = apps.get_model("seller", "SellerProfile")
    Profile = apps.get_model("user_profile", "UserProfile")
    alias = schema_editor.connection.alias
    for profile in Profile.objects.using(alias).all().iterator():
        Seller.objects.using(alias).filter(user_id=profile.user_id).update(description=profile.description)


class Migration(migrations.Migration):
    dependencies = [
        ("user_profile", "0003_recentseller"),
        ("seller", "0004_remove_sellerprofile_avatar_and_more"),
    ]
    operations = [
        migrations.AddField(model_name="userprofile", name="description", field=models.TextField("О себе", blank=True)),
        migrations.RunPython(copy_to_common, copy_to_seller),
    ]
