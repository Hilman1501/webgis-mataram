from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = 'Import schema dan data SIG Kota Mataram dari database/sig_mataram.sql ke PostgreSQL.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--sql-file',
            type=str,
            default=str(Path(settings.BASE_DIR) / 'database' / 'sig_mataram.sql'),
            help='Path ke file SQL PostgreSQL.',
        )

    def handle(self, *args, **options):
        if connection.vendor != 'postgresql':
            raise CommandError(
                f'Database aktif saat ini adalah "{connection.vendor}". '
                'Skrip SQL ini dirancang untuk PostgreSQL. Pastikan DB_ENGINE=postgresql dan .env sudah dikonfigurasi.'
            )

        sql_path = Path(options['sql_file'])
        if not sql_path.exists():
            raise CommandError(f'File SQL tidak ditemukan: {sql_path}')

        sql_content = sql_path.read_text(encoding='utf-8')
        self.stdout.write(f'Menjalankan skrip SQL dari {sql_path} ...')

        with connection.cursor() as cursor:
            cursor.execute(sql_content)
            cursor.execute('SELECT COUNT(*) FROM sig_mataram.kecamatan;')
            total_kecamatan = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM sig_mataram.demografi;')
            total_demografi = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM sig_mataram.sumber_data;')
            total_sumber = cursor.fetchone()[0]

        self.stdout.write(
            self.style.SUCCESS(
                f'Berhasil import! Kecamatan: {total_kecamatan}, Demografi: {total_demografi}, Sumber Data: {total_sumber}.'
            )
        )

