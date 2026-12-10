from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    CourseViewSet,
    EnrolmentViewSet,
    AssignmentViewSet,
    AssignmentSubmissionViewSet,
    CourseQuizViewSet,
    QuizAttemptViewSet,
    DemoStudentViewSet,
)

from .auth_views import (
    csrf_token_view,
    login_view,
    current_user_view,
    logout_view,
)

from . import discussion as discussion_views


# =========================================================
# REST API ROUTER
# =========================================================

router = DefaultRouter()

router.register(
    r"courses",
    CourseViewSet,
    basename="course"
)

router.register(
    r"enrolments",
    EnrolmentViewSet,
    basename="enrolment"
)

router.register(
    r"assignments",
    AssignmentViewSet,
    basename="assignment"
)

router.register(
    r"submissions",
    AssignmentSubmissionViewSet,
    basename="submission"
)

router.register(
    r"quizzes",
    CourseQuizViewSet,
    basename="quiz"
)

router.register(
    r"quiz-attempts",
    QuizAttemptViewSet,
    basename="quiz-attempt"
)

router.register(
    r"demo-students",
    DemoStudentViewSet,
    basename="demo-student"
)


# =========================================================
# URL PATTERNS
# =========================================================

urlpatterns = [

    # REST API routes
    path("", include(router.urls)),

    # =====================================================
    # AUTHENTICATION ROUTES
    # =====================================================

    path(
        "csrf/",
        csrf_token_view,
        name="csrf"
    ),

    path(
        "login/",
        login_view,
        name="login"
    ),

    path(
        "me/",
        current_user_view,
        name="current-user"
    ),

    path(
        "logout/",
        logout_view,
        name="logout"
    ),

    # =====================================================
    # DISCUSSION GROUP ROUTES
    # =====================================================

    path(
        "courses/<int:course_id>/discussion/groups",
        discussion_views.discussion_groups,
        name="discussion-groups"
    ),

    path(
        "discussion/groups/<int:group_id>/members",
        discussion_views.discussion_group_members,
        name="discussion-group-members"
    ),

    path(
        "discussion/groups/<int:group_id>/<str:action>",
        discussion_views.discussion_group_membership,
        name="discussion-group-membership"
    ),

    path(
        "discussion/groups/<int:group_id>",
        discussion_views.discussion_group_detail,
        name="discussion-group-detail"
    ),

    # =====================================================
    # DISCUSSION POST ROUTES
    # =====================================================

    path(
        "courses/<int:course_id>/discussion/posts",
        discussion_views.discussion_posts,
        name="discussion-posts"
    ),

    path(
        "discussion/posts/<int:post_id>/attachment",
        discussion_views.discussion_post_attachment,
        name="discussion-post-attachment"
    ),

    path(
        "discussion/posts/<int:post_id>/<str:action>",
        discussion_views.discussion_post_detail,
        name="discussion-post-action"
    ),

    path(
        "discussion/posts/<int:post_id>",
        discussion_views.discussion_post_detail,
        name="discussion-post-detail"
    ),
]