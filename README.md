# Kobo API → LLM tagging → Google Sheets

![tests](https://github.com/mhmdelobaid/kobo-api-llm-pipeline/actions/workflows/pipeline.yml/badge.svg)

A Python pipeline that pulls new **KoboToolbox** submissions through the **Kobo REST API (v2)**, uses an **LLM** to tag free-text needs reports written in Arabic or English, and appends the tagged rows to **Google Sheets** for reporting and dashboards. It runs every hour on **GitHub Actions**, with no server to maintain.

Built by Mohammed Elobaid as a working example of the integrations I build for humanitarian data teams, based on my work with Sudan's Emergency Response Rooms (ERR). **All data in this repo is fake test data.**

![Tagged rows in Google Sheets](docs/screenshots/03_sheet_tagged_rows.png)

## Why

Community-led response networks collect thousands of Kobo submissions a week. The numbers are easy to report. The free-text answers, where volunteers describe what is actually urgent, usually go unread because nobody has time to read and categorise them by hand, especially when they are in Arabic.

This pipeline moves new submissions out of Kobo automatically, adds a first-pass theme and urgency tag to every free-text report, and leaves the data in a sheet that coordinators and dashboards already use.

## How it works

```mermaid
flowchart LR
    A[Kobo form<br/>web or mobile] --> B[KoboToolbox server]
    C[GitHub Actions<br/>every hour] --> D[Kobo REST API v2<br/>new submissions only]
    B --> D
    D --> E[Flatten fields<br/>drop system columns]
    E --> F[LLM tags free text<br/>theme · urgency · language]
    F --> G[Google Sheets<br/>append rows]
    G --> H[Dashboard<br/>Looker Studio / Power BI]
```

1. **Incremental pull** (`kobo_pipeline/kobo_client.py`). The checkpoint is the newest `_submission_time` already in the sheet, so there is no state file to lose between scheduled runs. Only newer submissions are requested, and the client follows the API's `next` links through every page:
   `GET /api/v2/assets/{asset_uid}/data/?format=json&query={"_submission_time":{"$gt":"<checkpoint>"}}`
2. **Flatten** (`transform.py`). Group paths like `group_a/households` become `households`, and Kobo system fields (`_attachments`, `_geolocation`, `meta/…`) are dropped.
3. **Tag** (`tagger.py`). Only the `needs_description` field is sent to Claude (Haiku), never the whole record. A fixed prompt returns JSON only:
   `{"theme": "water | food | health | shelter | protection | cash | education | other | none", "urgency": "high | medium | low | none", "language": "ar | en"}`
   Replies that fail validation are marked `unparsed` for a human to review, never guessed. Without an API key, an offline keyword tagger runs instead, and its rows are labelled `tagged_by = rules`.
4. **Append** (`sinks.py`). Rows go to the `submissions` tab with `ai_theme`, `ai_urgency`, `ai_language`, `tagged_by` and `tagged_at` columns. New form fields add new columns automatically. A CSV sink is available for local runs.

## Repo contents

| Path | What it is |
|---|---|
| `kobo_pipeline/` | The pipeline: API client, transform, LLM tagger, Sheets/CSV sinks, CLI |
| `tests/` | Unit tests: pagination and auth, incremental query, flattening, tag validation, an end-to-end offline run |
| `.github/workflows/pipeline.yml` | Runs the tests on push, and the pipeline every hour |
| `forms/err_needs_demo.xlsx` | Test XLSForm in English and Arabic |
| `sample_data/sample_api_response.json` | Fake API response for offline runs and tests |
| `workflow/kobo_to_sheets_llm.json` | The same pipeline as an n8n workflow, for no-code teams |
| `docs/screenshots/` | Screenshots of the form, sheet, Actions run and dashboard |

## Try it offline in 30 seconds

```bash
pip install -r requirements-dev.txt
pytest -q
python -m kobo_pipeline.cli --sample sample_data/sample_api_response.json --sink csv --out output/demo.csv
```

```
{
  "submissions": 4,
  "by_state": {"khartoum": 2, "north_kordofan": 1, "al_jazirah": 1},
  "urgent_need_reported": 3,
  "individuals_served": 2172,
  "ai_urgency": {"high": 3, "none": 1}
}
```

## The test form

`forms/err_needs_demo.xlsx` is a short bilingual needs snapshot built to exercise the XLSForm features a real deployment needs:

- **Cascading selects:** the locality list filters by the selected state (`choice_filter: state=${state}`).
- **Constraints:** households must be 1–4,999, and individuals can't be fewer than households.
- **Calculation:** average household size, `round(${individuals} div ${households}, 1)`.
- **Skip logic:** the free-text question appears only when an urgent need is reported (`relevant: ${has_urgent_need} = 'yes'`).
- **Bilingual labels:** English and Arabic, with hints telling enumerators not to enter names or phone numbers.

![Form in Enketo](docs/screenshots/02_form_enketo.png)

## Setup

1. **Deploy the form.** In KoboToolbox, choose New → Upload an XLSForm → `forms/err_needs_demo.xlsx`, then Deploy. Submit 10–20 test entries through the web form.
2. **Collect the keys:**
   - **Kobo API key:** Account Settings → Security → API Key.
   - **Asset UID:** from the form URL, `…/#/forms/<ASSET_UID>/summary`.
   - **Anthropic API key:** from console.anthropic.com.
   - **Google service account:** in Google Cloud, enable the Sheets API, create a service account, download its JSON key, and share your sheet with the service account's email as Editor.
3. **Run locally:**
   ```bash
   cp .env.example .env      # fill in the values
   set -a; source .env; set +a
   python -m kobo_pipeline.cli --sink sheets
   ```
4. **Schedule on GitHub Actions.** In the repo, open Settings → Secrets and variables → Actions:
   - **Secrets:** `KOBO_TOKEN`, `ANTHROPIC_API_KEY`, `GOOGLE_SERVICE_ACCOUNT_JSON`
   - **Variables:** `KOBO_SERVER`, `KOBO_ASSET_UID`, `GOOGLE_SHEET_ID`

   Then open the Actions tab, choose **Kobo pipeline**, and click **Run workflow** to test it. After that it runs every hour.

![GitHub Actions run](docs/screenshots/01_actions_run.png)

## n8n version

`workflow/kobo_to_sheets_llm.json` does the same steps in n8n: schedule, Kobo API, flatten, LLM tag, Google Sheets, checkpoint. Import it with Workflows → Import from File, then follow the sticky note inside it.

## Data protection

- The form tells enumerators not to enter names or phone numbers in free text. Only the free-text field is sent to the LLM.
- API keys live in `.env` (git-ignored) or GitHub Actions secrets, never in code.
- AI tags are a first pass to help people prioritise. Coordinators review them before acting, especially `high` urgency and `unparsed` rows.
- For real deployments, check the LLM provider's data terms against your organisation's data-sharing agreements first.

## Next steps

- Write tags back to Kobo with the validation-status endpoint.
- Push high-urgency rows to a Telegram or WhatsApp alert.
- Add a Looker Studio dashboard template.

![Dashboard](docs/screenshots/04_dashboard.png)

## License

MIT
