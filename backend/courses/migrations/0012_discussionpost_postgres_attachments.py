from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("courses", "0011_courserating"),
    ]

    operations = [
        migrations.AddField(
            model_name="discussionpost",
            name="attachment_data",
            field=models.BinaryField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="discussionpost",
            name="attachment_name",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="discussionpost",
            name="attachment_content_type",
            field=models.CharField(blank=True, default="", max_length=100),
        ),
        migrations.AddField(
            model_name="discussionpost",
            name="attachment_size",
            field=models.PositiveIntegerField(default=0),
        ),
    ]
