import csv
from pathlib import Path

from kobo_pipeline.cli import main

SAMPLE = Path(__file__).resolve().parents[1] / "sample_data" / "sample_api_response.json"


def test_offline_run_writes_tagged_csv_and_checkpoint(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    out = tmp_path / "demo.csv"
    assert main(["--sample", str(SAMPLE), "--sink", "csv", "--out", str(out)]) == 0
    with out.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 4
    assert {"ai_theme", "ai_urgency", "ai_language", "tagged_by"} <= set(rows[0])
    assert all(r["tagged_by"] == "rules" for r in rows)
    assert out.with_suffix(".checkpoint").read_text() == "2026-12-20T10:12:55"
