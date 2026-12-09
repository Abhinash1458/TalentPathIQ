from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Q
from django.utils import timezone

from rest_framework import filters, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.mixins import ListModelMixin
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from .demo_students import current_student_id, demo_students
from .models import (
    Assignment,
    AssignmentSubmission,
    Course,
    CourseQuiz,
    CourseRating,
    Enrolment,
    QuizAttempt,
)

from .serializers import (
    AssignmentSerializer,
    AssignmentSubmissionSerializer,
    CourseQuizSerializer,
    CourseRatingSerializer,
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

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsAdminUser()]
        return super().get_permissions()

    def _rating_student_id(self):
        return self.request.user.username

    def _is_enrolled(self, course_id, student_id):
        return Enrolment.objects.filter(course_id=course_id, student_id=student_id).exists()

    @action(detail=True, methods=["get", "put"], url_path="rating", permission_classes=[IsAuthenticated])
    def rating(self, request, pk=None):
        course = self.get_object()
        student_id = self._rating_student_id()
        if not self._is_enrolled(course.id, student_id):
            return Response({"detail": "You must be enrolled to rate this course."}, status=status.HTTP_403_FORBIDDEN)
        if request.method == "GET":
            try:
                rating = CourseRating.objects.get(course=course, student_id=student_id)
            except CourseRating.DoesNotExist:
                return Response({"detail": "You have not rated this course yet."}, status=status.HTTP_404_NOT_FOUND)
            return Response(CourseRatingSerializer(rating).data)

        serializer = CourseRatingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            rating, created = CourseRating.objects.get_or_create(
                course=course,
                student_id=student_id,
                defaults={
                    "stars": serializer.validated_data["stars"],
                    "comment": serializer.validated_data.get("comment", ""),
                },
            )
            if not created:
                rating.stars = serializer.validated_data["stars"]
                rating.comment = serializer.validated_data.get("comment", "")
                rating.is_edited = True
                rating.save(update_fields=["stars", "comment", "is_edited", "updated_at"])
        return Response(CourseRatingSerializer(rating).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    def _summary_allowed(self, request):
        # Keep reports DEBUG-only until Program Lead roles are implemented.
        # Require an authenticated staff account in the meantime.
        return bool(settings.DEBUG and request.user.is_authenticated and request.user.is_staff)

    @action(detail=True, methods=["get"], url_path="ratings/summary")
    def ratings_summary(self, request, pk=None):
        course = self.get_object()
        if not self._summary_allowed(request):
            return Response({"detail": "Program Lead access required."}, status=status.HTTP_403_FORBIDDEN)
        qs = CourseRating.objects.filter(course=course)
        aggregate = qs.aggregate(average=Avg("stars"), count=Count("id"), with_comments=Count("id", filter=Q(comment__isnull=False) & ~Q(comment="")))
        distribution = {str(star): qs.filter(stars=star).count() for star in range(1, 6)}
        return Response({"average": round(aggregate["average"], 1) if aggregate["average"] is not None else None, "count": aggregate["count"], "withComments": aggregate["with_comments"], "distribution": distribution})

    @action(detail=True, methods=["get"], url_path="ratings")
    def ratings(self, request, pk=None):
        course = self.get_object()
        if not self._summary_allowed(request):
            return Response({"detail": "Program Lead access required."}, status=status.HTTP_403_FORBIDDEN)
        sort = request.query_params.get("sort", "newest")
        sort_fields = {"newest": "-updated_at", "oldest": "created_at", "highest": "-stars", "lowest": "stars"}
        if sort not in sort_fields:
            return Response({"detail": "Invalid sort. Use newest, oldest, highest or lowest."}, status=status.HTTP_400_BAD_REQUEST)
        qs = CourseRating.objects.filter(course=course).exclude(comment__isnull=True).exclude(comment="").order_by(sort_fields[sort], "-id")
        stars = request.query_params.get("stars", "")
        if stars:
            if stars not in ("1", "2", "3", "4", "5"):
                return Response({"detail": "stars must be between 1 and 5."}, status=status.HTTP_400_BAD_REQUEST)
            qs = qs.filter(stars=int(stars))
        try:
            page = max(1, int(request.query_params.get("page", "1")))
        except ValueError:
            return Response({"detail": "page must be a positive integer."}, status=status.HTTP_400_BAD_REQUEST)
        page_size = 10
        total = qs.count()
        records = qs[(page - 1) * page_size:page * page_size]
        results = []
        for item in records:
            data = CourseRatingSerializer(item).data
            data.pop("studentId", None)
            # No student profile/cohort model exists in this project yet.
            data["studentName"] = f"Student {item.student_id[-4:]}"
            data["cohort"] = ""
            results.append(data)
        return Response({"count": total, "page": page, "pageSize": page_size, "totalPages": (total + page_size - 1) // page_size, "results": results})


# =========================================================
# ENROLMENT VIEWSET - TPIQ-54
# =========================================================

class EnrolmentViewSet(ListModelMixin, GenericViewSet):
    """Enrolments belonging to the authenticated student."""

    serializer_class = EnrolmentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Enrolment.objects.filter(
            student_id=self.request.user.username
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
                        student_id=self.request.user.username,
                        course_id=course_id,
                        defaults={
                            "status": "not_started",
                            "progress_percent": 0,
                        },
                    )
                )

        except IntegrityError:
            existing = Enrolment.objects.filter(
                student_id=self.request.user.username,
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
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = (
            Assignment.objects.filter(
                is_active=True,
                course_id__in=Enrolment.objects.filter(
                    student_id=self.request.user.username
                ).values("course_id"),
            )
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

        context["student_id"] = self.request.user.username

        return context


# =========================================================
# ASSIGNMENT SUBMISSION VIEWSET - TPIQ-57
# =========================================================

class AssignmentSubmissionViewSet(viewsets.ModelViewSet):
    serializer_class = AssignmentSubmissionSerializer
    permission_classes = [IsAuthenticated]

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
            student_id=self.request.user.username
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
            student_id=self.request.user.username,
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
            student_id=self.request.user.username,
            file="",
        ).delete()

        # 8. Prevent duplicate submissions.
        existing = AssignmentSubmission.objects.filter(
            assignment=assignment,
            student_id=self.request.user.username,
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
                    student_id=self.request.user.username,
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
                student_id=self.request.user.username,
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
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = (
            CourseQuiz.objects.filter(
                is_active=True,
                course_id__in=Enrolment.objects.filter(
                    student_id=self.request.user.username
                ).values("course_id"),
            )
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

        context["student_id"] = self.request.user.username

        return context


# =========================================================
# QUIZ ATTEMPT VIEWSET
# =========================================================

class QuizAttemptViewSet(viewsets.GenericViewSet):
    serializer_class = serializers.ModelSerializer
    permission_classes = [IsAuthenticated]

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

        if not Enrolment.objects.filter(
            student_id=request.user.username,
            course_id=quiz.course_id,
        ).exists():
            return Response(
                {"detail": "Enrolment required to attempt this quiz."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Check remaining attempts.
        used = QuizAttempt.objects.filter(
            quiz=quiz,
            student_id=self.request.user.username,
        ).count()

        if used >= quiz.attempts_allowed:
            return Response(
                {"detail": "No attempts remaining."},
                status=status.HTTP_409_CONFLICT,
            )

        # Save quiz attempt.
        attempt = QuizAttempt.objects.create(
            quiz=quiz,
            student_id=self.request.user.username,
            score=score_value,
        )

        # Calculate previous best score.
        previous_best = (
            QuizAttempt.objects.filter(
                quiz=quiz,
                student_id=self.request.user.username,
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
        current = (
            request.user.username if request.user.is_authenticated
            else current_student_id(request)
        )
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
