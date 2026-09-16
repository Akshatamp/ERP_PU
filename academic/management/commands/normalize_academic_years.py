from collections import defaultdict
from datetime import date

from django.apps import apps
from django.core.management.base import BaseCommand

from academic.models import AcademicYear, normalize_year_label


class Command(BaseCommand):
    help = (
        'Normalize academic year labels to YYYY-YYYY and merge duplicate '
        'records (same label + same institution) into a single record.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply', action='store_true',
            help='Apply the changes. Without this flag the command only '
                 'reports what it would do (dry run).',
        )

    def handle(self, *args, **options):
        apply_changes = options['apply']

        # _base_manager ignores the institution-scoped default manager so we
        # can scan every institution in one pass.
        rows = list(AcademicYear._base_manager.all().order_by('id'))
        normalized = {
            row.id: normalize_year_label(row.year, row.start_date, row.end_date)
            for row in rows
        }

        self.stdout.write('=== RENAMES (label normalization) ===')
        renamed = False
        for row in rows:
            if normalized[row.id] != row.year:
                renamed = True
                self.stdout.write(
                    f'  inst={row.institution_id} id={row.id} '
                    f'{row.year!r} -> {normalized[row.id]!r}'
                )
        if not renamed:
            self.stdout.write('  (none)')

        groups = defaultdict(list)
        for row in rows:
            groups[(row.institution_id, normalized[row.id])].append(row)

        dup_groups = {key: val for key, val in groups.items() if len(val) > 1}

        self.stdout.write('')
        self.stdout.write('=== MERGES (duplicate academic years) ===')
        if not dup_groups:
            self.stdout.write('  (none)')

        for (inst_id, label), members in dup_groups.items():
            survivor = min(
                members,
                key=lambda r: (not r.is_current, r.start_date or date.max, r.id),
            )
            duplicates = [m for m in members if m.id != survivor.id]
            self.stdout.write(
                f'  inst={inst_id} label={label!r}: keep id={survivor.id}, '
                f'merge {[d.id for d in duplicates]}'
            )
            if not apply_changes:
                continue
            for dup in duplicates:
                refs = self._repoint_references(dup, survivor)
                self.stdout.write(f'    id={dup.id} referenced by: {refs or "(nothing)"}')
                if dup.is_current:
                    survivor.is_current = True
                if dup.status == 'active' and survivor.status != 'active':
                    survivor.status = 'active'
                survivor.year = normalized[survivor.id]
                survivor.save()
                try:
                    dup.delete()
                    self.stdout.write(f'    deleted id={dup.id}')
                except Exception as exc:
                    self.stdout.write(self.style.WARNING(
                        f'    could not delete id={dup.id}: {exc}'
                    ))

        self.stdout.write('')
        if apply_changes:
            self.stdout.write(self.style.SUCCESS('Done.'))
        else:
            self.stdout.write(self.style.WARNING(
                'Dry run - no changes applied. Re-run with --apply to execute.'
            ))

    def _repoint_references(self, dup, survivor):
        """Re-point every FK that references the duplicate to the survivor."""
        repointed = {}
        for model in apps.get_models():
            for field in model._meta.fields:
                if not (field.is_relation and field.related_model is AcademicYear):
                    continue
                count = model._base_manager.filter(
                    **{field.name: dup.pk}
                ).update(**{field.name: survivor.pk})
                if count:
                    repointed[f'{model._meta.label}.{field.name}'] = count
        return repointed