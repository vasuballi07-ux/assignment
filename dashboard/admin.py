from django.contrib import admin
from .models import (
    Activity, Center, CoachCenter, Course, CoursePrerequisite, CourseSkill,
    Enrollment, Learner, LearnerCenterMembership, LearnerGoal, Skill,
)

for model in (
    Activity, Center, CoachCenter, Course, CoursePrerequisite, CourseSkill,
    Enrollment, Learner, LearnerCenterMembership, LearnerGoal, Skill,
):
    admin.site.register(model)
