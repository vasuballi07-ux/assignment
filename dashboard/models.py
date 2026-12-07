from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class Center(models.Model):
    name = models.CharField(max_length=120, unique=True)

    def __str__(self):
        return self.name


class CoachCenter(models.Model):
    coach = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="coach_centers")
    center = models.ForeignKey(Center, on_delete=models.CASCADE, related_name="coaches")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["coach", "center"], name="unique_coach_center")]


class Skill(models.Model):
    slug = models.SlugField(primary_key=True)
    name = models.CharField(max_length=80)

    def __str__(self):
        return self.name


class Course(models.Model):
    seed_id = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=160)
    total_lessons = models.PositiveSmallIntegerField()
    skills = models.ManyToManyField(Skill, through="CourseSkill", related_name="courses")
    prerequisites = models.ManyToManyField("self", through="CoursePrerequisite", symmetrical=False, related_name="unlocks")

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(total_lessons__gt=0), name="positive_course_lessons")]

    def __str__(self):
        return self.title


class CourseSkill(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["course", "skill"], name="unique_course_skill")]


class CoursePrerequisite(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="prerequisite_links")
    prerequisite = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="required_by_links")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["course", "prerequisite"], name="unique_course_prerequisite"),
            models.CheckConstraint(condition=~Q(course=models.F("prerequisite")), name="no_self_prerequisite"),
        ]


class Learner(models.Model):
    seed_id = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)
    goals = models.ManyToManyField(Skill, through="LearnerGoal", related_name="learners")

    def __str__(self):
        return self.name


class LearnerGoal(models.Model):
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE)
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["learner", "skill"], name="unique_learner_goal")]


class LearnerCenterMembership(models.Model):
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE, related_name="memberships")
    center = models.ForeignKey(Center, on_delete=models.CASCADE, related_name="learner_memberships")
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["learner"], condition=Q(ended_at__isnull=True), name="one_current_center_per_learner"),
        ]

    def clean(self):
        if self.ended_at and self.ended_at <= self.started_at:
            raise ValidationError("End must be after start.")


class Enrollment(models.Model):
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE, related_name="enrollments")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments")
    center_at_enrollment = models.ForeignKey(Center, on_delete=models.PROTECT, related_name="enrollments")
    enrolled_at = models.DateTimeField()
    completed_lessons = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["learner", "course"], name="unique_learner_course")]

    def clean(self):
        if self.course_id and self.completed_lessons > self.course.total_lessons:
            raise ValidationError("Completed lessons cannot exceed the course total.")

    @property
    def percent_complete(self):
        return round(100 * self.completed_lessons / self.course.total_lessons) if self.course.total_lessons else 0

    @property
    def is_complete(self):
        return self.completed_lessons >= self.course.total_lessons


class Activity(models.Model):
    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name="activities")
    occurred_at = models.DateTimeField()

    class Meta:
        indexes = [models.Index(fields=["enrollment", "occurred_at"])]
