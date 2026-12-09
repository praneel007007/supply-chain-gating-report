import csv
import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path


# build the email summary by week
def report_summary(report: Path) -> str:
    by_week = {}
    with report.open(newline="", encoding="utf-8") as csv_file:
        for row in csv.DictReader(csv_file):
            by_week.setdefault(row["week"], []).append(row)

    summaries = []
    for week, rows in sorted(by_week.items()):
        planned = int(rows[0]["cars_planned"])
        capacity = min(int(row["max_cars"]) for row in rows)
        supported = min(planned, capacity)
        lines = [
            f"Build week: {week}",
            f"Planned build: {planned:,} cars",
            f"Supported build: {supported:,} cars",
            f"Gap to plan: {planned - supported:,} cars",
        ]
        if supported == planned:
            lines.append("Limiting part: None for this plan")
        else:
            gates = [row for row in rows if int(row["max_cars"]) == capacity]
            lines.append("Limiting part: " + ", ".join(row["part_name"] for row in gates))
            shortages = [
                f'{int(row["qty_short"]):,} ' + (
                    "cells" if row["part_id"] == "BAT-CELL" else f'units of {row["part_name"]}'
                )
                for row in gates
            ]
            lines.append("Part shortage: " + "; ".join(shortages))
            next_capacities = [
                int(row["max_cars"])
                for row in rows
                if capacity < int(row["max_cars"]) < planned
            ]
            if next_capacities:
                next_capacity = min(next_capacities)
                names = [
                    row["part_name"] for row in rows if int(row["max_cars"]) == next_capacity
                ]
                each = " each" if len(names) > 1 else ""
                lines.append(
                    f'Next constraints: {" and ".join(names)} ({next_capacity:,} cars{each})'
                )
            else:
                lines.append("Next constraints: None below plan")
        summaries.append("\n".join(lines))

    return "\n\n".join(summaries) or "The report contains no build-plan rows."


# send the summary with the csv attached
def send_report(report_path: str) -> bool:
    recipient = os.environ.get("REPORT_EMAIL_TO", "").strip()
    if not recipient:
        return False

    sender = os.environ.get("REPORT_EMAIL_FROM", "").strip() or recipient
    app_password = "".join(os.environ.get("REPORT_EMAIL_APP_PASSWORD", "").split())
    if not app_password:
        raise ValueError("Set REPORT_EMAIL_APP_PASSWORD to the sending account's Google app password.")

    report = Path(report_path)
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = "Daily material-planning gating report"
    message.set_content(f"{report_summary(report)}\n\nSee the attached CSV for the full report.")
    message.add_attachment(
        report.read_bytes(), maintype="text", subtype="csv", filename=report.name
    )
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20, context=ssl.create_default_context()) as smtp:
        smtp.login(sender, app_password)
        smtp.send_message(message)
    return True
