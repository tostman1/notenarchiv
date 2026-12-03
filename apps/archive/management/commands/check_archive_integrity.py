"""Queue read-only published-byte verification on the single heavy worker."""

from django.core.management.base import BaseCommand, CommandError

from apps.archive.integrity_services import request


class Command(BaseCommand):
    help = "Queue full-byte archive integrity verification; never repairs or approves files."

    def add_arguments(self, parser):
        parser.add_argument("--folder", default="", help="Exact source folder; omit for all published files")

    def handle(self, *args, **options):
        try:
            job = request(options["folder"])
        except ValueError:
            raise CommandError("Invalid or oversized integrity selection.") from None
        self.stdout.write(str(job.pk))
