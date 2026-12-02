from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Course, Enrolment


def make_course(**overrides):
    """Create a Course, overriding any of the defaults."""
    fields = {
        "title": "Django Development",
        "category": "Backend",
        "level": "Intermediate",
        "description": "Build web applications using the Django framework.",
    }
    fields.update(overrides)
    return Course.objects.create(**fields)


class CourseModelTests(APITestCase):
    def test_str_is_the_title(self):
        course = make_course(title="Advanced SQL")
        self.assertEqual(str(course), "Advanced SQL")

    def test_duration_defaults_to_empty_string(self):
        """Blank rather than NULL, so templates never render "None"."""
        course = make_course()
        self.assertEqual(course.duration, "")

    def test_image_defaults_to_none(self):
        course = make_course()
        self.assertIsNone(course.image)

    def test_default_ordering_is_newest_first(self):
        first = make_course(title="First")
        second = make_course(title="Second")

        # created_at is auto_now_add, so it cannot be set on create and the
        # two rows can land on the same timestamp. Separate them explicitly
        # to keep the assertion deterministic.
        Course.objects.filter(pk=first.pk).update(
            created_at="2020-01-01T00:00:00+00:00"
        )
        Course.objects.filter(pk=second.pk).update(
            created_at="2030-01-01T00:00:00+00:00"
        )

        self.assertEqual(
            list(Course.objects.values_list("title", flat=True)),
            ["Second", "First"],
        )


class CourseListAPITests(APITestCase):
    def setUp(self):
        self.url = reverse("course-list")

    def test_empty_catalogue_returns_empty_list(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_lists_every_course(self):
        make_course(title="One")
        make_course(title="Two")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_serializes_the_expected_fields(self):
        make_course()

        payload = self.client.get(self.url).data[0]

        self.assertEqual(
            set(payload),
            {
                "id",
                "title",
                "category",
                "level",
                "description",
                "duration",
                "image",
                "created_at",
                "updated_at",
            },
        )


class CourseSearchTests(APITestCase):
    def setUp(self):
        self.url = reverse("course-list")
        make_course(
            title="React JS Development",
            category="Frontend",
            description="Build interactive user interfaces using React.",
            level="Intermediate",
        )
        make_course(
            title="MongoDB Database",
            category="Database",
            description="Learn NoSQL database concepts using MongoDB.",
            level="Advanced",
        )

    def search(self, term):
        return [c["title"] for c in self.client.get(self.url, {"search": term}).data]

    def test_matches_on_title(self):
        self.assertEqual(self.search("React"), ["React JS Development"])

    def test_matches_on_category(self):
        self.assertEqual(self.search("Database"), ["MongoDB Database"])

    def test_matches_on_description(self):
        self.assertEqual(self.search("NoSQL"), ["MongoDB Database"])

    def test_is_case_insensitive(self):
        self.assertEqual(self.search("rEaCt"), ["React JS Development"])

    def test_does_not_match_on_level(self):
        """level is absent from search_fields, so filtering by it finds nothing."""
        self.assertEqual(self.search("Advanced"), [])

    def test_unmatched_term_returns_nothing(self):
        self.assertEqual(self.search("COBOL"), [])


class CourseOrderingTests(APITestCase):
    def setUp(self):
        self.url = reverse("course-list")
        make_course(title="Zebra")
        make_course(title="Alpha")

    def test_orders_by_title(self):
        response = self.client.get(self.url, {"ordering": "title"})

        self.assertEqual(
            [c["title"] for c in response.data], ["Alpha", "Zebra"]
        )

    def test_orders_by_title_descending(self):
        response = self.client.get(self.url, {"ordering": "-title"})

        self.assertEqual(
            [c["title"] for c in response.data], ["Zebra", "Alpha"]
        )


class CourseDetailAPITests(APITestCase):
    def test_retrieves_a_single_course(self):
        course = make_course(title="Deep Learning", category="AI/ML")

        response = self.client.get(reverse("course-detail", args=[course.pk]))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Deep Learning")
        self.assertEqual(response.data["category"], "AI/ML")

    def test_missing_course_returns_404(self):
        response = self.client.get(reverse("course-detail", args=[9999]))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class CourseWriteAPITests(APITestCase):
    """
    The viewset is a ModelViewSet with AllowAny, so these endpoints are
    currently open to anonymous writes. These tests pin that behaviour down
    so that adding authentication later is a deliberate, visible change
    rather than a silent one.
    """

    def test_anonymous_user_can_create(self):
        response = self.client.post(
            reverse("course-list"),
            {
                "title": "Prompt Engineering",
                "category": "AI/ML",
                "level": "Intermediate",
                "description": "Learn techniques for writing effective AI prompts.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Course.objects.count(), 1)

    def test_anonymous_user_can_delete(self):
        course = make_course()

        response = self.client.delete(
            reverse("course-detail", args=[course.pk])
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Course.objects.count(), 0)

    def test_rejects_a_category_outside_the_choices(self):
        response = self.client.post(
            reverse("course-list"),
            {
                "title": "Quantum Computing",
                "category": "Quantum",
                "level": "Advanced",
                "description": "Not one of the allowed categories.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("category", response.data)

    def test_requires_a_title(self):
        response = self.client.post(
            reverse("course-list"),
            {
                "category": "Backend",
                "level": "Beginner",
                "description": "Missing a title.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("title", response.data)


class DemoEnrolmentAPITests(APITestCase):
    DEMO_STUDENT_ID = "12e24043-258c-449b-b58b-5c6d4e0322c3"

    def setUp(self):
        from django.test import override_settings
        self.settings_override = override_settings(DEMO_STUDENT_ID=self.DEMO_STUDENT_ID)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.url = reverse("enrolment-list")
        self.course = make_course(title="Python Fundamentals")

    def test_create_uses_fixed_demo_student_and_returns_defaults(self):
        response = self.client.post(
            self.url,
            {"courseId": self.course.pk},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["studentId"], self.DEMO_STUDENT_ID)
        self.assertEqual(response.data["courseId"], self.course.pk)
        self.assertEqual(response.data["status"], "not_started")
        self.assertEqual(response.data["progressPercent"], 0)

    def test_duplicate_enrolment_returns_conflict_without_duplicate_row(self):
        first = self.client.post(self.url, {"courseId": self.course.pk}, format="json")
        second = self.client.post(self.url, {"courseId": self.course.pk}, format="json")

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(Enrolment.objects.count(), 1)

    def test_list_returns_only_fixed_demo_student_enrolments(self):
        Enrolment.objects.create(student_id=self.DEMO_STUDENT_ID, course=self.course)
        other_course = make_course(title="Other Course")
        Enrolment.objects.create(
            student_id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
            course=other_course,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["courseId"], self.course.pk)

    def test_student_id_from_request_cannot_override_demo_student(self):
        response = self.client.post(
            self.url,
            {
                "studentId": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
                "courseId": self.course.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["studentId"], self.DEMO_STUDENT_ID)


# =========================================================
# DEMO STUDENT SWITCH (dev and QA only)
# =========================================================

import io  # noqa: E402

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.core.management import CommandError, call_command  # noqa: E402
from django.test import override_settings  # noqa: E402

from .management.commands.seed_demo_students import (  # noqa: E402
    SHARED_COURSES,
    STUDENTS,
    email_for,
    student_id_for,
)

ARAV_ID = student_id_for(email_for("Aarav", "Sharma"))
NEHA_ID = student_id_for(email_for("Neha", "Joshi"))


@override_settings(DEMO_STUDENT_SWITCH=True)
class DemoStudentSwitchTests(APITestCase):
    def setUp(self):
        for title in SHARED_COURSES:
            make_course(title=title)
        call_command("seed_demo_students", stdout=io.StringIO())

    def test_seed_creates_every_student_plus_the_default(self):
        users = get_user_model().objects.filter(groups__name="Demo students")
        self.assertEqual(users.count(), len(STUDENTS) + 1)
        self.assertTrue(users.filter(username=settings.DEMO_STUDENT_ID).exists())

    def test_seed_enrols_only_the_enrolled_students(self):
        self.assertEqual(Enrolment.objects.filter(student_id=ARAV_ID).count(), len(SHARED_COURSES))
        self.assertFalse(Enrolment.objects.filter(student_id=NEHA_ID).exists())

    def test_seed_is_idempotent(self):
        call_command("seed_demo_students", stdout=io.StringIO())
        self.assertEqual(Enrolment.objects.filter(student_id=ARAV_ID).count(), len(SHARED_COURSES))

    def test_header_switches_the_student(self):
        response = self.client.get("/api/enrolments/", HTTP_X_DEMO_STUDENT=ARAV_ID)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        rows = response.data["results"] if isinstance(response.data, dict) else response.data
        self.assertEqual({r["studentId"] for r in rows}, {ARAV_ID})

    def test_unknown_header_falls_back_to_the_default(self):
        response = self.client.get("/api/demo-students/", HTTP_X_DEMO_STUDENT="not-a-demo-student")
        self.assertEqual(response.data["current"], settings.DEMO_STUDENT_ID)

    def test_lists_demo_students(self):
        response = self.client.get("/api/demo-students/", HTTP_X_DEMO_STUDENT=ARAV_ID)
        self.assertEqual(response.data["current"], ARAV_ID)
        self.assertEqual(len(response.data["students"]), len(STUDENTS) + 1)


@override_settings(DEMO_STUDENT_SWITCH=False)
class DemoStudentSwitchOffTests(APITestCase):
    """Production: the header is ignored and nothing is exposed."""

    def test_header_is_ignored(self):
        Enrolment.objects.create(student_id=settings.DEMO_STUDENT_ID, course=make_course())
        response = self.client.get("/api/enrolments/", HTTP_X_DEMO_STUDENT=ARAV_ID)
        rows = response.data["results"] if isinstance(response.data, dict) else response.data
        self.assertEqual({r["studentId"] for r in rows}, {settings.DEMO_STUDENT_ID})

    def test_list_is_hidden(self):
        self.assertEqual(self.client.get("/api/demo-students/").status_code, status.HTTP_404_NOT_FOUND)

    def test_seed_refuses_to_run(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo_students")
