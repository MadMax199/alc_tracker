from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from openpyxl import load_workbook

from tracker.models import AlcoholReference


ALCOHOL_THRESHOLD_G_PER_100G = Decimal("0.5")
REQUIRED_HEADERS = {
    0: "BLS Code",
    1: "Lebensmittelbezeichnung",
    24: "ALC Alkohol (Ethanol) [g/100g]",
    25: "ALC Datenherkunft",
    26: "ALC Referenz",
}


def parse_alcohol_value(value):
    if value is None:
        return None
    try:
        alcohol_value = Decimal(str(value).strip().replace(",", "."))
    except (InvalidOperation, ValueError):
        return None
    return alcohol_value if alcohol_value.is_finite() else None


class Command(BaseCommand):
    help = "Import BLS alcoholic beverage references from the supplied XLSX workbook."

    def add_arguments(self, parser):
        parser.add_argument(
            "workbook",
            nargs="?",
            default=str(settings.BASE_DIR / "BLS_4_0_Daten_2025_DE.xlsx"),
            help="Path to the BLS XLSX file.",
        )
        parser.add_argument("--sheet", help="Worksheet name (defaults to the first sheet).")

    def handle(self, *args, **options):
        workbook_path = Path(options["workbook"])
        if not workbook_path.is_file():
            raise CommandError(f"Workbook not found: {workbook_path}")

        workbook = load_workbook(workbook_path, read_only=True, data_only=True)
        try:
            sheet_name = options["sheet"] or workbook.sheetnames[0]
            if sheet_name not in workbook.sheetnames:
                raise CommandError(f"Worksheet not found: {sheet_name}")
            sheet = workbook[sheet_name]
            header_rows = sheet.iter_rows(
                min_row=1,
                max_row=1,
                min_col=1,
                max_col=max(REQUIRED_HEADERS) + 1,
                values_only=True,
            )
            headers = next(header_rows, None)
            if headers is None:
                raise CommandError(f"Worksheet is empty: {sheet_name}")
            for column, expected in REQUIRED_HEADERS.items():
                if headers[column] != expected:
                    raise CommandError(
                        f"Unexpected header in column {column + 1}: "
                        f"expected {expected!r}, got {headers[column]!r}"
                    )

            imported = 0
            ignored_missing = 0
            ignored_below_threshold = 0
            with transaction.atomic():
                for row in sheet.iter_rows(
                    min_row=2,
                    min_col=1,
                    max_col=max(REQUIRED_HEADERS) + 1,
                    values_only=True,
                ):
                    bls_code = row[0]
                    if not isinstance(bls_code, str) or not bls_code.startswith("P"):
                        continue

                    alcohol_value = parse_alcohol_value(row[24])
                    if alcohol_value is None:
                        ignored_missing += 1
                        continue
                    if alcohol_value <= ALCOHOL_THRESHOLD_G_PER_100G:
                        ignored_below_threshold += 1
                        continue

                    AlcoholReference.objects.update_or_create(
                        bls_code=bls_code,
                        defaults={
                            "name": str(row[1] or "").strip(),
                            "alcohol_g_per_100g": alcohol_value,
                            "data_origin": str(row[25] or "").strip(),
                            "source_reference": str(row[26] or "").strip(),
                        },
                    )
                    imported += 1
        finally:
            workbook.close()

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {imported} references; ignored {ignored_below_threshold} "
                f"P rows at or below 0.5 g/100g and {ignored_missing} with missing "
                "or non-numeric alcohol values."
            )
        )
