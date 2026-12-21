<p align="center"><img src="assets/logo.svg" width="88" alt="Logo: a speech bubble holding a bar chart"></p>

<h1 align="center">שביל רכבי ישראל · Ask Israeli Data</h1>

<p align="center"><a href="https://ask-israeli-data.streamlit.app/"><b>Try the live demo &rarr;</b></a></p>

**The 4.2 million vehicles on Israel's roads, told as a scrolling story, and open to any question
in Hebrew or English: you get an answer, a chart and the SQL behind it.**

Text-to-SQL over Israeli open data (Ministry of Transport, via data.gov.il), with a dbt semantic
layer, a read-only SQL guard, an accuracy eval set and a right-to-left Hebrew UI.

![The opening screen: the site's name and 4,203,898 vehicles, counting up](docs/screenshots/story-hero.png)

## What it does

- **Tells the data's story as you scroll.** Each surprising fact gets its own screen: made-in-China
  cars going from 0.2% to 45% of new models, the color of almost every second car, a 480-car
  photo finish between the two most common models. Numbers count up, bars grow and one chart stays
  pinned while the years advance under your scroll. Every figure is computed from the data on load,
  so the story stays true after a data refresh.
- **Answers any question** in plain Hebrew or English: "כמה רכבים חשמליים יש על הכביש?", "Which
  Tesla model is most common?". A single number becomes a headline figure, a ranking a bar chart,
  everything else a table, and every answer can be downloaded as CSV.
- **Always shows the SQL** that produced the answer, so it can be checked rather than trusted.
- **For developers**: a table browser with the column docs the model reads, and a SQL editor. It is being redesigned, so for now it shows only locally (`SHOW_DEV_PAGE=true` in `.env`).

| Pinned while you scroll | One idea per screen | Ask anything |
|---|---|---|
| ![Share of new cars made in China, by model year](docs/screenshots/story-china.png) | ![Propulsion mix of 2016 vs 2026 models](docs/screenshots/story-mix.png) | ![A question answered with a bar chart and its SQL](docs/screenshots/ask-chart.png) |

## How it works

```mermaid
flowchart LR
    subgraph build["Build (local)"]
        A[data.gov.il<br/>CKAN API] -->|ingest/| B[(raw.*<br/>text, as published)]
        B -->|dbt staging| C[typed, English names,<br/>placeholders → NULL]
        C -->|dbt marts| D[(marts.vehicles<br/>marts.car_models)]
    end
    subgraph serve["Serve (Streamlit)"]
        Q[Question] --> L[LLM<br/>Gemini / Ollama]
        S[Schema context<br/>dbt docs + value lists] --> L
        L -->|SQL| G[sql_guard<br/>SELECT/WITH only + LIMIT]
        G --> X[(DuckDB<br/>read-only, sandboxed)]
        X -->|error| L
        X --> R[Answer + chart + SQL]
    end
    D --> X
    D -. column docs .-> S
```

1. **Ingest** (`ingest/`) finds the datasets through CKAN's `package_search`, streams the CSVs
   (about 1.2 GB), converts Hebrew encodings to UTF-8 and loads them into DuckDB as raw text tables.
2. **dbt** (`dbt_project/`) types and renames the data, joins every vehicle to its model's specs
   and WLTP emissions, and tests the result (unique plates, valid years, valid ranges).
3. **The semantic layer** is the dbt documentation. Column descriptions are written once in
   `models/marts/_marts.yml` and sent to the LLM as the schema. Columns marked
   `meta: {llm_values: true}` also send their real values, so the model writes `'חשמל'`, not
   `'electric'`.
4. **The agent** (`app/agent.py`) asks the model for JSON `{sql, title, explanation}`, runs the
   SQL through the guard, and if DuckDB returns an error, sends it back to the model (up to 2
   retries).
5. **The UI** (`app/streamlit_app.py`, `app/ui/`) picks the visual from the result's shape and
   always shows the executed SQL.

### Safety

The app runs SQL written by a language model, and the developers tab accepts any SQL a visitor
types, so every query is treated as hostile. SQL injection is handled by design: user text is
never pasted into the app's own SQL (the few app queries use parameters or quoted identifiers),
and arbitrary SQL can only run inside these limits:

- **`sql_guard.py`**: DuckDB's own parser must see exactly one `SELECT` statement, the text
  must start with `SELECT` or `WITH`, and the query is wrapped in a `LIMIT`.
- **`db.py`**: the connection is read-only with `enable_external_access = false`, so even a valid
  `SELECT` cannot call `read_csv('C:/...')` or fetch a URL. Extensions can't be loaded, and
  `lock_configuration` stops any query from switching these settings back. Every query is
  stopped after 15 seconds and DuckDB is capped at 1 GB, so one heavy query can't freeze the
  server. Errors are reworded so they never show server paths.
- **The hosted data** is checked against a pinned SHA-256 before it is opened.
- **The LLM**: questions are capped at 300 characters, each visitor gets 20 questions, and a
  site-wide limit (60 per 10 minutes) holds even when someone keeps reloading the page. The
  prompt treats the question as data, and whatever the model writes still passes the guard;
  its titles are HTML-escaped before display.
- **Downloads**: CSV cells that look like spreadsheet formulas are neutralised.

## Accuracy

`evals/questions.yaml` holds 18 questions (Hebrew and English) with answers computed from
hand-written reference SQL. `python -m evals.run_evals` runs them through the agent and reports
accuracy. Provider outages (rate limits, "model overloaded") are reported separately and never
counted as wrong answers.

| Model | Correct | Median time | SQL retries |
|---|---|---|---|
| **gemini-3.5-flash-lite** (default) | **18/18** | **1.2 s** | 0 |
| gemini-3.5-flash | 13/13 answered (5 skipped: provider busy) | 24.8 s | 0 |

The small model is as accurate as the larger one here, at about 20 times the speed. The schema
context does the heavy lifting: with exact Hebrew values in the prompt, a fast model is enough.

## The data

| Table | What it holds |
|---|---|
| `marts.vehicles` | One row per registered vehicle (4.2M): brand, model, year, fuel, propulsion, body type, ownership, colour, plus its model's horsepower, weight, CO2 (WLTP), safety score |
| `marts.car_models` | Model catalogue (103K model-years) with specs, emissions, safety systems, and how many are on the road |

Quirks the pipeline handles:

- **Mixed encodings.** The main registry file is cp1255 (Windows Hebrew); the others are UTF-8.
- **Unescaped quotes.** Values are quoted, but Hebrew abbreviations inside them are not escaped
  (`"איסוזו ארה"ב"`), which breaks standard CSV parsers.
- **Split files.** The registry's "continuation" file holds extra *columns* (tyres, tow hook),
  not extra rows.
- **Placeholders.** `1900-01-01` means "never tested", `999` means "no green index", `0` means
  "not reported".
- **Hybrids hide in `fuel_type`.** Regular hybrids are registered as petrol (`'בנזין'`); only
  `propulsion_technology` identifies them. The column docs tell the model so.

Values that cannot be true are set to NULL in `stg_car_models`, and dbt tests keep them out:

| Column | Cleaned | Why |
|---|---|---|
| `horsepower` | 999 | The field holds 3 digits, so 999 means "999 or more" (a Ferrari SF90 is about 1,000 hp). |
| `total_weight_kg` | under 600 kg | Typos, such as an Audi Q7 at 286 kg. |
| `engine_cc` | electric cars, under 50 cc | An EV has no engine displacement. |
| `co2_wltp_g_km` | electric cars, under 5 g/km | No tailpipe; even the cleanest plug-in hybrid emits more. |

## Run it locally

Windows / PowerShell, Python 3.10+.

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env          # then add your GEMINI_API_KEY (free at aistudio.google.com/apikey)

python -m ingest.run                                          # download and load raw data (~1.2 GB)
dbt build --project-dir dbt_project --profiles-dir dbt_project # build and test the marts
streamlit run app/streamlit_app.py                             # http://localhost:8501
python -m evals.run_evals --sleep 4                            # accuracy report
ruff check . ; pytest                                          # lint and unit tests
```

The LLM provider is chosen in one place: `LLM_PROVIDER` in `.env` (`gemini` or `ollama`). With
Ollama everything runs locally and offline.

Stop the app before re-running the ingest or dbt: DuckDB allows one writing process at a time.

## How changes land

`main` is production: Streamlit Cloud deploys every push to it. CI
(`.github/workflows/ci.yml`) runs on every push and pull request: the linter (ruff), the unit
tests (SQL guard, database sandbox, chart logic) and a compile of every dbt model and test.
Run `ruff check .` and `pytest` locally before pushing.

## Hosted demo

Live at **https://ask-israeli-data.streamlit.app/**. The app runs on Streamlit Community Cloud from this repo (`app/streamlit_app.py`). It installs
only `requirements.txt` (no dbt) and downloads the pre-built marts from a GitHub Release
(about 100 MB) on first start. The release tag is pinned in `app/db.py` (`DEMO_DATA_TAG`), so
code and data always match.

To refresh the data:

```powershell
python -m ingest.run --force
dbt build --project-dir dbt_project --profiles-dir dbt_project
python -m ingest.build_demo                    # writes data/demo/warehouse.duckdb.gz
gh release create data-<date> data/demo/warehouse.duckdb.gz --title "Demo data <date>"
# then set DEMO_DATA_TAG in app/db.py to data-<date>, set DEMO_DATA_SHA256 to the asset's
# SHA-256 (Get-FileHash data/demo/warehouse.duckdb.gz), and push
```

Secrets (`GEMINI_API_KEY`, optionally `GEMINI_MODEL`) go in the app's Secrets on Streamlit Cloud,
never in the repo.

Free Streamlit apps sleep after about 12 hours without visitors. A scheduled GitHub Action
(`.github/workflows/keep-awake.yml`) opens the app in a headless browser every 6 hours and
wakes it if needed, so visitors don't land on a sleeping app.

## Project layout

```
ingest/        find datasets on data.gov.il, download, load raw tables, package demo data
dbt_project/   staging + marts models, tests, and the column docs (the semantic layer)
app/           sql_guard, db, llm (Gemini/Ollama), schema_context, agent, ratelimit
app/ui/        theme (RTL, palette), the scrolling story (story.py + static/), charts, pages
scripts/       keep_awake.py (used by the keep-awake workflow)
evals/         eval questions with expected answers, runner, results
```

## Roadmap

- Follow-up questions ("and only electric?") using the previous question as context
- Few-shot examples picked from the eval set for harder questions
- More datasets: new-car price lists, scrapped vehicles, public transport
- Scheduled data refresh with GitHub Actions
- Tests for the ingest quirks (encodings, unescaped quotes) with small fixture files

---

Built by **Shahar Becker** · [GitHub](https://github.com/shaharbecker1208)
