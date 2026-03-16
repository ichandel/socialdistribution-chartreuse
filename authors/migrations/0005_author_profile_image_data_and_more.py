from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("authors", "0004_author_author_created_desc_idx_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="author",
            name="profile_image_content_type",
            field=models.CharField(blank=True, default="", max_length=100),
        ),
        migrations.AddField(
            model_name="author",
            name="profile_image_data",
            field=models.BinaryField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="author",
            name="profile_image_name",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
    ]
