from datetime import timedelta
from django.utils import timezone
from .models import Course, Enrollment


def learner_snapshot(learner):
    enrollments = list(
        Enrollment.objects.filter(learner=learner)
        .select_related("course")
        .prefetch_related("course__skills", "activities")
        .order_by("enrolled_at", "id")
    )
    now = timezone.now()
    today = timezone.localdate(now)
    earned = {}
    active_dates = set()
    cards = []
    for enrollment in enrollments:
        activity_times = [item.occurred_at for item in enrollment.activities.all()]
        for stamp in activity_times:
            day = timezone.localtime(stamp).date()
            if today - timedelta(days=6) <= day <= today:
                active_dates.add(day)
        last_active = max(activity_times, default=None)
        last_touch = last_active or enrollment.enrolled_at
        is_at_risk = not enrollment.is_complete and now - last_touch > timedelta(days=3)
        if enrollment.completed_lessons * 5 >= enrollment.course.total_lessons * 4:
            for skill in enrollment.course.skills.all():
                earned[skill.slug] = skill
        cards.append({
            "enrollment": enrollment,
            "last_active": last_active,
            "is_at_risk": is_at_risk,
            "days_inactive": max(0, (now - last_touch).days),
        })
    return {
        "cards": cards,
        "earned_skills": sorted(earned.values(), key=lambda skill: skill.name),
        "active_days": len(active_dates),
        "at_risk": any(card["is_at_risk"] for card in cards),
        "last_active": max(
            (item["last_active"] for item in cards if item["last_active"]),
            default=None,
        ),
    }


def recommendation(learner, snapshot=None):
    """Choose one eligible, unenrolled course, favoring goal skills and paths to them."""
    snapshot = snapshot or learner_snapshot(learner)
    goals = list(learner.goals.all())
    goal_slugs = {goal.slug for goal in goals}
    enrollments = {card["enrollment"].course_id: card["enrollment"] for card in snapshot["cards"]}
    courses = list(Course.objects.prefetch_related("skills", "prerequisites").order_by("id"))
    by_id = {course.id: course for course in courses}

    def distance_to_goal(course_id, seen=None):
        seen = seen or set()
        if course_id in seen:
            return None
        course = by_id[course_id]
        if any(skill.slug in goal_slugs for skill in course.skills.all()):
            return 0
        distances = [
            distance_to_goal(next_course.id, seen | {course_id})
            for next_course in courses
            if course_id in {prerequisite.id for prerequisite in next_course.prerequisites.all()}
        ]
        distances = [distance for distance in distances if distance is not None]
        return 1 + min(distances) if distances else None

    candidates = []
    for course in courses:
        if course.id in enrollments:
            continue
        if any(
            prerequisite.id not in enrollments or not enrollments[prerequisite.id].is_complete
            for prerequisite in course.prerequisites.all()
        ):
            continue
        direct = [skill for skill in course.skills.all() if skill.slug in goal_slugs]
        distance = distance_to_goal(course.id)
        if distance is None:
            continue
        candidates.append((len(direct) > 0, len(direct), -distance, -course.id, course, direct, distance))
    if not candidates:
        return None
    _, _, _, _, course, direct, distance = max(candidates, key=lambda item: item[:4])
    if direct:
        reason = f"Builds your {', '.join(skill.name for skill in direct)} goal."
    else:
        reason = "Completing this unlocks a course on the path to your goals."
    return {"course": course, "reason": reason, "distance": distance}


def next_blocker(learner, snapshot=None):
    """Show the first unfinished prerequisite on a path to a goal."""
    snapshot = snapshot or learner_snapshot(learner)
    enrolled = {card["enrollment"].course_id: card["enrollment"] for card in snapshot["cards"]}
    goal_slugs = {skill.slug for skill in learner.goals.all()}
    for course in Course.objects.prefetch_related("skills", "prerequisites").order_by("id"):
        if not any(skill.slug in goal_slugs for skill in course.skills.all()):
            continue
        for prerequisite in course.prerequisites.all():
            enrollment = enrolled.get(prerequisite.id)
            if enrollment is None or not enrollment.is_complete:
                return {
                    "target": course,
                    "prerequisite": prerequisite,
                    "remaining": prerequisite.total_lessons - enrollment.completed_lessons if enrollment else prerequisite.total_lessons,
                }
    return None
