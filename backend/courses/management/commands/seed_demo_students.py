"""Create the demo students used to test multi-user stories in dev and QA.

Safe to run on every boot: users and enrolments are upserted, never duplicated.
Student IDs are derived from the email address, so they are the same in every
environment and on every machine.

Refuses to run unless DEMO_STUDENT_SWITCH is on, so it can't touch production.
"""

import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from courses.demo_students import DEMO_GROUP
from courses.models import Course, Enrolment

PASSWORD = "Demo@12345"
EMAIL_DOMAIN = "demo.talentpathiq.dev"

# Every demo student is enrolled in these, so they can share a course for
# teams (TPIQ-60), ratings (TPIQ-61) and discussion groups (TPIQ-59).
SHARED_COURSES = [
    "JavaScript Development",
    "Python Full Stack Development",
    "SQL Fundamentals",
    "C Programming",
]

# (first name, last name, enrolled in SHARED_COURSES?)
STUDENTS = [
    ("Aarav", "Sharma", True),
    ("Diya", "Reddy", True),
    ("Rohan", "Verma", True),
    ("Ananya", "Iyer", True),
    ("Karthik", "Nair", True),
    ("Meera", "Pillai", True),
    ("Vikram", "Rao", True),
    ("Sneha", "Kulkarni", True),
    ("Arjun", "Menon", True),
    ("Priya", "Das", True),
    # Not enrolled anywhere: for the 403 / "isn't enrolled" cases.
    ("Neha", "Joshi", False),
]

# Staff account for Lead View (course ratings report) and discussion
# moderation, which need is_staff. Enrolled in SHARED_COURSES so it can open
# their course pages. Not a superuser, and not in the "Demo students" group.
PROGRAM_LEAD = ("Program", "Lead")


def email_for(first, last):
    return f"{first}.{last}@{EMAIL_DOMAIN}".lower()


def student_id_for(email):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"talentpathiq-demo:{email}"))


class Command(BaseCommand):
    help = "Create or update the demo students (dev and QA only)."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEMO_STUDENT_SWITCH:
            raise CommandError(
                "DEMO_STUDENT_SWITCH is off. Demo students are for dev and QA only."
            )

        User = get_user_model()
        group, _ = Group.objects.get_or_create(name=DEMO_GROUP)

        courses = {c.title: c for c in Course.objects.filter(title__in=SHARED_COURSES)}
        missing = [t for t in SHARED_COURSES if t not in courses]
        if missing:
            self.stderr.write(f"[demo] courses not found, skipped: {', '.join(missing)}")

        # The existing default demo student, so it can be looked up by email too.
        rows = [(settings.DEMO_STUDENT_ID, "Demo", "Student", f"demo.student@{EMAIL_DOMAIN}", None)]
        for first, last, enrolled in STUDENTS:
            email = email_for(first, last)
            rows.append((student_id_for(email), first, last, email, enrolled))

        for student_id, first, last, email, enrolled in rows:
            user, created = User.objects.get_or_create(
                username=student_id,
                defaults={"email": email, "first_name": first, "last_name": last},
            )
            if created:
                user.set_password(PASSWORD)
            user.email, user.first_name, user.last_name = email, first, last
            user.is_active = True
            user.save()
            user.groups.add(group)

            # None = the default demo student: leave its existing enrolments alone.
            if enrolled:
                for course in courses.values():
                    Enrolment.objects.get_or_create(student_id=student_id, course=course)

        first, last = PROGRAM_LEAD
        email = email_for(first, last)
        lead, created = User.objects.get_or_create(
            username=student_id_for(email),
            defaults={"email": email, "first_name": first, "last_name": last},
        )
        if created:
            lead.set_password(PASSWORD)
        lead.email, lead.first_name, lead.last_name = email, first, last
        lead.is_active, lead.is_staff, lead.is_superuser = True, True, False
        lead.save()
        for course in courses.values():
            Enrolment.objects.get_or_create(student_id=lead.username, course=course)

        self.stdout.write(
            f"[demo] {len(rows)} demo students ready, "
            f"{sum(1 for r in rows if r[4])} enrolled in {len(courses)} shared courses; "
            f"staff account {email}"
        )
