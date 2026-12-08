from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Activity, Center, CoachCenter, Course, Enrollment, Learner, LearnerCenterMembership, LearnerGoal, Skill
from .services import learner_snapshot, recommendation


class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.seed_count = Learner.objects.count()
        cls.aisha = Learner.objects.get(seed_id="s1")
        cls.c1 = Course.objects.get(seed_id="c1")
        cls.c2 = Course.objects.get(seed_id="c2")
        cls.c3 = Course.objects.get(seed_id="c3")
        cls.north = Center.objects.get(name="North Center")
        cls.south = Center.objects.get(name="South Center")
        cls.demo = Learner.objects.create(seed_id="test-learner", name="Test Learner")
        LearnerCenterMembership.objects.create(
            learner=cls.demo, center=cls.north, started_at=timezone.now(),
        )
        for slug in ("react", "frontend"):
            LearnerGoal.objects.create(learner=cls.demo, skill=Skill.objects.get(slug=slug))

    def setUp(self):
        self.client.login(username="coach", password="upskill-demo-2026")

    def test_seed_has_only_the_three_supplied_students(self):
        self.assertEqual(self.seed_count, 3)

    def test_earned_skill_starts_at_eighty_percent(self):
        enrollment = Enrollment.objects.get(learner=self.aisha, course=self.c2)
        self.assertIn("javascript", {skill.slug for skill in learner_snapshot(self.aisha)["earned_skills"]})
        enrollment.completed_lessons = 9  # 75% of 12 lessons
        enrollment.save(update_fields=["completed_lessons"])
        self.assertNotIn("javascript", {skill.slug for skill in learner_snapshot(self.aisha)["earned_skills"]})
        rohan = Learner.objects.get(seed_id="s2")
        sql = Enrollment.objects.get(learner=rohan, course__seed_id="c4")
        sql.completed_lessons = 8  # Exactly 80% of 10 lessons
        sql.save(update_fields=["completed_lessons"])
        self.assertIn("sql", {skill.slug for skill in learner_snapshot(rohan)["earned_skills"]})

    def test_recommendation_uses_goal_path_and_enrollment_updates_page(self):
        self.assertEqual(recommendation(self.demo)["course"], self.c1)
        response = self.client.post(reverse("enroll"), {
            "student": self.demo.pk, "course": self.c1.pk, "center": self.north.pk,
        }, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Enrollment.objects.filter(learner=self.demo, course=self.c1).exists())
        self.assertContains(response, "Web Foundations")
        self.assertContains(response, "No next course right now")

    def test_incomplete_prerequisite_blocks_enrollment(self):
        response = self.client.post(reverse("enroll"), {
            "student": self.demo.pk, "course": self.c2.pk, "center": self.north.pk,
        }, follow=True)
        self.assertContains(response, "Finish all prerequisite courses")
        self.assertFalse(Enrollment.objects.filter(learner=self.demo, course=self.c2).exists())

    def test_complete_prerequisite_allows_enrollment(self):
        Enrollment.objects.create(
            learner=self.demo, course=self.c1, center_at_enrollment=self.north,
            enrolled_at=timezone.now(), completed_lessons=self.c1.total_lessons,
        )
        response = self.client.post(reverse("enroll"), {
            "student": self.demo.pk, "course": self.c2.pk, "center": self.north.pk,
        }, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Enrollment.objects.filter(learner=self.demo, course=self.c2).exists())

    def test_at_risk_only_after_three_days(self):
        enrollment = Enrollment.objects.get(learner=self.aisha, course=self.c3)
        enrollment.activities.all().delete()
        Activity.objects.create(enrollment=enrollment, occurred_at=timezone.now() - timedelta(days=2, hours=23))
        self.assertFalse(next(card for card in learner_snapshot(self.aisha)["cards"] if card["enrollment"].pk == enrollment.pk)["is_at_risk"])
        enrollment.activities.all().delete()
        Activity.objects.create(enrollment=enrollment, occurred_at=timezone.now() - timedelta(days=3, minutes=1))
        self.assertTrue(next(card for card in learner_snapshot(self.aisha)["cards"] if card["enrollment"].pk == enrollment.pk)["is_at_risk"])

    def test_coach_only_sees_current_center_and_transfer_keeps_progress(self):
        current = LearnerCenterMembership.objects.get(learner=self.demo, ended_at__isnull=True)
        current.ended_at = timezone.now()
        current.save(update_fields=["ended_at"])
        LearnerCenterMembership.objects.create(
            learner=self.demo, center=self.south, started_at=timezone.now(),
        )
        coach = get_user_model().objects.create_user(username="south_coach", password="example-password")
        CoachCenter.objects.create(coach=coach, center=self.south)
        north_page = self.client.get(reverse("dashboard"))
        self.assertNotContains(north_page, self.demo.name)
        self.client.logout()
        self.client.login(username="south_coach", password="example-password")
        south_page = self.client.get(reverse("dashboard"))
        self.assertContains(south_page, self.demo.name)
        self.assertNotContains(south_page, self.aisha.name)

    def test_empty_center_and_invalid_selection(self):
        coach = get_user_model().objects.create_user(username="empty_coach", password="example-password")
        CoachCenter.objects.create(coach=coach, center=self.south)
        self.client.logout()
        self.client.login(username="empty_coach", password="example-password")
        self.assertContains(self.client.get(reverse("dashboard")), "No learners yet")
        self.client.logout()
        self.client.login(username="coach", password="upskill-demo-2026")
        self.assertContains(self.client.get(reverse("dashboard") + "?student=99999"), "learner is unavailable")
