from django.db import migrations, models


def backfill_pinned_at(apps, schema_editor):
    DiscussionPost = apps.get_model("courses", "DiscussionPost")

    DiscussionPost.objects.filter(
        pinned=True,
        pinned_at__isnull=True
    ).update(
        pinned_at=models.F("created_at")
    )


class Migration(migrations.Migration):

    dependencies = [
        ("courses", "0009_discussionpost_pinned_at"),
    ]

    operations = [
        migrations.RunPython(
            backfill_pinned_at,
            migrations.RunPython.noop
        ),
        migrations.AlterModelOptions(
            name="discussionpost",
            options={
                "ordering": [
                    "-pinned",
                    "-pinned_at",
                    "-created_at",
                    "-id"
                ]
            },
        ),
    ]