from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("authors", "0002_author_description"),
    ]

    operations = [
        migrations.AlterField(
            model_name="author",
            name="profile_image",
            field=models.ImageField(blank=True, null=True, upload_to="profiles/"),
        ),
    ]
