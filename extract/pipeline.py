import logging
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from extract.connection import get_connection
from extract.logging_config import setup_logging

logger = logging.getLogger(__name__)

from extract.extract_games import main as run_extract_games
from extract.extract_play_by_play import main as run_extract_play_by_play
from extract.extract_players import main as run_extract_players
from extract.extract_skater_stats import main as run_extract_skater_stats
from extract.extract_moneypuck import main as run_extract_moneypuck
from extract.extract_contracts import main as run_extract_contracts

ROOT = Path(__file__).parent.parent
DBT_DIR = ROOT / "transform" / "dbt_project"


def section(label):
    logger.info("─" * 60)
    logger.info("  %s", label)
    logger.info("─" * 60)


def run_dbt(*command):
    result = subprocess.run(
        ["dbt", *command, "--profiles-dir", str(DBT_DIR), "--project-dir", str(DBT_DIR)],
        cwd=ROOT,
        env={**os.environ, "motherduck_token": os.environ.get("MOTHERDUCK_TOKEN", "")},
    )
    if result.returncode != 0:
        raise RuntimeError(f"dbt {command} failed (exit {result.returncode})")


def record_rows_loaded(run_started_at, source, rows_loaded):
    con = get_connection()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS main.pipeline_runs (
                run_started_at TIMESTAMPTZ NOT NULL,
                source         VARCHAR NOT NULL,
                rows_loaded    BIGINT
            )
        """)
        con.execute(
            "INSERT INTO main.pipeline_runs VALUES (?, ?, ?)",
            [run_started_at, source, rows_loaded],
        )
    finally:
        con.close()


def record_successful_refresh():
    con = get_connection()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS main.pipeline_status (
                id INTEGER PRIMARY KEY,
                completed_at TIMESTAMPTZ NOT NULL
            )
        """)
        con.execute("""
            INSERT INTO main.pipeline_status (id, completed_at)
            VALUES (1, ?)
            ON CONFLICT (id) DO UPDATE SET completed_at = EXCLUDED.completed_at
        """, [datetime.now(timezone.utc)])
    finally:
        con.close()


def main():
    logger.info("NHL Shot Intelligence Pipeline Starting")
    run_started_at = datetime.now(timezone.utc)

    section("1/7  Extract games")
    record_rows_loaded(run_started_at, "games", run_extract_games())

    section("2/7  Extract play-by-play")
    record_rows_loaded(run_started_at, "play_by_play", run_extract_play_by_play())

    section("3/7  Extract players")
    record_rows_loaded(run_started_at, "players", run_extract_players())

    section("4/7  Extract skater stats")
    record_rows_loaded(run_started_at, "skater_stats", run_extract_skater_stats())

    section("5/7  Extract MoneyPuck shots")
    record_rows_loaded(run_started_at, "moneypuck", run_extract_moneypuck())

    section("6/7  Extract contracts")

    try:
        record_rows_loaded(run_started_at, "contracts", run_extract_contracts())
    except Exception:
        logger.exception("Contracts extract failed, continuing with existing contract data")

    section("7/7  dbt (deps → source freshness → build)")
    run_dbt("deps")
    run_dbt("source", "freshness")
    run_dbt("build")

    record_successful_refresh()
    logger.info("Pipeline complete")


if __name__ == "__main__":
    setup_logging()
    main()
