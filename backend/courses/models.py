
from django.db import models
from django.db.models.functions import Lower


def default_assignment_file_types():
    return ["pdf", "docx", "zip"]


class Course(models.Model):

    CATEGORY_CHOICES = [
        ('Frontend', 'Frontend'),
        ('Backend', 'Backend'),
        ('Database', 'Database'),
        ('AI/ML', 'AI/ML'),
        ('Programming', 'Programming'),
    ]

    LEVEL_CHOICES = [
        ('Beginner', 'Beginner'),
        ('Intermediate', 'Intermediate'),
        ('Advanced', 'Advanced'),
    ]

    title = models.CharField(max_length=200)

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES
    )

    level = models.CharField(
        max_length=50,
        choices=LEVEL_CHOICES
    )

    description = models.TextField()

    duration = models.CharField(
        max_length=100,
        blank=True,
        default=""
    )

    image = models.URLField(
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title

    class Meta:
        ordering = ['-created_at']


class Enrolment(models.Model):

    STATUS_CHOICES = [
        ("not_started", "Not started"),
        ("in_progress", "In progress"),
        ("completed", "Completed"),
    ]

    # Railway already stores this column as VARCHAR.
    # Keep it as text to match the existing schema.
    student_id = models.CharField(max_length=36)

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="enrolments"
    )

    enrolled_at = models.DateTimeField(auto_now_add=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="not_started"
    )

    progress_percent = models.PositiveSmallIntegerField(default=0)

    last_lesson_id = models.CharField(
        max_length=100,
        null=True,
        blank=True
    )

    completed_lesson_ids = models.JSONField(
        default=list,
        blank=True
    )

    last_accessed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        db_table = "courses_enrolment"
        constraints = [
            models.UniqueConstraint(
                fields=["student_id", "course"],
                name="unique_student_course_enrolment"
            )
        ]

    def __str__(self):
        return f"{self.student_id} - {self.course.title}"


class Assignment(models.Model):

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="assignments"
    )

    title = models.CharField(max_length=240)

    description = models.TextField(
        blank=True,
        default=""
    )

    due_at = models.DateTimeField(
        null=True,
        blank=True
    )

    # All assignments accept PDF, DOCX and ZIP files.
    allowed_types = models.JSONField(
        default=default_assignment_file_types,
        blank=True
    )

    # Maximum upload size: 50 MB.
    max_size_mb = models.PositiveSmallIntegerField(default=50)

    sort_order = models.PositiveSmallIntegerField(default=0)

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        return self.title


class AssignmentSubmission(models.Model):

    STATUS_CHOICES = [
        ("not_submitted", "Not submitted"),
        ("under_review", "Under review"),
        ("graded", "Graded"),
    ]

    assignment = models.ForeignKey(
        Assignment,
        on_delete=models.CASCADE,
        related_name="submissions"
    )

    student_id = models.CharField(max_length=36)

    file = models.FileField(
        upload_to="course-submissions/%Y/%m/"
    )

    submitted_at = models.DateTimeField(auto_now=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="under_review"
    )

    score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )

    feedback = models.TextField(
        blank=True,
        default=""
    )

    class Meta:
        ordering = ["-submitted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["assignment", "student_id"],
                name="unique_assignment_student_submission"
            )
        ]

    def __str__(self):
        return f"{self.assignment.title} - {self.student_id}"


class CourseQuiz(models.Model):

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="quizzes"
    )

    title = models.CharField(max_length=240)

    question_count = models.PositiveSmallIntegerField(default=10)

    time_limit_minutes = models.PositiveSmallIntegerField(default=15)

    pass_mark = models.PositiveSmallIntegerField(default=6)

    attempts_allowed = models.PositiveSmallIntegerField(default=2)

    locked_until_module = models.PositiveSmallIntegerField(
        null=True,
        blank=True
    )

    sort_order = models.PositiveSmallIntegerField(default=0)

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        return self.title


class QuizAttempt(models.Model):

    quiz = models.ForeignKey(
        CourseQuiz,
        on_delete=models.CASCADE,
        related_name="attempts"
    )

    student_id = models.CharField(max_length=36)

    score = models.PositiveSmallIntegerField()

    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-completed_at"]

    def __str__(self):
        return f"{self.quiz.title} - {self.score}/{self.quiz.question_count}"


class DiscussionGroup(models.Model):
    VISIBILITY_CHOICES = [("open", "Open"), ("invite_only", "Invite only")]
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="discussion_groups")
    name = models.CharField(max_length=50)
    description = models.CharField(max_length=200, blank=True, default="")
    visibility = models.CharField(max_length=12, choices=VISIBILITY_CHOICES, default="open")
    owner_id = models.CharField(max_length=36)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"), "course",
                name="unique_course_discussion_group_name_ci",
            )
        ]

    def __str__(self):
        return f"{self.course_id}: {self.name}"


class DiscussionGroupMember(models.Model):
    ROLE_CHOICES = [("owner", "Owner"), ("member", "Member")]
    group = models.ForeignKey(DiscussionGroup, on_delete=models.CASCADE, related_name="members")
    student_id = models.CharField(max_length=36)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default="member")
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["group", "student_id"], name="unique_discussion_group_member")]


class DiscussionPost(models.Model):
    STATUS_CHOICES = [("active", "Active"), ("deleted", "Deleted"), ("removed", "Removed")]
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="discussion_posts")
    group = models.ForeignKey(DiscussionGroup, on_delete=models.CASCADE, null=True, blank=True, related_name="posts")
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="replies")
    author_id = models.CharField(max_length=36)
    author_name = models.CharField(max_length=100, default="Student")
    author_role = models.CharField(max_length=20, default="student")
    body = models.TextField(max_length=5000)
    # Legacy filesystem field retained so existing attachment records remain readable.
    # New discussion uploads are stored directly in PostgreSQL.
    attachment = models.FileField(upload_to="discussion/%Y/%m/", null=True, blank=True)
    attachment_data = models.BinaryField(null=True, blank=True)
    attachment_name = models.CharField(max_length=255, blank=True, default="")
    attachment_content_type = models.CharField(max_length=100, blank=True, default="")
    attachment_size = models.PositiveIntegerField(default=0)
    pinned = models.BooleanField(default=False)
    pinned_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="active")
    removed_by = models.CharField(max_length=36, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    edited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-pinned", "-pinned_at", "-created_at", "-id"]


class CourseRating(models.Model):
    """One editable course rating per demo/current student and course."""
    student_id = models.CharField(max_length=36)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="ratings")
    stars = models.PositiveSmallIntegerField()
    comment = models.CharField(max_length=1000, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_edited = models.BooleanField(default=False)

    class Meta:
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["student_id", "course"], name="unique_student_course_rating"),
            models.CheckConstraint(condition=models.Q(stars__gte=1, stars__lte=5), name="course_rating_stars_1_to_5"),
        ]

    def __str__(self):
        return f"{self.course.title}: {self.stars}/5 ({self.student_id})"
