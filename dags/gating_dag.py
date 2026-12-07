"""Daily material-planning gating report."""

from datetime import datetime

from airflow.decorators import dag, task


@dag(
    dag_id="material_planning_gating",
    start_date=datetime(2026, 1, 1),
    schedule="@daily",
    catchup=False,
    tags=["material-planning"],
)
def material_planning_gating():
    @task
    def load_to_sqlite() -> str:
        from gating_logic import load_csvs

        return load_csvs()

    @task
    def run_shortage_sql() -> str:
        from gating_logic import run_sql_report

        return run_sql_report()

    @task
    def save_report() -> str:
        from gating_logic import export_csv

        return export_csv()

    load_to_sqlite() >> run_shortage_sql() >> save_report()


material_planning_gating()
