# Daily gating report

Airflow pipeline for a material planning standup: load parts data into SQLite, run a shortage query, write which part is the **gate** (the one that caps how many cars you can build).

Data is fake. The method is the point.

## What it does

1. Load `build_plan`, `bom`, `inventory`, and `open_po` CSVs into SQLite
2. SQL: need vs on-hand + incoming POs
3. Save `output/gating_report.csv` and a `gating_report` table in `data/supply_chain.db`

Expected gate with the sample data: **Battery Cell** — 1,000 cars planned, 2 cells each, only 600 on hand + incoming, so the build is capped at **300 cars**.

## Run the script first (no Airflow)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python dags/gating_logic.py
```

Then open `output/gating_report.csv`, or:

```bash
sqlite3 data/supply_chain.db "SELECT part_name, qty_needed, qty_supply, qty_short, max_cars, is_gate FROM gating_report;"
```

## Run it in Airflow

Needs Docker Desktop.

```bash
docker compose up
```

Wait until the webserver is up (first start installs pandas and can take a few minutes). Open [http://localhost:8080](http://localhost:8080)

- User: `admin`
- Password: `admin`

Turn on `material_planning_gating` and click **Trigger**. The load, SQL, and save tasks write the CSV to `output/`. The final task emails the CSV if configured and shows as skipped otherwise.

Stop with `docker compose down`.

## Email the daily report

Enable 2-Step Verification and create a [Google app password](https://myaccount.google.com/apppasswords) for the Gmail account that will send the report. Add these settings to a local `.env` file in the project root. Git ignores this file.

```dotenv
REPORT_EMAIL_TO=you@gmail.com
# Optional. Defaults to REPORT_EMAIL_TO.
REPORT_EMAIL_FROM=you@gmail.com
REPORT_EMAIL_APP_PASSWORD=your-app-password
```

Run `docker compose up -d` to load the settings, then trigger the DAG in Airflow. The `email_report` task sends the CSV attachment after `save_report` succeeds.

## Interview one-liner

Daily Airflow DAG that uses SQL on SQLite to flag gating parts for material planning. In production the CSVs would be warehouse tables and the last step could email the top shortages.
