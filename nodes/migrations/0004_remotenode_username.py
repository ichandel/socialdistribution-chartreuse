# Generated manually for node-to-node Basic Auth username + password

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("nodes", "0003_remotenode_shared_password"),
    ]

    operations = [
        migrations.AddField(
            model_name="remotenode",
            name="username",
            field=models.CharField(
                default="node",
                max_length=200,
                help_text="Username for HTTP Basic Auth with this node (must match the partner node's RemoteNode row).",
            ),
            preserve_default=False,
        ),
    ]
