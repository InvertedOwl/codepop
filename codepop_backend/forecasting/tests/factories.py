"""Test data for the forecasting app (common/testing.py is frozen)."""

import csv
import io

from django.core.files.uploadedfile import SimpleUploadedFile

from forecasting.services import SUPPLY_USAGE_HEADER


def usage_csv(rows, *, header=SUPPLY_USAGE_HEADER, name="usage.csv"):
    """An uploaded supply usage CSV. `rows` are (store_address, supply_item, date, quantity_used)."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return SimpleUploadedFile(name, out.getvalue().encode(), content_type="text/csv")
