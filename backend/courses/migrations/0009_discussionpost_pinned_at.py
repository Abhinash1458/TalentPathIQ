from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("courses", "0008_discussion"),
    ]

    operations = [
        migrations.AddField(
            model_name="discussionpost",
            name="pinned_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
