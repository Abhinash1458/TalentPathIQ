from django.db import migrations, models
import django.db.models.deletion
from django.db.models.functions import Lower


class Migration(migrations.Migration):
    dependencies = [("courses", "0007_alter_assignment_allowed_types_and_more")]
    operations = [
        migrations.CreateModel(name="DiscussionGroup", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("name", models.CharField(max_length=50)),
            ("description", models.CharField(blank=True, default="", max_length=200)),
            ("visibility", models.CharField(choices=[("open", "Open"), ("invite_only", "Invite only")], default="open", max_length=12)),
            ("owner_id", models.CharField(max_length=36)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("course", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="discussion_groups", to="courses.course")),
        ], options={"ordering": ["name"]}),
        migrations.CreateModel(name="DiscussionGroupMember", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("student_id", models.CharField(max_length=36)),
            ("role", models.CharField(choices=[("owner", "Owner"), ("member", "Member")], default="member", max_length=10)),
            ("joined_at", models.DateTimeField(auto_now_add=True)),
            ("group", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="members", to="courses.discussiongroup")),
        ]),
        migrations.CreateModel(name="DiscussionPost", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("author_id", models.CharField(max_length=36)),
            ("author_name", models.CharField(default="Student", max_length=100)),
            ("author_role", models.CharField(default="student", max_length=20)),
            ("body", models.TextField(max_length=5000)),
            ("attachment", models.FileField(blank=True, null=True, upload_to="discussion/%Y/%m/")),
            ("pinned", models.BooleanField(default=False)),
            ("status", models.CharField(choices=[("active", "Active"), ("deleted", "Deleted"), ("removed", "Removed")], default="active", max_length=10)),
            ("removed_by", models.CharField(blank=True, default="", max_length=36)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("edited_at", models.DateTimeField(blank=True, null=True)),
            ("course", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="discussion_posts", to="courses.course")),
            ("group", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="posts", to="courses.discussiongroup")),
            ("parent", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="replies", to="courses.discussionpost")),
        ]),
        migrations.AddConstraint(model_name="discussiongroupmember", constraint=models.UniqueConstraint(fields=("group", "student_id"), name="unique_discussion_group_member")),
        migrations.AddConstraint(model_name="discussiongroup", constraint=models.UniqueConstraint(Lower("name"), "course", name="unique_course_discussion_group_name_ci")),
    ]
