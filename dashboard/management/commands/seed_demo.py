import json
import zipfile
from datetime import timedelta
from pathlib import Path
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from dashboard.models import (
    Activity, Center, CoachCenter, Course, CoursePrerequisite,
    CourseSkill, Enrollment, Learner, LearnerCenterMembership, LearnerGoal, Skill,
)


def stamp(value):
    return timezone.datetime.fromisoformat(value)


class Command(BaseCommand):
    help = "Load the supplied zip as a small, repeatable demo dataset."

    @transaction.atomic
    def handle(self, *args, **options):
        root = Path(__file__).resolve().parents[3]
        folder = root / "fwdupskilltakehome2days"
        archive_path = root / "fwdupskilltakehome2days.zip"
        names = ("students.json", "courses.json", "enrollments.json", "progress.json")
        if folder.is_dir():
            data = {
                name[:-5]: json.loads((folder / name).read_text(encoding="utf-8"))
                for name in names
            }
        elif archive_path.exists():
            with zipfile.ZipFile(archive_path) as archive:
                data = {name[:-5]: json.loads(archive.read(name)) for name in names}
        else:
            raise FileNotFoundError(f"Seed files missing: {folder} or {archive_path}")
        latest = max(stamp(row["lastActiveAt"]) for row in data["progress"])
        shift = timezone.now() - timedelta(days=1) - latest
        center, _ = Center.objects.get_or_create(name="North Center")
        Center.objects.get_or_create(name="South Center")
        user, created = get_user_model().objects.get_or_create(
            username="coach",
            defaults={"first_name": "Morgan", "last_name": "Lee"},
        )
        if created:
            user.set_password("upskill-demo-2026")
            user.save(update_fields=["password"])
        CoachCenter.objects.get_or_create(coach=user, center=center)

        progress = {(row["studentId"], row["courseId"]): row for row in data["progress"]}
        courses = {}
        for row in data["courses"]:
            total = next(
                (p["totalLessons"] for p in data["progress"] if p["courseId"] == row["id"]),
                10,
            )
            course, _ = Course.objects.update_or_create(
                seed_id=row["id"],
                defaults={"title": row["title"], "total_lessons": total},
            )
            courses[row["id"]] = course
            for slug in row["skillsTaught"]:
                skill, _ = Skill.objects.get_or_create(
                    slug=slug,
                    defaults={"name": slug.replace("-", " ").title()},
                )
                CourseSkill.objects.get_or_create(course=course, skill=skill)
        for row in data["courses"]:
            for prerequisite_id in row["prerequisites"]:
                CoursePrerequisite.objects.get_or_create(
                    course=courses[row["id"]],
                    prerequisite=courses[prerequisite_id],
                )

        learners = {}
        for row in data["students"] + [{
            "id": "demo",
            "name": "Samira Khan · demo learner",
            "goals": ["react", "frontend"],
        }]:
            learner, _ = Learner.objects.update_or_create(
                seed_id=row["id"], defaults={"name": row["name"]}
            )
            learners[row["id"]] = learner
            LearnerCenterMembership.objects.get_or_create(
                learner=learner,
                ended_at=None,
                defaults={
                    "center": center,
                    "started_at": timezone.now() - timedelta(days=60),
                },
            )
            for slug in row["goals"]:
                LearnerGoal.objects.get_or_create(learner=learner, skill=Skill.objects.get(slug=slug))
        for row in data["enrollments"]:
            progress_row = progress[(row["studentId"], row["courseId"])]
            enrollment, created = Enrollment.objects.get_or_create(
                learner=learners[row["studentId"]],
                course=courses[row["courseId"]],
                defaults={
                    "center_at_enrollment": center,
                    "enrolled_at": stamp(row["enrolledAt"]) + shift,
                    "completed_lessons": progress_row["completedLessons"],
                },
            )
            if created or not enrollment.activities.exists():
                Activity.objects.create(
                    enrollment=enrollment,
                    occurred_at=stamp(progress_row["lastActiveAt"]) + shift,
                )
        self.stdout.write(self.style.SUCCESS(
            "Seeded 3 supplied learners, 1 demo learner, 6 courses, and North Center coach."
        ))
