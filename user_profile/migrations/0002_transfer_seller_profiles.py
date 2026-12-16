from django.db import migrations


def transfer_profiles(apps, schema_editor):
    alias = schema_editor.connection.alias
    User = apps.get_model("users", "CustomUser")
    Profile = apps.get_model("user_profile", "UserProfile")
    Seller = apps.get_model("seller", "SellerProfile")
    fields = ("display_name", "nickname", "avatar", "avatar_x", "avatar_y", "avatar_zoom")
    for user in User.objects.using(alias).all().iterator():
        seller = Seller.objects.using(alias).filter(user_id=user.pk).first()
        data = {field: getattr(seller, field) for field in fields} if seller else {
            "display_name": (user.first_name + " " + user.last_name).strip() or user.username,
            "nickname": user.username,
        }
        Profile.objects.using(alias).update_or_create(user_id=user.pk, defaults=data)
        has_content = (
            apps.get_model("catalog", "Product").objects.using(alias).filter(owner_id=user.pk).exists()
            or apps.get_model("blog", "BlogPost").objects.using(alias).filter(author_id=user.pk).exists()
        )
        if seller or has_content:
            User.objects.using(alias).filter(pk=user.pk).update(is_author=True)


class Migration(migrations.Migration):
    dependencies = [
        ("user_profile", "0001_initial"),
        ("users", "0003_customuser_is_author"),
        ("seller", "0003_profile_cover"),
        ("catalog", "0004_missing_categories"),
        ("blog", "0005_alter_blogpost_title_postmilestonenotification"),
    ]
    operations = [migrations.RunPython(transfer_profiles)]
