from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Course, Enrolment, DiscussionGroup, DiscussionGroupMember, DiscussionPost


def _student(request):
    """Resolve the authenticated student for this request."""
    return str(request.user.username)


def _is_trainer(request):
    return bool(
        settings.DEBUG
        and getattr(settings, "DEMO_TRAINER_ENABLED", False)
        and request.user.is_authenticated
        and request.user.is_staff
    )


def _enrolled(course_id, request):
    return Enrolment.objects.filter(student_id=_student(request), course_id=course_id).exists()


def _group_member(group, request):
    return DiscussionGroupMember.objects.filter(group=group, student_id=_student(request)).exists()


def _group_data(group, request):
    return {"id": group.id, "courseId": group.course_id, "name": group.name,
            "description": group.description, "visibility": group.visibility,
            "ownerId": group.owner_id, "isOwner": group.owner_id == _student(request),
            "isMember": _group_member(group, request), "memberCount": group.members.count(),
            "createdAt": group.created_at}


def _post_data(post, request, include_replies=False):
    if post.status == "removed":
        body = "This post was removed by a trainer."
    elif post.status == "deleted":
        body = "This post was deleted."
    else:
        body = post.body
    data = {"id": post.id, "courseId": post.course_id, "groupId": post.group_id,
            "parentId": post.parent_id, "authorId": post.author_id,
            "authorName": post.author_name, "authorRole": post.author_role,
            "body": body, "pinned": post.pinned, "status": post.status,
            "edited": bool(post.edited_at), "createdAt": post.created_at,
            "editedAt": post.edited_at, "replyCount": post.replies.count(),
            "isAuthor": post.author_id == _student(request), "canModerate": _is_trainer(request),
            "attachmentUrl": request.build_absolute_uri(post.attachment.url) if post.attachment else None,
            "attachmentName": post.attachment.name.rsplit("/", 1)[-1] if post.attachment else None}
    if include_replies:
        data["replies"] = [_post_data(reply, request) for reply in post.replies.order_by("created_at")]
    return data


def _visible_group_queryset(course_id, request):
    return DiscussionGroup.objects.filter(course_id=course_id).filter(
        Q(visibility="open") | Q(members__student_id=_student(request))
    ).distinct()


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def discussion_groups(request, course_id):
    if not _enrolled(course_id, request):
        return Response({"detail": "Course enrolment required."}, status=403)
    if not Course.objects.filter(pk=course_id).exists():
        return Response({"detail": "Course not found."}, status=404)
    if request.method == "GET":
        groups = _visible_group_queryset(course_id, request).order_by("name")
        return Response({"results": [_group_data(g, request) for g in groups]})

    name = str(request.data.get("name", "")).strip()
    description = str(request.data.get("description", "")).strip()
    visibility = request.data.get("visibility", "open")
    if not 3 <= len(name) <= 50:
        return Response({"detail": "Group name must be 3–50 characters."}, status=400)
    if len(description) > 200:
        return Response({"detail": "Description must be 200 characters or fewer."}, status=400)
    if visibility not in ("open", "invite_only"):
        return Response({"detail": "Choose Open or Invite only."}, status=400)
    if DiscussionGroup.objects.filter(course_id=course_id, name__iexact=name).exists():
        return Response({"detail": f'A group called "{name}" already exists in this course.'}, status=409)
    try:
        with transaction.atomic():
            group = DiscussionGroup.objects.create(course_id=course_id, name=name,
                description=description, visibility=visibility, owner_id=_student(request))
            DiscussionGroupMember.objects.create(group=group, student_id=_student(request), role="owner")
    except IntegrityError:
        return Response({"detail": f'A group called "{name}" already exists in this course.'}, status=409)
    return Response(_group_data(group, request), status=201)


@api_view(["POST", "GET"])
@permission_classes([IsAuthenticated])
def discussion_group_members(request, group_id):
    group = DiscussionGroup.objects.filter(pk=group_id).first()
    if not group or not _enrolled(group.course_id, request):
        return Response({"detail": "Group not found."}, status=404 if not group else 403)
    if not _group_member(group, request) and group.visibility == "invite_only":
        return Response({"detail": "You are not a member of this invite-only group."}, status=403)
    if request.method == "GET":
        if request.query_params.get("available") == "1":
            if group.owner_id != _student(request):
                return Response({"detail": "Only the group owner can view invite candidates."}, status=403)
            existing_ids = group.members.values_list("student_id", flat=True)
            candidates = Enrolment.objects.filter(course_id=group.course_id).exclude(student_id__in=existing_ids).values_list("student_id", flat=True).distinct()
            return Response({"results": [{"studentId": student_id} for student_id in candidates]})
        return Response({"results": [{"studentId": m.student_id, "role": m.role, "joinedAt": m.joined_at} for m in group.members.all()]})
    if group.owner_id != _student(request):
        return Response({"detail": "Only the group owner can invite members."}, status=403)
    student_ids = request.data.get("studentIds", [])
    if not isinstance(student_ids, list):
        return Response({"detail": "studentIds must be a list."}, status=400)
    enrolled_ids = set(Enrolment.objects.filter(course_id=group.course_id, student_id__in=student_ids).values_list("student_id", flat=True))
    added = []
    for student_id in enrolled_ids:
        member, created = DiscussionGroupMember.objects.get_or_create(group=group, student_id=student_id, defaults={"role": "member"})
        if created: added.append(student_id)
    return Response({"added": added})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def discussion_group_membership(request, group_id, action):
    group = DiscussionGroup.objects.filter(pk=group_id).first()
    if not group or not _enrolled(group.course_id, request):
        return Response({"detail": "Group not found."}, status=404 if not group else 403)
    if action == "join":
        if group.visibility != "open":
            return Response({"detail": "This group is invite-only."}, status=403)
        DiscussionGroupMember.objects.get_or_create(group=group, student_id=_student(request))
        return Response(_group_data(group, request))
    if action == "leave":
        if group.owner_id == _student(request):
            return Response({"detail": "The owner cannot leave the group. Transfer ownership or delete it."}, status=409)
        DiscussionGroupMember.objects.filter(group=group, student_id=_student(request)).delete()
        return Response({"detail": "You left the group."})
    return Response(status=404)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def discussion_group_detail(request, group_id):
    group = DiscussionGroup.objects.filter(pk=group_id).first()
    if not group or not _enrolled(group.course_id, request):
        return Response({"detail": "Group not found."}, status=404 if not group else 403)
    if group.owner_id != _student(request):
        return Response({"detail": "Only the group owner can manage this group."}, status=403)
    if request.method == "DELETE":
        group.delete()
        return Response(status=204)
    name = str(request.data.get("name", group.name)).strip()
    description = str(request.data.get("description", group.description)).strip()
    visibility = request.data.get("visibility", group.visibility)
    if not 3 <= len(name) <= 50 or len(description) > 200 or visibility not in ("open", "invite_only"):
        return Response({"detail": "Check the group name, description and visibility."}, status=400)
    if DiscussionGroup.objects.filter(course_id=group.course_id, name__iexact=name).exclude(pk=group.pk).exists():
        return Response({"detail": f'A group called "{name}" already exists in this course.'}, status=409)
    group.name, group.description, group.visibility = name, description, visibility
    group.save(update_fields=["name", "description", "visibility"])
    return Response(_group_data(group, request))


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def discussion_posts(request, course_id):
    if not _enrolled(course_id, request):
        return Response({"detail": "Course enrolment required."}, status=403)
    channel = request.query_params.get("channel", "class") if request.method == "GET" else request.data.get("channel", "class")
    group = None
    if str(channel).startswith("group:"):
        try: group = DiscussionGroup.objects.get(pk=int(str(channel).split(":", 1)[1]), course_id=course_id)
        except (ValueError, DiscussionGroup.DoesNotExist): return Response({"detail": "Group not found."}, status=404)
        if not _group_member(group, request): return Response({"detail": "Join this group to view its posts."}, status=403)
    elif channel != "class":
        return Response({"detail": "Invalid channel."}, status=400)
    if request.method == "GET":
        qs = DiscussionPost.objects.filter(course_id=course_id, group=group, parent__isnull=True).order_by("-pinned", "-pinned_at", "-created_at", "-id")
        before = request.query_params.get("before")
        if before:
            try: qs = qs.filter(id__lt=int(before))
            except ValueError: return Response({"detail": "Invalid before cursor."}, status=400)
        items = list(qs[:30])
        return Response({"results": [_post_data(p, request, True) for p in items], "next": items[-1].id if len(items) == 30 else None})
    body = str(request.data.get("body", ""))
    parent_id = request.data.get("parentId")
    if not body.strip() and not request.FILES.get("attachment"):
        return Response({"detail": "Write a message or attach a file."}, status=400)
    if len(body) > 5000: return Response({"detail": "Post must be 5,000 characters or fewer."}, status=400)
    parent = None
    if parent_id:
        parent = DiscussionPost.objects.filter(pk=parent_id, course_id=course_id, group=group, parent__isnull=True).first()
        if not parent: return Response({"detail": "Reply thread not found."}, status=404)
    uploaded = request.FILES.get("attachment")
    if uploaded:
        extension = uploaded.name.rsplit(".", 1)[-1].lower() if "." in uploaded.name else ""
        if extension not in {"pdf", "png", "jpg", "jpeg", "zip"}:
            return Response({"detail": "Only PDF, PNG, JPG or ZIP files are allowed."}, status=400)
        if uploaded.size > 10 * 1024 * 1024:
            return Response({"detail": "Attachment must not exceed 10 MB."}, status=400)
    post = DiscussionPost.objects.create(course_id=course_id, group=group, parent=parent,
        author_id=_student(request),
        author_name=request.user.get_full_name().strip() or "Student", body=body,
        attachment=uploaded)
    return Response(_post_data(post, request), status=201)


@api_view(["PATCH", "DELETE", "POST"])
@permission_classes([IsAuthenticated])
def discussion_post_detail(request, post_id, action=None):
    post = DiscussionPost.objects.filter(pk=post_id).select_related("group").first()
    if not post or not _enrolled(post.course_id, request):
        return Response({"detail": "Post not found."}, status=404 if not post else 403)
    if post.group_id and not _group_member(post.group, request):
        return Response({"detail": "Group membership required."}, status=403)
    if action in ("remove", "pin"):
        if request.method != "POST":
            return Response(status=405)
        if not _is_trainer(request): return Response({"detail": "Trainer role required."}, status=403)
        if action == "remove":
            post.status, post.removed_by = "removed", _student(request)
            post.pinned = False
            post.pinned_at = None
            post.save(update_fields=["status", "removed_by", "pinned", "pinned_at"])
        else:
            post.pinned = not post.pinned
            post.pinned_at = timezone.now() if post.pinned else None
            post.save(update_fields=["pinned", "pinned_at"])
        return Response(_post_data(post, request, True))
    if post.author_id != _student(request):
        return Response({"detail": "You can only manage your own posts."}, status=403)
    if request.method == "PATCH":
        body = str(request.data.get("body", ""))
        if not body.strip() or len(body) > 5000: return Response({"detail": "Post text is required and must be 5,000 characters or fewer."}, status=400)
        post.body, post.edited_at = body, timezone.now()
        post.save(update_fields=["body", "edited_at"])
        return Response(_post_data(post, request, True))
    if request.method == "DELETE":
        if post.replies.exists():
            post.status = "deleted"
            post.save(update_fields=["status"])
        else:
            post.delete()
        return Response(status=204)
    return Response(status=405)
