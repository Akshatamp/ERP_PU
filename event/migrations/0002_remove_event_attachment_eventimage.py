from django.db import migrations, models
import django.db.models.deletion


def copy_attachment_to_images(apps, schema_editor):
    Event = apps.get_model('event', 'Event')
    EventImage = apps.get_model('event', 'EventImage')
    for event in Event.objects.exclude(attachment='').exclude(attachment__isnull=True):
        if EventImage.objects.filter(event=event).exists():
            continue
        EventImage.objects.create(
            event=event,
            image=event.attachment,
            position=EventImage.objects.filter(event=event).count(),
        )


def copy_first_image_to_attachment(apps, schema_editor):
    Event = apps.get_model('event', 'Event')
    EventImage = apps.get_model('event', 'EventImage')
    for event in Event.objects.all():
        if event.attachment:
            continue
        first_image = EventImage.objects.filter(event=event).order_by('position', 'id').first()
        if first_image:
            event.attachment = first_image.image
            event.save(update_fields=['attachment'])


class Migration(migrations.Migration):

    dependencies = [
        ("event", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="EventImage",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("image", models.FileField(upload_to="events/%Y/%m/")),
                ("position", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "event",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="images",
                        to="event.event",
                    ),
                ),
            ],
            options={
                "ordering": ["position", "id"],
                "indexes": [
                    models.Index(
                        fields=["event", "position"],
                        name="event_event_event_i_3eb2da_idx",
                    )
                ],
            },
        ),
        migrations.RunPython(copy_attachment_to_images, copy_first_image_to_attachment),
        migrations.RemoveField(
            model_name="event",
            name="attachment",
        ),
    ]
