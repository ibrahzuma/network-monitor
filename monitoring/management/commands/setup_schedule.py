"""
Register the periodic scheduler_task with django-q2.
Run once after migrate; safe to re-run (uses update_or_create).
Usage: python manage.py setup_schedule
"""
from django.core.management.base import BaseCommand
from django_q.models import Schedule


class Command(BaseCommand):
    help = 'Register the periodic sensor scheduler with django-q2'

    def handle(self, *args, **kwargs):
        schedule, created = Schedule.objects.update_or_create(
            name='netmonitor-scheduler',
            defaults={
                'func': 'monitoring.tasks.scheduler_task',
                'schedule_type': Schedule.MINUTES,
                'minutes': 1,
                'repeats': -1,
            },
        )
        verb = 'Created' if created else 'Updated'
        self.stdout.write(self.style.SUCCESS(
            f'{verb} schedule "{schedule.name}" — runs scheduler_task every minute.'
        ))

        reports, created = Schedule.objects.update_or_create(
            name='netmonitor-reports',
            defaults={
                'func': 'monitoring.tasks.send_scheduled_reports',
                'schedule_type': Schedule.HOURLY,
                'repeats': -1,
            },
        )
        verb = 'Created' if created else 'Updated'
        self.stdout.write(self.style.SUCCESS(
            f'{verb} schedule "{reports.name}" — sends due ReportSchedules hourly.'
        ))
