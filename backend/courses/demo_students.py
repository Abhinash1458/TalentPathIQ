"""
Student identity management for TalentPath IQ.

Authenticated Django users take priority over the
legacy demo student switch.

The demo student switch is retained for development
and QA compatibility only.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied


DEMO_GROUP = "Demo students"

HEADER = "X-Demo-Student"


# =========================================================
# GET ACTIVE DEMO STUDENTS
# =========================================================

def demo_students():
    """Return active demo students, ordered for display."""

    return (
        get_user_model()
        .objects.filter(
            groups__name=DEMO_GROUP,
            is_active=True
        )
        .order_by("first_name", "last_name")
        .distinct()
    )


# =========================================================
# GET CURRENT STUDENT ID
# =========================================================

def current_student_id(request):
    """
    Return the authenticated student's ID.

    Authenticated users cannot be overridden by the
    X-Demo-Student header.

    Legacy demo identity is available only when DEBUG
    and DEMO_STUDENT_SWITCH are explicitly enabled.
    """

    # 1. Prioritize the authenticated Django user.

    if request is not None:

        user = getattr(request, "user", None)

        if (
            user is not None
            and user.is_authenticated
            and user.is_active
        ):
            return user.username

    # 2. Allow legacy demo mode only in development.

    if (
        settings.DEBUG
        and getattr(settings, "DEMO_STUDENT_SWITCH", False)
        and request is not None
    ):

        requested = request.headers.get(
            HEADER, ""
        ).strip()

        if requested:

            if demo_students().filter(
                username=requested
            ).exists():

                return requested

        return settings.DEMO_STUDENT_ID

    # 3. Reject unauthenticated requests outside demo mode.

    raise PermissionDenied(
        "Authentication required. Please log in."
    )