from django.db import migrations


def add_missing_categories(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    for name, description in (
        ("Дом и интерьер", "Товары для дома и оформления интерьера"),
        ("Спорт", "Спортивные товары и инвентарь"),
    ):
        Category.objects.using(schema_editor.connection.alias).get_or_create(
            name=name, defaults={"description": description},
        )


class Migration(migrations.Migration):
    dependencies = [("catalog", "0003_product_owner")]

    operations = [
        migrations.RunPython(add_missing_categories, migrations.RunPython.noop),
    ]
