# Ask Israeli Data

Natural-language questions (Hebrew or English) over Israeli open data, answered with text-to-SQL.
Portfolio project: code quality, clarity and a great README matter as much as features.

## Stack
- Python 3.10 in a virtual env (`.venv`), Windows + PowerShell
- DuckDB as the local warehouse (`data/warehouse.duckdb`)
- dbt (dbt-duckdb) for staging and mart models, with column descriptions and tests
- LLM layer with pluggable providers: Gemini (default) and Ollama (local)
- Streamlit UI

## Data
- Source: data.gov.il (CKAN API) - Ministry of Transport private vehicles registry, plus the car models dataset (incl. WLTP emissions)
- Raw downloads go in `data/raw/` and are never committed
- The dbt column descriptions are the schema context sent to the LLM (semantic layer)

## Rules
- Provider is chosen in one place: `LLM_PROVIDER` in `.env` (`gemini` or `ollama`); model names also come from `.env`
- Secrets only in `.env`; commit `.env.example`, never `.env`
- Generated SQL must be read-only: SELECT/WITH only, always add a LIMIT, reject anything else
- On SQL error, send the error back to the LLM and retry up to 2 times
- Always show the user the generated SQL next to the result
- Keep an eval set (`evals/questions.yaml`) of questions with expected answers, and a script that reports accuracy
- Small, focused commits with clear messages
- Never commit to `main` directly: work on a branch (`feat/`, `fix/`, `data/`, `ci/`, `docs/`) and open a PR; CI (ruff, pytest, dbt compile) must pass before merging
- Plan before large changes; explain non-obvious code with short comments
- Keep the README up to date as features land

## Structure
- `ingest/` - download and load raw data into DuckDB
- `dbt_project/` - dbt models, tests, docs
- `app/` - text-to-SQL core (`llm.py`, `sql_guard.py`, `agent.py`) and Streamlit UI
- `evals/` - eval questions and runner
