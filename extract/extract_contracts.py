import logging
import time
from datetime import datetime, timezone
from extract.connection import get_connection
from extract.logging_config import setup_logging
from extract.nhl_client.nhl_api import get_contracts

logger = logging.getLogger(__name__)

PAGE_SIZE = 50


def create_table(con):
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw_contracts (
            player_id         INTEGER,
            player_name       VARCHAR,
            season_id         INTEGER,
            contract_id       VARCHAR,
            team_abbrev       VARCHAR,
            position          VARCHAR,
            aav_usd           DOUBLE,
            base_salary_usd   DOUBLE,
            signing_bonus_usd DOUBLE,
            total_salary_usd  DOUBLE,
            contract_status   VARCHAR,
            expiry_status     VARCHAR,
            start_season      VARCHAR,
            end_season        VARCHAR,
            two_way           BOOLEAN,
            is_projected      BOOLEAN,
            ingested_at       TIMESTAMP,
            PRIMARY KEY (contract_id, season_id)
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw_team_caps (
            team_abbrev       VARCHAR,
            season_id         INTEGER,
            cap_ceiling_usd   DOUBLE,
            cap_floor_usd     DOUBLE,
            cap_penalties_usd DOUBLE,
            ingested_at       TIMESTAMP,
            PRIMARY KEY (team_abbrev, season_id)
        )
    """)


def get_seasons(con):
    rows = con.execute(
        "SELECT DISTINCT season FROM raw_play_by_play ORDER BY season"
    ).fetchall()
    seasons = [r[0] for r in rows]
    future = [seasons[-1] + 10001 * i for i in range(1, 5)]
    return seasons + future


def fetch_season_contracts(season_id):
    rows = []
    while True:
        response = get_contracts(
            "/players",
            {"season": season_id, "limit": PAGE_SIZE, "offset": len(rows)},
        )
        page = response["data"]
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            break
        time.sleep(1)  # API allows 60 requests per minute
    return rows


def extract_season(con, season_id):
    contracts = fetch_season_contracts(season_id)
    ingested_at = datetime.now(timezone.utc)

    rows = [
        (
            c["playerId"],
            c.get("playerName"),
            c["seasonId"],
            c["contractId"],
            c.get("team"),
            c.get("position"),
            c.get("aavUsd"),
            c.get("baseSalaryUsd"),
            c.get("signingBonusUsd"),
            c.get("totalSalaryUsd"),
            c.get("contractStatus"),
            c.get("expiryStatus"),
            c.get("startSeason"),
            c.get("endSeason"),
            c.get("twoWay"),
            c.get("isProjected"),
            ingested_at,
        )
        for c in contracts
    ]

    team_caps = [
        (
            t["team"],
            season_id,
            t.get("capCeilingUsd"),
            t.get("capFloorUsd"),
            t.get("totalCapPenaltiesUsd"),
            ingested_at,
        )
        for t in get_contracts("/teams", {"season": season_id})["data"]
    ]

    con.execute("BEGIN")
    try:
        con.execute("DELETE FROM raw_team_caps WHERE season_id = ?", [season_id])
        con.executemany(
            """
            INSERT INTO raw_team_caps (
                team_abbrev, season_id, cap_ceiling_usd, cap_floor_usd,
                cap_penalties_usd, ingested_at
            ) VALUES (?,?,?,?,?,?)
            """,
            team_caps,
        )
        con.execute("DELETE FROM raw_contracts WHERE season_id = ?", [season_id])
        con.executemany(
            """
            INSERT INTO raw_contracts (
                player_id, player_name, season_id, contract_id, team_abbrev, position,
                aav_usd, base_salary_usd, signing_bonus_usd, total_salary_usd,
                contract_status, expiry_status, start_season, end_season,
                two_way, is_projected, ingested_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            rows,
        )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return len(rows)


def main():
    con = get_connection()
    create_table(con)

    seasons = get_seasons(con)
    logger.info("Seasons to process: %s", seasons)

    total_rows = 0
    for season in seasons:
        count = extract_season(con, season)
        total_rows += count
        logger.info("Season %d: %d contracts loaded", season, count)

    con.close()
    logger.info("Contracts extraction complete.")
    return total_rows


if __name__ == "__main__":
    setup_logging()
    main()
