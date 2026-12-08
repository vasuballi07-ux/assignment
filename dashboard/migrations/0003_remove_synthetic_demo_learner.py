from django.db import migrations


def remove_demo_learner(apps, schema_editor):
    Learner = apps.get_model("dashboard", "Learner")
    Learner.objects.filter(seed_id="demo").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("dashboard", "0002_course_positive_course_lessons"),
    ]

    operations = [
        migrations.RunPython(remove_demo_learner, migrations.RunPython.noop),
    ]
