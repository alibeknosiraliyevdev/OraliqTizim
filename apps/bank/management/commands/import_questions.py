from django.core.management.base import BaseCommand

from apps.bank.services import import_questions


class Command(BaseCommand):
    help = "Savollarni Excel (.xlsx) fayldan yuklaydi"

    def add_arguments(self, parser):
        parser.add_argument('path')

    def handle(self, *args, **options):
        with open(options['path'], 'rb') as f:
            result = import_questions(f)
        self.stdout.write(self.style.SUCCESS(
            f"Yuklandi: {result.created}, o'tkazib yuborildi: {result.skipped}"))
        for n, msg in result.errors:
            self.stdout.write(self.style.WARNING(f"{n}-qator: {msg}"))