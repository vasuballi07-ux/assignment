from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from .models import Center, Course, Enrollment, Learner
from .services import learner_snapshot, next_blocker, recommendation


def coach_center(request):
    centers = Center.objects.filter(coaches__coach=request.user).distinct().order_by("name")
    if not centers.exists():
        raise Http404("No center is assigned to this coach.")
    requested = request.GET.get("center") or request.POST.get("center")
    if requested:
        center = centers.filter(pk=requested).first()
        if center is None:
            raise Http404("Center not found.")
        return center, centers
    return centers.first(), centers


def center_learners(center):
    return Learner.objects.filter(
        memberships__center=center,
        memberships__ended_at__isnull=True,
    ).distinct().order_by("name")


@login_required
def dashboard(request):
    center, centers = coach_center(request)
    learners = list(center_learners(center).prefetch_related("goals"))
    snapshots = {learner.pk: learner_snapshot(learner) for learner in learners}
    for learner in learners:
        learner.snapshot = snapshots[learner.pk]
    selected_id = request.GET.get("student")
    error = None
    if selected_id:
        selected = next((learner for learner in learners if str(learner.pk) == selected_id), None)
        if selected is None:
            error = "That learner is unavailable in this center. Select another learner."
            selected = learners[0] if learners else None
    else:
        selected = learners[0] if learners else None
    snapshot = snapshots.get(selected.pk) if selected else None
    risk_count = sum(item["at_risk"] for item in snapshots.values())
    return render(request, "dashboard/index.html", {
        "center": center,
        "centers": centers,
        "learners": learners,
        "selected": selected,
        "snapshot": snapshot,
        "recommendation": recommendation(selected, snapshot) if selected else None,
        "blocker": next_blocker(selected, snapshot) if selected else None,
        "risk_count": risk_count,
        "error": error,
    })


@login_required
@transaction.atomic
def enroll(request):
    if request.method != "POST":
        return redirect("dashboard")
    center, _ = coach_center(request)
    learner = center_learners(center).filter(pk=request.POST.get("student")).first()
    if learner is None:
        raise Http404("Learner not found in this center.")
    course = Course.objects.filter(pk=request.POST.get("course")).first()
    if course is None:
        raise Http404("Course not found.")
    selected_url = f"/?student={learner.pk}&center={center.pk}"
    if Enrollment.objects.filter(learner=learner, course=course).exists():
        messages.info(request, "This learner is already enrolled.")
        return redirect(selected_url)
    prerequisites = list(course.prerequisites.all())
    # Evaluate completion against each prerequisite's own lesson count.
    done = set(
        enrollment.course_id for enrollment in
        Enrollment.objects.filter(learner=learner, course__in=prerequisites)
        .select_related("course") if enrollment.is_complete
    )
    if any(prerequisite.id not in done for prerequisite in prerequisites):
        messages.error(request, "Finish all prerequisite courses before enrolling.")
        return redirect(selected_url)
    Enrollment.objects.create(
        learner=learner,
        course=course,
        center_at_enrollment=center,
        enrolled_at=timezone.now(),
        completed_lessons=0,
    )
    messages.success(request, f"Enrolled {learner.name} in {course.title}.")
    return redirect(selected_url)
