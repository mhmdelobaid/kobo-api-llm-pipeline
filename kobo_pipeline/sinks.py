"""Where tagged rows go: Google Sheets (production) or CSV (local)."""
import csv
import json
from pathlib import Path


def columns_for(rows: list[dict], existing: list[str] | None = None) -> list[str]:
    cols = list(existing or [])
    for row in rows:
        for key in row:
            if key not in cols:
                cols.append(key)
    return cols


class CsvSink:
    """Appends to a CSV and keeps the checkpoint in a small file next to it."""

    def __init__(self, path: str):
        self.path = Path(path)
        self.checkpoint_file = self.path.with_suffix(".checkpoint")

    def last_submission_time(self) -> str | None:
        return self.checkpoint_file.read_text().strip() if self.checkpoint_file.exists() else None

    def append(self, rows: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        existing = []
        if self.path.exists():
            with self.path.open(encoding="utf-8-sig") as fh:
                existing = next(csv.reader(fh), [])
        cols = columns_for(rows, existing)
        write_header = not self.path.exists() or cols != existing
        if write_header and self.path.exists():   # schema grew: rewrite with the wider header
            with self.path.open(encoding="utf-8-sig") as fh:
                old = list(csv.DictReader(fh))
            rows = old + rows
        mode = "w" if write_header else "a"
        with self.path.open(mode, newline="", encoding="utf-8-sig") as fh:   # utf-8-sig keeps Arabic readable in Excel
            writer = csv.DictWriter(fh, fieldnames=cols, restval="")
            if write_header:
                writer.writeheader()
            writer.writerows(rows)
        times = [r.get("_submission_time") for r in rows if r.get("_submission_time")]
        if times:
            self.checkpoint_file.write_text(max(times))


class GoogleSheetsSink:
    """Appends rows to a Google Sheet tab. The checkpoint is the newest _submission_time already in the sheet,
    so there is no state to lose between scheduled runs."""

    def __init__(self, sheet_id: str, tab: str, service_account_json: str):
        import gspread   # only needed for this sink
        client = gspread.service_account_from_dict(json.loads(service_account_json))
        book = client.open_by_key(sheet_id)
        try:
            self.ws = book.worksheet(tab)
        except gspread.WorksheetNotFound:
            self.ws = book.add_worksheet(title=tab, rows=1000, cols=40)

    def _header(self) -> list[str]:
        return self.ws.row_values(1)

    def last_submission_time(self) -> str | None:
        header = self._header()
        if "_submission_time" not in header:
            return None
        values = self.ws.col_values(header.index("_submission_time") + 1)[1:]
        return max(values) if values else None

    def append(self, rows: list[dict]) -> None:
        header = self._header()
        cols = columns_for(rows, header)
        if cols != header:
            self.ws.update("A1", [cols])
        self.ws.append_rows([[row.get(c, "") for c in cols] for row in rows], value_input_option="RAW")
