import json

from django.conf import settings
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
)

from django.db.models import Q
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from .models import Enrolment


User = get_user_model()


# =====================================================
# USER RESPONSE DATA
# =====================================================

def get_user_data(user):

    return {
        "id": user.id,
        "studentId": user.username,
        "username": user.username,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "name": user.get_full_name() or user.username,
        "email": user.email,
        "isStaff": user.is_staff,
        # Same rule as CourseViewSet._summary_allowed (Lead View reports).
        "canViewReports": bool(settings.DEBUG and user.is_staff),
        "enrolledCourses": Enrolment.objects.filter(
            student_id=user.username
        ).count(),
    }


# =====================================================
# CSRF TOKEN API
# =====================================================

@require_GET
def csrf_token_view(request):

    return JsonResponse({
        "csrfToken": get_token(request)
    })


# =====================================================
# LOGIN API
# =====================================================

@require_POST
@csrf_protect
def login_view(request):

    try:
        data = json.loads(request.body)

    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"detail": "Invalid request data."},
            status=400,
        )

    if not isinstance(data, dict):
        return JsonResponse(
            {"detail": "Invalid request data."},
            status=400,
        )

    identifier = data.get("identifier", "")
    password = data.get("password", "")

    if not isinstance(identifier, str) or not isinstance(password, str):
        return JsonResponse(
            {"detail": "Invalid login credentials."},
            status=400,
        )

    identifier = identifier.strip()

    if not identifier or not password:
        return JsonResponse(
            {
                "detail": (
                    "Username/email and password are required."
                )
            },
            status=400,
        )

    # Find user by username or email.
    matched_users = list(
        User.objects.filter(
            Q(username__iexact=identifier)
            | Q(email__iexact=identifier)
        )[:2]
    )

    # Reject unknown or ambiguous identifiers.
    if len(matched_users) != 1:
        return JsonResponse(
            {"detail": "Invalid username/email or password."},
            status=401,
        )

    matched_user = matched_users[0]

    # Verify the existing Django password hash.
    user = authenticate(
        request,
        username=matched_user.username,
        password=password,
    )

    if user is None or not user.is_active:
        return JsonResponse(
            {"detail": "Invalid username/email or password."},
            status=401,
        )

    # Create authenticated Django session.
    login(request, user)

    return JsonResponse({
        "success": True,
        "message": "Login successful.",
        "user": get_user_data(user),
        "csrfToken": get_token(request),
    })


# =====================================================
# CURRENT LOGGED-IN USER API
# =====================================================

@require_GET
def current_user_view(request):

    if not request.user.is_authenticated:
        return JsonResponse(
            {"detail": "Authentication required."},
            status=401,
        )

    return JsonResponse({
        "success": True,
        "user": get_user_data(request.user),
    })


# =====================================================
# LOGOUT API
# =====================================================

@require_POST
@csrf_protect
def logout_view(request):

    logout(request)

    return JsonResponse({
        "success": True,
        "message": "Logout successful.",
    })