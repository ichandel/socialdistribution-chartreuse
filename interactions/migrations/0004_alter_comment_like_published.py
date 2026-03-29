# Allow inbox to set published timestamps (assignment comment/like objects include published).
from django.db import migrations, models
from django.utils import timezone


class Migration(migrations.Migration):
    dependencies = [
        ("interactions", "0003_comment_comment_entry_pub_idx_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="comment",
            name="published",
            field=models.DateTimeField(default=timezone.now),
        ),
        migrations.AlterField(
            model_name="like",
            name="published",
            field=models.DateTimeField(default=timezone.now),
        ),
    ]
