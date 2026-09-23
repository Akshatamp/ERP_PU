from collections import Counter

from django.db import migrations, models
import django.db.models.deletion


def assert_no_duplicate_pairs(apps, schema_editor):
    CourseYear = apps.get_model("academic", "CourseYear")
    pairs = CourseYear.objects.order_by().values_list(
        "program_id", "year_number", "academic_year_id"
    )
    dupes = {k: v for k, v in Counter(pairs).items() if v > 1}
    if dupes:
        raise RuntimeError(
            "Cannot create unique (program, year_number, academic_year): "
            f"{len(dupes)} duplicate group(s). Fix data first."
        )


class Migration(migrations.Migration):

    dependencies = [
        ("academic", "0012_remove_department_unique_department_name_per_institution_and_more"),
    ]

    operations = [
        migrations.RunPython(assert_no_duplicate_pairs, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="courseyear",
            name="academic_year",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="course_years",
                to="academic.academicyear",
            ),
        ),
        migrations.AlterUniqueTogether(
            name="courseyear",
            unique_together={("program", "year_number", "academic_year")},
        ),
    ]