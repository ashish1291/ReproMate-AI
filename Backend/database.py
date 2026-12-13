
import sqlite3
import json
from pathlib import Path
from datetime import datetime, timezone


# Database file location
import os

DATABASE_PATH = Path(
    os.getenv(
        "DATABASE_PATH",
        str(Path(__file__).resolve().parent / "reproMate.db")
    )
)


# New fields added to the test history
NEW_COLUMNS = {
    "failed_step": "TEXT",
    "expected_vs_actual": "TEXT",
    "error_explanation": "TEXT",
    "suggested_fix": "TEXT"
}


# Create database and update existing table
def initialize_database():

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS test_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                website_url TEXT NOT NULL,
                bug_title TEXT NOT NULL,
                summary TEXT,
                severity TEXT,
                test_status TEXT NOT NULL,
                test_output TEXT,
                evidence TEXT
            )
        """)

        # Check which columns already exist
        cursor.execute("PRAGMA table_info(test_history)")
        existing_columns = {
            row["name"] if isinstance(row, sqlite3.Row) else row[1]
            for row in cursor.fetchall()
        }

        # Add missing columns without deleting old records
        for column_name, column_type in NEW_COLUMNS.items():

            if column_name not in existing_columns:
                cursor.execute(
                    f"ALTER TABLE test_history ADD COLUMN {column_name} {column_type}"
                )

        connection.commit()

    finally:
        connection.close()


# Save a completed test report
def save_test_history(website_url, report):

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO test_history (
                created_at,
                website_url,
                bug_title,
                summary,
                severity,
                test_status,
                test_output,
                evidence,
                failed_step,
                expected_vs_actual,
                error_explanation,
                suggested_fix
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now(timezone.utc).isoformat(),
            str(website_url),
            report["bug_title"],
            report["summary"],
            report["severity"],
            report["test_status"],
            report["test_output"],
            json.dumps(report["evidence"]),
            report.get("failed_step"),
            report.get("expected_vs_actual"),
            report.get("error_explanation"),
            report.get("suggested_fix")
        ))

        connection.commit()

        return cursor.lastrowid

    finally:
        connection.close()


# Retrieve all saved test history records
def get_test_history():

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        connection.row_factory = sqlite3.Row

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                id,
                created_at,
                website_url,
                bug_title,
                summary,
                severity,
                test_status,
                test_output,
                evidence,
                failed_step,
                expected_vs_actual,
                error_explanation,
                suggested_fix
            FROM test_history
            ORDER BY id DESC
        """)

        rows = cursor.fetchall()

        history = []

        for row in rows:

            record = dict(row)

            record["evidence"] = json.loads(
                record["evidence"] or "[]"
            )

            history.append(record)

        return history

    finally:
        connection.close()
