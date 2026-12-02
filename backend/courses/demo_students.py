"""Demo students for dev and QA, until sign-in (TPIQ-23) exists.

Every request normally runs as the single settings.DEMO_STUDENT_ID. When
settings.DEMO_STUDENT_SWITCH is on (dev and QA only, never production), the
browser may send an ``X-Demo-Student`` header naming one of the seeded demo
students, and the request runs as that student instead.

New views that need "the current student" must call current_student_id(request)
rather than reading settings.DEMO_STUDENT_ID, so they work with the switch.

Demo students are Django users in the "Demo students" group. A user's
``username`` is their student ID (the value stored in ``student_id`` columns),
so looking a student up by email is::

    User.objects.get(email__iexact=email, groups__name=DEMO_GROUP).username
"""

from django.conf import settings
from django.contrib.auth import get_user_model

DEMO_GROUP = "Demo students"
HEADER = "X-Demo-Student"


def demo_students():
    """Active demo students, ordered for display."""
    return (
        get_user_model()
        .objects.filter(groups__name=DEMO_GROUP, is_active=True)
        .order_by("first_name", "last_name")
    )


def current_student_id(request):
    """The student this request acts as.

    Falls back to settings.DEMO_STUDENT_ID when the switch is off, the header is
    missing, or it names someone who is not a demo student.
    """
    if settings.DEMO_STUDENT_SWITCH and request is not None:
        requested = request.headers.get(HEADER, "").strip()
        if requested and requested != settings.DEMO_STUDENT_ID:
            if demo_students().filter(username=requested).exists():
                return requested
    return settings.DEMO_STUDENT_ID
