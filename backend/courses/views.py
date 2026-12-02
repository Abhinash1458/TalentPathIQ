from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from rest_framework import filters, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.mixins import ListModelMixin
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from .demo_students import current_student_id, demo_students
from .models import (
    Assignment,
    AssignmentSubmission,
    Course,
    CourseQuiz,
    Enrolment,
    QuizAttempt,
)

from .serializers import (
    AssignmentSerializer,
    AssignmentSubmissionSerializer,
    CourseQuizSerializer,
    CourseSerializer,
    EnrolmentSerializer,
)


# =========================================================
# COURSE VIEWSET
# =========================================================

class CourseViewSet(viewsets.ModelViewSet):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    permission_classes = [AllowAny]

    filter_backends = [
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    search_fields = [
        "title",
        "category",
        "description",
    ]

    ordering_fields = [
        "title",
        "created_at",
    ]


# =========================================================
# ENROLMENT VIEWSET - TPIQ-54
# =========================================================

class EnrolmentViewSet(ListModelMixin, GenericViewSet):
    """Unauthenticated TPIQ-54 demo enrolments."""

    serializer_class = EnrolmentSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Enrolment.objects.filter(
            student_id=current_student_id(self.request)
        ).select_related("course")

    # -----------------------------------------------------
    # UPDATE COURSE PROGRESS
    # -----------------------------------------------------

    @action(detail=False, methods=["patch"], url_path="progress")
    def progress(self, request):
        course_id = request.data.get("courseId")
        lesson_id = request.data.get("lessonId")
        completed_ids = request.data.get(
            "completedLessonIds", []
        )

        if not course_id:
            return Response(
                {"detail": "courseId is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            enrolment = self.get_queryset().get(
                course_id=course_id
            )

        except Enrolment.DoesNotExist:
            return Response(
                {"detail": "Enrolment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not isinstance(completed_ids, list):
            return Response(
                {
                    "detail": (
                        "completedLessonIds must be a list."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Current TPIQ-57 demo workspace contains 9 lessons.
        total_lessons = 9

        completed_ids = list(
            dict.fromkeys(
                str(item) for item in completed_ids
            )
        )

        completed_count = min(
            len(completed_ids),
            total_lessons,
        )

        enrolment.completed_lesson_ids = completed_ids

        enrolment.progress_percent = round(
            (completed_count / total_lessons) * 100
        )

        enrolment.last_lesson_id = (
            str(lesson_id)
            if lesson_id
            else enrolment.last_lesson_id
        )

        enrolment.last_accessed_at = timezone.now()

        enrolment.status = (
            "completed"
            if completed_count >= total_lessons
            else (
                "in_progress"
                if completed_count or lesson_id
                else "not_started"
            )
        )

        enrolment.completed_at = (
            timezone.now()
            if enrolment.status == "completed"
            else None
        )

        enrolment.save(
            update_fields=[
                "completed_lesson_ids",
                "progress_percent",
                "last_lesson_id",
                "last_accessed_at",
                "status",
                "completed_at",
            ]
        )

        return Response(
            EnrolmentSerializer(enrolment).data
        )

    # -----------------------------------------------------
    # CREATE ENROLMENT
    # -----------------------------------------------------

    def create(self, request, *args, **kwargs):
        course_id = request.data.get("courseId")

        if course_id in (None, ""):
            return Response(
                {"detail": "courseId is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                enrolment, created = (
                    Enrolment.objects.get_or_create(
                        student_id=current_student_id(self.request),
                        course_id=course_id,
                        defaults={
                            "status": "not_started",
                            "progress_percent": 0,
                        },
                    )
                )

        except IntegrityError:
            existing = Enrolment.objects.filter(
                student_id=current_student_id(self.request),
                course_id=course_id,
            ).first()

            if existing:
                return Response(
                    EnrolmentSerializer(existing).data,
                    status=status.HTTP_409_CONFLICT,
                )

            return Response(
                {
                    "detail": (
                        "The requested course does not exist."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        except (ValueError, TypeError):
            return Response(
                {
                    "detail": (
                        "courseId must be a valid course ID."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not created:
            return Response(
                EnrolmentSerializer(enrolment).data,
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            EnrolmentSerializer(enrolment).data,
            status=status.HTTP_201_CREATED,
        )


# =========================================================
# ASSIGNMENT VIEWSET - TPIQ-57
# =========================================================

class AssignmentViewSet(ListModelMixin, GenericViewSet):
    serializer_class = AssignmentSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = (
            Assignment.objects.filter(is_active=True)
            .select_related("course")
            .prefetch_related("submissions")
        )

        course_id = self.request.query_params.get(
            "courseId"
        )

        if course_id:
            queryset = queryset.filter(
                course_id=course_id
            )

        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()

        context["student_id"] = current_student_id(self.request)

        return context


# =========================================================
# ASSIGNMENT SUBMISSION VIEWSET - TPIQ-57
# =========================================================

class AssignmentSubmissionViewSet(viewsets.ModelViewSet):
    serializer_class = AssignmentSubmissionSerializer
    permission_classes = [AllowAny]

    parser_classes = [
        MultiPartParser,
        FormParser,
    ]

    # Submission cannot be edited or deleted after upload.
    http_method_names = [
        "get",
        "post",
        "head",
        "options",
    ]

    def get_queryset(self):
        queryset = AssignmentSubmission.objects.filter(
            student_id=current_student_id(self.request)
        ).select_related("assignment")

        assignment_id = self.request.query_params.get(
            "assignmentId"
        )

        if assignment_id:
            queryset = queryset.filter(
                assignment_id=assignment_id
            )

        return queryset

    # -----------------------------------------------------
    # CREATE ASSIGNMENT SUBMISSION
    # -----------------------------------------------------

    def create(self, request, *args, **kwargs):

        assignment_id = request.data.get("assignmentId")
        uploaded_file = request.FILES.get("file")

        # 1. Validate required fields.
        if not assignment_id or not uploaded_file:
            return Response(
                {
                    "detail": (
                        "assignmentId and file are required."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 2. Find assignment.
        try:
            assignment = Assignment.objects.get(
                pk=assignment_id,
                is_active=True,
            )

        except Assignment.DoesNotExist:
            return Response(
                {"detail": "Assignment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # 3. Check student enrolment.
        if not Enrolment.objects.filter(
            student_id=current_student_id(self.request),
            course_id=assignment.course_id,
        ).exists():

            return Response(
                {
                    "detail": (
                        "Enrolment required to submit "
                        "this assignment."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # 4. Check assignment deadline.
        if (
            assignment.due_at is not None
            and timezone.now() > assignment.due_at
        ):
            return Response(
                {
                    "detail": (
                        "The assignment deadline has passed."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # 5. Validate allowed file extensions.
        allowed_types = {
            str(value).lower().lstrip(".")
            for value in (assignment.allowed_types or [])
        }

        extension = (
            uploaded_file.name.rsplit(".", 1)[-1].lower()
            if "." in uploaded_file.name
            else ""
        )

        if (
            not allowed_types
            or extension not in allowed_types
        ):
            allowed_label = ", ".join(
                sorted(
                    value.upper()
                    for value in allowed_types
                )
            )

            return Response(
                {
                    "detail": (
                        "Allowed file types: "
                        f"{allowed_label or 'none configured'}."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 6. Validate file size.
        max_size_mb = assignment.max_size_mb or 50

        max_size_bytes = (
            max_size_mb * 1024 * 1024
        )

        if uploaded_file.size > max_size_bytes:
            return Response(
                {
                    "detail": (
                        f"File size must not exceed "
                        f"{max_size_mb} MB."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 7. Remove empty placeholder submissions.
        AssignmentSubmission.objects.filter(
            assignment=assignment,
            student_id=current_student_id(self.request),
            file="",
        ).delete()

        # 8. Prevent duplicate submissions.
        existing = AssignmentSubmission.objects.filter(
            assignment=assignment,
            student_id=current_student_id(self.request),
        ).exclude(file="").first()

        if existing:
            return Response(
                self.get_serializer(existing).data,
                status=status.HTTP_200_OK,
            )

        # 9. Save submission to database.
        try:
            with transaction.atomic():

                record = AssignmentSubmission.objects.create(
                    assignment=assignment,
                    student_id=current_student_id(self.request),
                    file=uploaded_file,
                    status="under_review",
                    score=None,
                    feedback="",
                )

        except IntegrityError:

            # Another request may have submitted the file
            # at the same time. Return the existing record.
            existing = AssignmentSubmission.objects.filter(
                assignment=assignment,
                student_id=current_student_id(self.request),
            ).exclude(file="").first()

            if existing:
                return Response(
                    self.get_serializer(existing).data,
                    status=status.HTTP_200_OK,
                )

            return Response(
                {
                    "detail": (
                        "Unable to save submission. "
                        "Please try again."
                    )
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # 10. Return the saved submission.
        serializer = self.get_serializer(record)

        # IMPORTANT:
        # Do not use an undefined variable named 'created'.
        # A successful new submission always returns HTTP 201.
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
        )


# =========================================================
# COURSE QUIZ VIEWSET - TPIQ-57
# =========================================================

class CourseQuizViewSet(ListModelMixin, GenericViewSet):
    serializer_class = CourseQuizSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = (
            CourseQuiz.objects.filter(is_active=True)
            .prefetch_related("attempts")
        )

        course_id = self.request.query_params.get(
            "courseId"
        )

        if course_id:
            queryset = queryset.filter(
                course_id=course_id
            )

        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()

        context["student_id"] = current_student_id(self.request)

        return context


# =========================================================
# QUIZ ATTEMPT VIEWSET
# =========================================================

class QuizAttemptViewSet(viewsets.GenericViewSet):
    serializer_class = serializers.ModelSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):

        quiz_id = request.data.get("quizId")
        score = request.data.get("score")

        # Validate quiz and score.
        try:
            quiz = CourseQuiz.objects.get(
                pk=quiz_id,
                is_active=True,
            )

            score_value = int(score)

        except (
            CourseQuiz.DoesNotExist,
            TypeError,
            ValueError,
        ):
            return Response(
                {
                    "detail": (
                        "A valid quizId and score are required."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Validate score range.
        if (
            score_value < 0
            or score_value > quiz.question_count
        ):
            return Response(
                {
                    "detail": (
                        f"score must be between "
                        f"0 and {quiz.question_count}."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Check remaining attempts.
        used = QuizAttempt.objects.filter(
            quiz=quiz,
            student_id=current_student_id(self.request),
        ).count()

        if used >= quiz.attempts_allowed:
            return Response(
                {"detail": "No attempts remaining."},
                status=status.HTTP_409_CONFLICT,
            )

        # Save quiz attempt.
        attempt = QuizAttempt.objects.create(
            quiz=quiz,
            student_id=current_student_id(self.request),
            score=score_value,
        )

        # Calculate previous best score.
        previous_best = (
            QuizAttempt.objects.filter(
                quiz=quiz,
                student_id=current_student_id(self.request),
            )
            .exclude(pk=attempt.pk)
            .order_by("-score")
            .values_list("score", flat=True)
            .first()
            or 0
        )

        return Response(
            {
                "id": attempt.id,
                "quizId": quiz.id,
                "score": attempt.score,
                "attemptsUsed": used + 1,
                "bestScore": max(
                    score_value,
                    previous_best,
                ),
                "completedAt": attempt.completed_at,
            },
            status=status.HTTP_201_CREATED,
        )


# =========================================================
# DEMO STUDENTS - dev and QA only, until sign-in (TPIQ-23)
# =========================================================

class DemoStudentViewSet(ListModelMixin, GenericViewSet):
    """Lists the seeded demo students; 404 when the switch is off."""

    permission_classes = [AllowAny]
    pagination_class = None

    def list(self, request, *args, **kwargs):
        if not settings.DEMO_STUDENT_SWITCH:
            return Response(status=status.HTTP_404_NOT_FOUND)
        current = current_student_id(request)
        return Response({
            "current": current,
            "students": [
                {
                    "studentId": u.username,
                    "name": u.get_full_name(),
                    "email": u.email,
                    "isDefault": u.username == settings.DEMO_STUDENT_ID,
                }
                for u in demo_students()
            ],
        })
