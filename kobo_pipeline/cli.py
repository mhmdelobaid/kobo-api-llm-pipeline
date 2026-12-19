"""Run the pipeline: pull new Kobo submissions -> tag free text -> append to Sheets or CSV.

Examples:
  python -m kobo_pipeline.cli --sink sheets                 # production (GitHub Actions)
  python -m kobo_pipeline.cli --sink csv --out output/data.csv
  python -m kobo_pipeline.cli --sample sample_data/sample_api_response.json --sink csv --out output/demo.csv
"""
import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from .config import Config
from .kobo_client import fetch_submissions
from .sinks import CsvSink, GoogleSheetsSink
from .tagger import LLMTagger, RulesTagger
from .transform import flatten, summarise

log = logging.getLogger("kobo_pipeline")
TEXT_FIELD = "needs_description"


def run(args: argparse.Namespace, cfg: Config) -> dict:
    if args.sink == "sheets":
        if not (cfg.sheet_id and cfg.google_service_account_json):
            raise SystemExit("Set GOOGLE_SHEET_ID and GOOGLE_SERVICE_ACCOUNT_JSON for --sink sheets")
        sink = GoogleSheetsSink(cfg.sheet_id, cfg.sheet_tab, cfg.google_service_account_json)
    else:
        sink = CsvSink(args.out)

    if args.sample:
        raw = json.loads(Path(args.sample).read_text(encoding="utf-8"))["results"]
    else:
        if not (cfg.kobo_token and cfg.kobo_asset_uid):
            raise SystemExit("Set KOBO_TOKEN and KOBO_ASSET_UID (see .env.example)")
        since = None if args.full else sink.last_submission_time()
        log.info("Pulling submissions newer than %s", since or "the beginning")
        raw = fetch_submissions(cfg.kobo_server, cfg.kobo_asset_uid, cfg.kobo_token, since)

    rows = [flatten(r) for r in raw]
    if not rows:
        log.info("No new submissions")
        return summarise(rows)

    tagger = LLMTagger(cfg.anthropic_api_key, cfg.llm_model) if (cfg.anthropic_api_key and not args.no_llm) else RulesTagger()
    log.info("Tagging %d rows with the %s tagger", len(rows), tagger.name)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for row in rows:
        tags = tagger.tag(str(row.get(TEXT_FIELD, "") or ""))   # only the free-text field leaves the record
        row.update({"ai_theme": tags["theme"], "ai_urgency": tags["urgency"], "ai_language": tags["language"],
                    "tagged_by": tagger.name, "tagged_at": now})

    sink.append(rows)
    summary = summarise(rows)
    log.info("Done: %s", json.dumps(summary, ensure_ascii=False))
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sink", choices=["sheets", "csv"], default="csv")
    ap.add_argument("--out", default="output/submissions.csv", help="CSV path for --sink csv")
    ap.add_argument("--sample", help="Use a saved API response instead of calling Kobo")
    ap.add_argument("--full", action="store_true", help="Ignore the checkpoint and pull everything")
    ap.add_argument("--no-llm", action="store_true", help="Use the offline keyword tagger instead of the LLM")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    summary = run(args, Config.from_env())
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
