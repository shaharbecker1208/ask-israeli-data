# Ask Israeli Data

Ask questions in Hebrew or English about Israeli open data and get answers backed by
generated SQL.

> Status: early. Data ingestion and a Streamlit explorer work; the dbt models and the
> LLM text-to-SQL layer are next.

## Data

Both datasets come from the Ministry of Transport on [data.gov.il](https://data.gov.il)
and are found at run time through the CKAN API (`package_search`):

| Raw table | Source | What it holds |
|---|---|---|
| `raw.private_vehicles` | מספרי רישוי של כלי רכב פרטיים ומסחריים | One row per registered private/commercial vehicle: plate, make, model code, year, colour, fuel, ownership, last test date |
| `raw.private_vehicles_extra` | same package, "המשך" file | Extra columns for the same vehicles (tyre codes, tow hook), keyed by `mispar_rechev` |
| `raw.car_models` | תוצרים ודגמים של כלי רכב (WLTP) | Model catalogue: engine, weight, safety features, WLTP CO2 emissions, pollution group |

Raw tables keep every column as text, exactly as published. Typing and cleaning are done
in dbt.

### Quirks handled by the ingest

- **Mixed encodings.** The main registry file is cp1255 (Windows Hebrew), and the
  other files are UTF-8. Each file's encoding is detected and the file is saved as UTF-8.
- **Unescaped quotes.** Values are wrapped in `"` but Hebrew abbreviations inside them are
  not escaped (`"איסוזו ארה"ב"`). Since values never contain the `|` delimiter, the loader
  reads without quote handling and strips the outer quotes itself.
- **Download host.** CKAN lists file URLs on `e.data.gov.il`, which requires a sign-in.
  The same files are served anonymously from `data.gov.il/dataset/<pkg>/resource/<id>/download/`.

## Setup (Windows / PowerShell)

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # then fill in your keys
```

## Ingest

```powershell
python -m ingest.run                    # download (~1.2 GB) and load into data/warehouse.duckdb
python -m ingest.run --only car_models  # just one dataset
python -m ingest.run --force            # re-download even if files exist
```

Downloads go to `data/raw/` (git-ignored). Each load is recorded in `raw._ingest_log`.

## UI

```powershell
streamlit run app/streamlit_app.py      # opens http://localhost:8501
```

- **Overview**: headline numbers and charts (top manufacturers, fuel types, production years)
- **Browse tables**: columns and the first rows of each raw table
- **SQL**: run your own read-only queries, with examples; the SQL that actually ran is shown
  next to the result

Every query goes through `app/sql_guard.py`. It must be a single `SELECT`/`WITH` statement,
checked with DuckDB's own parser, and it is wrapped in a `LIMIT`. The connection is also opened
read-only with file and network access disabled, so even a valid `SELECT` can't call
`read_csv('C:/...')`.

Stop the app before re-running the ingest: DuckDB allows only one process to write to the
warehouse file.

## Hosted demo

The app is deployed on Streamlit Community Cloud straight from this repo (main file
`app/streamlit_app.py`). The hosted app can't run the 1.2 GB ingest, and the warehouse is too
big for git, so it's published as a GitHub Release asset. On first start the app downloads the
latest one (about 150 MB):

```powershell
python -m ingest.build_demo   # writes data/demo/warehouse.duckdb.gz
gh release create data-<date> data/demo/warehouse.duckdb.gz --title "Demo data <date>"
```

Secrets (`GEMINI_API_KEY` etc.) go in the app's Secrets settings on Streamlit Cloud, never in
the repo.

## Project layout

```
ingest/       download from data.gov.il and load raw tables into DuckDB
dbt_project/  staging and mart models, tests, column docs (the LLM's schema context)
app/          text-to-SQL core and Streamlit UI
evals/        eval questions with expected answers, and an accuracy runner
data/         raw downloads and the DuckDB warehouse (not committed)
```
