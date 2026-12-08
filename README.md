# Upskill · coach dashboard

A small Django dashboard for a coach to see learner momentum, understand prerequisite blockers, and enroll someone in one useful next course. The catalog contains exactly the six courses in the supplied zip.

**Live demo:** https://upskill-dashboard-8my9.onrender.com

## Run locally

Requires Python 3.11+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open http://127.0.0.1:8000/ and sign in with **coach** / **upskill-demo-2026**. This is a local demo credential; change it before putting the app on a network. The database is SQLite and is created by migrations, not read from JSON at request time.

Run checks with `python manage.py test dashboard` and `python manage.py check`.

## What to try

1. Select **Rohan** to see an at-risk course and the center check-in count.
2. Select **Aisha** to see skills earned from an 83% course, alongside a prerequisite that is still incomplete.
3. Select **Priya** to see the third supplied learner and her goal skills. Try a narrow browser width to see the phone layout.

The two submission screenshots are [coach overview](screenshots/coach-overview.png) and [mobile at-risk view](screenshots/mobile-at-risk.png). To regenerate them, run `pip install -r requirements-dev.txt`, start the server, then run `python scripts/capture_screenshots.py` (requires local Chrome).

## Product decisions

- **Recommendation:** show one eligible course, prioritizing a direct goal skill, then a course that unlocks a path to a goal. Do not show an unrelated catalog. An enrolled course is never recommended again.
- **Eligibility:** every prerequisite course must have **100%** of its lessons complete. The enrollment POST rechecks this on the server, including when someone submits a different course ID.
- **Earned skills:** a taught skill appears at **at least 80%** course progress. The comparison uses lesson counts, so rounding the displayed percent cannot grant a skill early.
- **At risk:** an in-progress course is at risk when its last activity (or enrollment, if there is no activity yet) is more than 72 hours old. A completed course displays **Complete** instead of a risk state.
- **Active days:** distinct local calendar days with recorded activity in the last seven days, including today. One activity event per seeded enrollment is all the source data supports, so the count does not imply unrecorded activity.

### Add-ons

1. **Center check-in count and learner status dots** let coaches triage quickly.
2. **Prerequisite blocker note** names the course and remaining lessons needed to unlock a goal path.
3. **Last-active context** sits beside progress, so the risk label is actionable.

I kept the scope to a coach workflow. There is no course browsing, course creation, messaging, or progress editing UI.

## Seed data

`seed_demo` imports exactly the three students, six courses, relationships, enrollments, and lesson counts from the extracted `fwdupskilltakehome2days/` JSON files or the original `fwdupskilltakehome2days.zip`. All three supplied students are already enrolled in every course on their goal paths, so the recommendation area correctly shows its empty state for this dataset. The recommendation and enrollment rules are exercised with a test-only learner in the automated tests.

The supplied activity dates are historical. The command shifts all imported enrollment and activity timestamps by the same duration so the latest activity is about one day old. This preserves their relative order and gaps while making both risk states visible today. Re-running the command is idempotent for existing enrollments and does not erase enrollment progress.

One supplied record has Aisha already enrolled in React Basics while JavaScript Essentials is only 10/12 complete. The imported record is preserved and the blocker is shown; all **new** enrollments enforce prerequisites. This keeps the source data visible without silently rewriting it.

## Normalized schema

| Table | Primary key | Foreign keys / relationships | Purpose |
| --- | --- | --- | --- |
| `Center` | `id` | — | Organization location. |
| `auth.User` | `id` | — | Django account for coach sign-in. |
| `CoachCenter` | `id` | `coach_id → auth.User`, `center_id → Center`; unique pair | Centers a coach may access. |
| `Learner` | `id` | —; unique `seed_id` | Person identity shared across centers. |
| `LearnerCenterMembership` | `id` | `learner_id → Learner`, `center_id → Center` | Dated center history; at most one row with no end date per learner. |
| `Skill` | `slug` | — | Shared skill vocabulary. |
| `LearnerGoal` | `id` | `learner_id → Learner`, `skill_id → Skill`; unique pair | Learner goals. |
| `Course` | `id` | —; unique `seed_id` | Shared course definition and positive lesson total. |
| `CourseSkill` | `id` | `course_id → Course`, `skill_id → Skill`; unique pair | Skills taught by a course. |
| `CoursePrerequisite` | `id` | `course_id → Course`, `prerequisite_id → Course`; unique pair | Directed course dependency. Self-dependency is barred. |
| `Enrollment` | `id` | `learner_id → Learner`, `course_id → Course`, `center_at_enrollment_id → Center`; unique learner/course | Learner progress and enrollment origin. |
| `Activity` | `id` | `enrollment_id → Enrollment`; indexed with `occurred_at` | Recorded learning events used for activity days and recency. |

Migrations create the tables and constraints. JSON is only an import fixture; SQLite is the source of truth during use.

### Multi-center design

Courses, skills, and prerequisite links are **shared**. Coach access and current learner roster are **per center**. The dashboard fetches only learners with an open membership in a center assigned to the signed-in coach; both the picker and enrollment POST apply this scope. A learner transfer closes their current membership and opens one in the destination center. The learner ID, goals, enrollments, progress, and activity remain intact. `center_at_enrollment` preserves where an enrollment began for future reporting.

The demo creates North Center with its coach and an empty South Center. Tests cover transfer visibility and confirm each coach sees only their current center.

## AI use

Claude was **not used**. OpenAI Codex helped implement the Django models, views, UI, tests, and README. I reviewed the seed data, ran the app and tests, and inspected the desktop and mobile screenshots.

## Free demo deployment

`render.yaml` defines a free Render web service and PostgreSQL database. The build script installs dependencies, collects static files, migrates, and loads the demo seed. Django uses `DATABASE_URL` on Render and keeps SQLite for local work. Render supplies the hostname; the Blueprint generates `DJANGO_SECRET_KEY` and sets `DJANGO_DEBUG=0`. Static assets are served by WhiteNoise.

To deploy, push this repository to GitHub, create a new Render Blueprint from that repository, and apply the Blueprint. Verify the resulting `onrender.com` URL, sign in as `coach`, and try an enrollment. The demo credential is intentionally public and the data is synthetic; use a different authentication setup for real student data.

Render's free web service sleeps after inactivity, and its free PostgreSQL database expires after 30 days. This deployment is for the interview demo, not long-term hosting.
