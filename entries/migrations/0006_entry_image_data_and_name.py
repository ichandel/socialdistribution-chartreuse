from django.db import migrations, models


def migrate_entry_images_to_db(apps, schema_editor):
    Entry = apps.get_model("entries", "Entry")

    for entry in Entry.objects.exclude(image="").exclude(image__isnull=True).iterator():
        try:
            file_name = (entry.image.name or "").split("/")[-1]
            entry.image.open("rb")
            try:
                image_bytes = entry.image.read()
            finally:
                entry.image.close()
        except Exception:
            continue

        if not image_bytes:
            continue

        entry.image_data = image_bytes
        entry.image_name = file_name
        entry.image = ""
        entry.save(update_fields=["image_data", "image_name", "image"])


class Migration(migrations.Migration):

    dependencies = [
        ("entries", "0005_entry_source_id"),
    ]

    operations = [
        migrations.AddField(
            model_name="entry",
            name="image_data",
            field=models.BinaryField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="entry",
            name="image_name",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.RunPython(migrate_entry_images_to_db, migrations.RunPython.noop),
    ]
