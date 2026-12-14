from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Course, Enrolment, DiscussionPost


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


TEST_PASSWORD = "Test@12345"


def make_user(username, **fields):
    """Create a user who can log in; their username is their student ID."""
    from django.contrib.auth import get_user_model

    return get_user_model().objects.create_user(
        username=username, password=TEST_PASSWORD, **fields
    )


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
    """Reading courses is public; creating, editing and deleting is admin-only."""

    def setUp(self):
        self.admin = make_user("course-admin", is_staff=True)
        self.client.force_authenticate(self.admin)

    def test_anonymous_user_cannot_create(self):
        self.client.force_authenticate(None)
        response = self.client.post(
            reverse("course-list"),
            {"title": "Prompt Engineering", "category": "AI/ML",
             "level": "Intermediate", "description": "Anonymous write."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Course.objects.count(), 0)

    def test_student_cannot_delete(self):
        course = make_course()
        self.client.force_authenticate(make_user("plain-student"))

        response = self.client.delete(reverse("course-detail", args=[course.pk]))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Course.objects.count(), 1)

    def test_admin_can_create(self):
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

    def test_admin_can_delete(self):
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


class StudentEnrolmentAPITests(APITestCase):
    """Enrolments always belong to the logged-in student."""

    DEMO_STUDENT_ID = "12e24043-258c-449b-b58b-5c6d4e0322c3"

    def setUp(self):
        self.url = reverse("enrolment-list")
        self.course = make_course(title="Python Fundamentals")
        self.client.force_authenticate(make_user(self.DEMO_STUDENT_ID))

    def test_anonymous_user_cannot_list_or_enrol(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.post(self.url, {"courseId": self.course.pk}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Enrolment.objects.exists())

    def test_create_uses_logged_in_student_and_returns_defaults(self):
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

    def test_list_returns_only_logged_in_student_enrolments(self):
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

    def test_student_id_from_request_cannot_override_logged_in_student(self):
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
    PASSWORD as DEMO_PASSWORD,
    PROGRAM_LEAD,
    SHARED_COURSES,
    STUDENTS,
    email_for,
    student_id_for,
)

ARAV_ID = student_id_for(email_for("Aarav", "Sharma"))
NEHA_ID = student_id_for(email_for("Neha", "Joshi"))
ANANYA_ID = student_id_for(email_for("Ananya", "Iyer"))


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

    def test_seed_creates_a_staff_program_lead(self):
        lead = get_user_model().objects.get(email=email_for(*PROGRAM_LEAD))
        self.assertTrue(lead.is_staff)
        self.assertFalse(lead.is_superuser)
        self.assertFalse(lead.groups.filter(name="Demo students").exists())
        self.assertTrue(lead.check_password(DEMO_PASSWORD))
        self.assertEqual(Enrolment.objects.filter(student_id=lead.username).count(), len(SHARED_COURSES))

    def test_demo_student_can_log_in_with_email(self):
        response = self.client.post(
            "/api/login/",
            {"identifier": email_for("Aarav", "Sharma"), "password": DEMO_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["user"]["studentId"], ARAV_ID)

    def test_logged_in_student_sees_own_enrolments(self):
        self.client.force_authenticate(get_user_model().objects.get(username=ARAV_ID))
        response = self.client.get("/api/enrolments/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        rows = response.data["results"] if isinstance(response.data, dict) else response.data
        self.assertEqual({r["studentId"] for r in rows}, {ARAV_ID})

    def test_header_cannot_override_logged_in_student(self):
        self.client.force_authenticate(get_user_model().objects.get(username=ARAV_ID))
        response = self.client.get("/api/enrolments/", HTTP_X_DEMO_STUDENT=ANANYA_ID)
        rows = response.data["results"] if isinstance(response.data, dict) else response.data
        self.assertEqual({r["studentId"] for r in rows}, {ARAV_ID})

    def test_lists_demo_students(self):
        self.client.force_authenticate(get_user_model().objects.get(username=ARAV_ID))
        response = self.client.get("/api/demo-students/", HTTP_X_DEMO_STUDENT=NEHA_ID)
        self.assertEqual(response.data["current"], ARAV_ID)
        self.assertEqual(len(response.data["students"]), len(STUDENTS) + 1)


@override_settings(DEMO_STUDENT_SWITCH=False)
class DemoStudentSwitchOffTests(APITestCase):
    """Production: the header is ignored and nothing is exposed."""

    def test_header_does_not_grant_access(self):
        Enrolment.objects.create(student_id=ARAV_ID, course=make_course())
        response = self.client.get("/api/enrolments/", HTTP_X_DEMO_STUDENT=ARAV_ID)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_list_is_hidden(self):
        self.assertEqual(self.client.get("/api/demo-students/").status_code, status.HTTP_404_NOT_FOUND)

    def test_seed_refuses_to_run(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo_students")


# =========================================================
# DISCUSSION GROUP MULTI-USER ACCESS (TPIQ-59)
# =========================================================

from django.test import override_settings  # noqa: E402
ANANYA_ID = student_id_for(email_for("Ananya", "Iyer"))


@override_settings(DEMO_STUDENT_SWITCH=True)
class DiscussionMultiUserAccessTests(APITestCase):
    def setUp(self):
        for title in SHARED_COURSES:
            make_course(title=title)
        self.course = Course.objects.get(title=SHARED_COURSES[0])
        call_command("seed_demo_students", stdout=io.StringIO())
        self.groups_url = f"/api/courses/{self.course.pk}/discussion/groups"
        self.posts_url = f"/api/courses/{self.course.pk}/discussion/posts"

    def as_student(self, student_id):
        """Log the test client in as this demo student for the next request.

        Returns no extra request kwargs; used as ``**self.as_student(id)`` so
        each call reads as the student it runs as.
        """
        self.client.force_authenticate(get_user_model().objects.get(username=student_id))
        return {}

    def create_group(self, name, visibility, student_id=ARAV_ID):
        response = self.client.post(
            self.groups_url,
            {"name": name, "visibility": visibility},
            format="json",
            **self.as_student(student_id),
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        return response.data["id"]

    def test_open_group_join_moves_member_into_my_groups_and_allows_posts(self):
        group_id = self.create_group("Open QA Group", "open")

        before = self.client.get(self.groups_url, **self.as_student(ANANYA_ID))
        group = next(g for g in before.data["results"] if g["id"] == group_id)
        self.assertFalse(group["isMember"])

        join = self.client.post(
            f"/api/discussion/groups/{group_id}/join",
            {}, format="json", **self.as_student(ANANYA_ID),
        )
        self.assertEqual(join.status_code, status.HTTP_200_OK, join.data)
        self.assertTrue(join.data["isMember"])

        after = self.client.get(self.groups_url, **self.as_student(ANANYA_ID))
        joined = next(g for g in after.data["results"] if g["id"] == group_id)
        self.assertTrue(joined["isMember"])

        created = self.client.post(
            self.posts_url,
            {"channel": f"group:{group_id}", "body": "Hello from Ananya"},
            format="json", **self.as_student(ANANYA_ID),
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(created.data["authorId"], ANANYA_ID)

    def test_invite_only_group_is_hidden_until_owner_invites_student(self):
        group_id = self.create_group("Private QA Group", "invite_only")

        listing = self.client.get(self.groups_url, **self.as_student(ANANYA_ID))
        self.assertNotIn(group_id, [g["id"] for g in listing.data["results"]])

        blocked_members = self.client.get(
            f"/api/discussion/groups/{group_id}/members",
            **self.as_student(ANANYA_ID),
        )
        self.assertEqual(blocked_members.status_code, status.HTTP_403_FORBIDDEN)

        blocked_join = self.client.post(
            f"/api/discussion/groups/{group_id}/join",
            {}, format="json", **self.as_student(ANANYA_ID),
        )
        self.assertEqual(blocked_join.status_code, status.HTTP_403_FORBIDDEN)

        blocked_posts = self.client.get(
            self.posts_url, {"channel": f"group:{group_id}"},
            **self.as_student(ANANYA_ID),
        )
        self.assertEqual(blocked_posts.status_code, status.HTTP_403_FORBIDDEN)

        invited = self.client.post(
            f"/api/discussion/groups/{group_id}/members",
            {"studentIds": [ANANYA_ID]}, format="json",
            **self.as_student(ARAV_ID),
        )
        self.assertEqual(invited.status_code, status.HTTP_200_OK, invited.data)
        self.assertIn(ANANYA_ID, invited.data["added"])

        after_invite = self.client.get(self.groups_url, **self.as_student(ANANYA_ID))
        private_group = next(g for g in after_invite.data["results"] if g["id"] == group_id)
        self.assertTrue(private_group["isMember"])

        posted = self.client.post(
            self.posts_url,
            {"channel": f"group:{group_id}", "body": "Invited member can post"},
            format="json", **self.as_student(ANANYA_ID),
        )
        self.assertEqual(posted.status_code, status.HTTP_201_CREATED, posted.data)

    def test_discussion_attachment_is_stored_in_postgres_and_served_to_enrolled_student(self):
        image_bytes = b"\\x89PNG\\r\\n\\x1a\\npostgres-media-test"
        uploaded = SimpleUploadedFile(
            "discussion-test.png",
            image_bytes,
            content_type="image/png",
        )
        created = self.client.post(
            self.posts_url,
            {"channel": "class", "body": "Attachment persistence test", "attachment": uploaded},
            format="multipart",
            **self.as_student(ARAV_ID),
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)

        post = DiscussionPost.objects.get(pk=created.data["id"])
        self.assertEqual(bytes(post.attachment_data), image_bytes)
        self.assertEqual(post.attachment_name, "discussion-test.png")
        self.assertEqual(post.attachment_size, len(image_bytes))
        self.assertFalse(bool(post.attachment))

        # The link must be relative so the browser requests it from the web app's
        # domain (through the /api proxy), where the session cookie is sent.
        self.assertEqual(
            created.data["attachmentUrl"], f"/api/discussion/posts/{post.pk}/attachment"
        )

        fetched = self.client.get(
            f"/api/discussion/posts/{post.pk}/attachment",
            **self.as_student(ARAV_ID),
        )
        self.assertEqual(fetched.status_code, status.HTTP_200_OK)
        self.assertEqual(fetched.content, image_bytes)
        self.assertEqual(fetched["Content-Type"], "image/png")

    def test_old_attachment_missing_from_disk_is_reported_not_linked(self):
        # Posts made before attachments moved into PostgreSQL point at a file on the
        # backend's disk. When that file is gone, the API must not hand out a link
        # that ends in Django's 404 page.
        created = self.client.post(
            self.posts_url, {"channel": "class", "body": "Old upload"},
            format="json", **self.as_student(ARAV_ID),
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        post = DiscussionPost.objects.get(pk=created.data["id"])
        post.attachment.name = "discussion/2026/12/lost-file.png"
        post.save(update_fields=["attachment"])

        listed = self.client.get(self.posts_url, **self.as_student(ARAV_ID))
        items = listed.data.get("results", listed.data) if isinstance(listed.data, dict) else listed.data
        data = next(p for p in items if p["id"] == post.pk)
        self.assertIsNone(data["attachmentUrl"])
        self.assertTrue(data["attachmentUnavailable"])
        self.assertEqual(data["attachmentName"], "lost-file.png")

        fetched = self.client.get(
            f"/api/discussion/posts/{post.pk}/attachment", **self.as_student(ARAV_ID)
        )
        self.assertEqual(fetched.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn("no longer available", fetched.data["detail"])

    def test_non_enrolled_student_gets_403_for_discussions(self):
        response = self.client.get(self.groups_url, **self.as_student(NEHA_ID))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        posts = self.client.get(self.posts_url, **self.as_student(NEHA_ID))
        self.assertEqual(posts.status_code, status.HTTP_403_FORBIDDEN)

    def test_group_owner_and_posts_are_scoped_to_selected_demo_student(self):
        group_id = self.create_group("Owner Identity QA", "open", student_id=ARAV_ID)

        as_ananya = self.client.get(self.groups_url, **self.as_student(ANANYA_ID))
        group = next(g for g in as_ananya.data["results"] if g["id"] == group_id)
        self.assertFalse(group["isOwner"])
        self.assertFalse(group["isMember"])

        as_aarav = self.client.get(self.groups_url, **self.as_student(ARAV_ID))
        owner_group = next(g for g in as_aarav.data["results"] if g["id"] == group_id)
        self.assertTrue(owner_group["isOwner"])
        self.assertTrue(owner_group["isMember"])


# =========================================================
# COURSE RATINGS (TPIQ-61)
# =========================================================

from django.test import override_settings  # noqa: E402

from .models import CourseRating  # noqa: E402


class CourseRatingAPITests(APITestCase):
    def setUp(self):
        self.course = make_course()
        self.student = make_user("rating-student")
        Enrolment.objects.create(student_id=self.student.username, course=self.course)
        self.url = reverse("course-rating", kwargs={"pk": self.course.pk})
        self.client.force_authenticate(self.student)

    def test_anonymous_user_cannot_rate(self):
        self.client.force_authenticate(None)
        response = self.client.put(self.url, {"stars": 5, "comment": ""}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_enrolled_student_can_create_rating(self):
        response = self.client.put(self.url, {"stars": 4, "comment": "Helpful course"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(CourseRating.objects.filter(course=self.course).count(), 1)

    def test_resubmitting_updates_existing_rating(self):
        self.client.put(self.url, {"stars": 3, "comment": "First"}, format="json")
        response = self.client.put(self.url, {"stars": 5, "comment": "Updated"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(CourseRating.objects.filter(course=self.course).count(), 1)
        self.assertEqual(CourseRating.objects.get(course=self.course).stars, 5)

    def test_unenrolled_student_is_forbidden(self):
        Enrolment.objects.all().delete()
        response = self.client.put(self.url, {"stars": 5, "comment": ""}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_invalid_star_values_are_rejected(self):
        for value in (0, 6, 2.5):
            response = self.client.put(self.url, {"stars": value, "comment": ""}, format="json")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_feedback_over_1000_characters_is_rejected(self):
        response = self.client.put(self.url, {"stars": 4, "comment": "x" * 1001}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rating_get_returns_404_until_rated(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


# =========================================================
# LOGIN, SESSION AND CSRF (TPIQ-23)
# =========================================================

from rest_framework.test import APIClient  # noqa: E402


class LoginAPITests(APITestCase):
    def setUp(self):
        self.user = make_user(
            "login-student", email="login.student@example.com",
            first_name="Login", last_name="Student",
        )

    def login(self, identifier, password=TEST_PASSWORD, client=None, **extra):
        return (client or self.client).post(
            "/api/login/", {"identifier": identifier, "password": password},
            format="json", **extra,
        )

    def test_login_with_email_or_username_starts_a_session(self):
        for identifier in ("LOGIN.STUDENT@example.com", "login-student"):
            response = self.login(identifier)
            self.assertEqual(response.status_code, status.HTTP_200_OK, identifier)
            self.assertEqual(response.json()["user"]["studentId"], "login-student")

        me = self.client.get("/api/me/")
        self.assertEqual(me.status_code, status.HTTP_200_OK)
        self.assertEqual(me.json()["user"]["name"], "Login Student")

    def test_wrong_password_and_unknown_user_get_the_same_401(self):
        wrong = self.login("login-student", password="wrong")
        unknown = self.login("nobody@example.com")
        self.assertEqual(wrong.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(unknown.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(wrong.json(), unknown.json())

    def test_inactive_user_cannot_log_in(self):
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.login("login-student").status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_requires_a_session(self):
        self.assertEqual(self.client.get("/api/me/").status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_ends_the_session(self):
        self.login("login-student")
        self.assertEqual(self.client.post("/api/logout/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/me/").status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_requires_the_csrf_token(self):
        client = APIClient(enforce_csrf_checks=True)

        blocked = self.login("login-student", client=client)
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)

        token = client.get("/api/csrf/").json()["csrfToken"]
        allowed = self.login("login-student", client=client, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)

    def test_writes_from_a_session_require_the_csrf_token(self):
        client = APIClient(enforce_csrf_checks=True)
        token = client.get("/api/csrf/").json()["csrfToken"]
        self.login("login-student", client=client, HTTP_X_CSRFTOKEN=token)
        course = make_course()

        blocked = client.post("/api/enrolments/", {"courseId": course.pk}, format="json")
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)

        token = client.get("/api/csrf/").json()["csrfToken"]
        allowed = client.post(
            "/api/enrolments/", {"courseId": course.pk}, format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(allowed.status_code, status.HTTP_201_CREATED)


# =========================================================
# LEAD VIEW (course ratings report, TPIQ-61)
# =========================================================

class LeadViewAccessTests(APITestCase):
    def setUp(self):
        self.course = make_course()
        self.summary_url = f"/api/courses/{self.course.pk}/ratings/summary/"
        self.feedback_url = f"/api/courses/{self.course.pk}/ratings/"
        self.lead = make_user("program-lead", is_staff=True)
        self.student = make_user("report-student")

    @override_settings(DEBUG=True)
    def test_staff_can_open_reports_in_dev_and_qa(self):
        self.client.force_authenticate(self.lead)
        self.assertEqual(self.client.get(self.summary_url).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(self.feedback_url).status_code, status.HTTP_200_OK)
        # /api/me/ is a plain Django view, so it needs a real session login.
        self.client.force_authenticate(None)
        self.client.login(username="program-lead", password=TEST_PASSWORD)
        self.assertTrue(self.client.get("/api/me/").json()["user"]["canViewReports"])

    @override_settings(DEBUG=True)
    def test_students_cannot_open_reports(self):
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get(self.summary_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.feedback_url).status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(None)
        self.client.login(username="report-student", password=TEST_PASSWORD)
        self.assertFalse(self.client.get("/api/me/").json()["user"]["canViewReports"])

    @override_settings(DEBUG=False)
    def test_reports_stay_off_in_production_even_for_staff(self):
        self.client.force_authenticate(self.lead)
        self.assertEqual(self.client.get(self.summary_url).status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(None)
        self.client.login(username="program-lead", password=TEST_PASSWORD)
        self.assertFalse(self.client.get("/api/me/").json()["user"]["canViewReports"])
