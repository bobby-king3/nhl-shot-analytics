import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import streamlit as st

LOCAL_DB = str(Path(__file__).parent.parent.parent / "data" / "nhl.duckdb")

_env_file = Path(__file__).parent.parent.parent / ".env"
if _env_file.exists():
    for _line in _env_file.read_text().splitlines():
        if "=" in _line and not _line.startswith("#"):
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())

def connect() -> duckdb.DuckDBPyConnection:
    local_db = os.environ.get("NHL_LOCAL_DB")
    if local_db:
        return duckdb.connect(local_db, read_only=True)

    try:
        token = st.secrets.get("MOTHERDUCK_TOKEN")
    except Exception:
        token = None
    token = token or os.environ.get("MOTHERDUCK_TOKEN")
    if token:
        os.environ.setdefault("motherduck_token", token)
        return duckdb.connect("md:nhl", read_only=True)

    if os.environ.get("MOTHERDUCK_SSO") == "1":
        return _sso_connection().cursor()
    return duckdb.connect(LOCAL_DB, read_only=True)


@st.cache_resource
def _sso_connection():
    return duckdb.connect("md:nhl", read_only=True)

@st.cache_data(ttl=3600)
def get_last_successful_refresh():
    conn = connect()
    try:
        row = conn.execute(
            "SELECT epoch(completed_at) FROM main.pipeline_status WHERE id = 1"
        ).fetchone()
    except duckdb.CatalogException:
        return None
    finally:
        conn.close()
    if not row:
        return None
    return datetime.fromtimestamp(row[0], ZoneInfo("America/Chicago"))

@st.cache_data(ttl=3600)
def get_league_stats(season: int) -> dict:
    conn = connect()
    row = conn.execute("""
        select
            count(distinct game_id) as games_played,
            round(avg(goals_per_game) * 2, 2) as avg_goals_per_game,
            round(avg(xg_per_game) * 2, 3) as avg_xg_per_game,
            round(avg(sh_pct), 1) as league_sh_pct
        from main.mart_player_shooting
        where season = ?
    """, [season]).fetchone()
    conn.close()
    return {
        "games_played":       row[0],
        "avg_goals_per_game": row[1],
        "avg_xg_per_game":    row[2],
        "league_sh_pct":      row[3],
    }

@st.cache_data(ttl=3600)
def get_leaderboard(season: int, n: int = 20):
    conn = connect()
    df = conn.execute("""
        select
            p.player_id,
            p.full_name,
            p.position,
            m.primary_team_abbrev as team_abbrev,
            p.headshot_url,
            m.primary_team_logo_url as team_logo_url,
            m.games_played,
            m.goals,
            m.shots_on_goal,
            m.sh_pct,
            round(m.total_xg, 1) as total_xg,
            round(m.xg_per_game, 3) as xg_per_game,
            m.xg_per_game_pctile
        from main.mart_player_shooting m
        join main.mart_players p on p.player_id = m.shooter_id
        where m.season = ?
        order by m.total_xg desc
        limit ?
    """, [season, n]).df()
    conn.close()
    return df

@st.cache_data(ttl=3600)
def get_player_stats(player_id: int, season: int):
    conn = connect()
    row = conn.execute("""
        select
            p.full_name,
            p.position,
            m.primary_team_abbrev as team_abbrev,
            p.headshot_url,
            m.primary_team_logo_url as team_logo_url,
            m.games_played,
            m.goals,
            coalesce(m.assists, 0) as assists,
            coalesce(m.points, 0) as points,
            m.shots_on_goal,
            m.sh_pct,
            round(m.total_xg, 1) as total_xg,
            round(m.xg_per_game, 3) as xg_per_game,
            m.goals_per_game_pctile,
            m.sh_pct_pctile,
            m.avg_xg_per_shot_pctile,
            m.xg_per_game_pctile,
            m.rebound_shot_pct_pctile,
            m.shot_distance_pctile,
            m.goals_above_expected,
            m.goals_above_expected_pctile,
            p.sweater_number,
            p.height_in,
            p.weight_lbs,
            p.birth_country,
            p.shoots_catches,
            p.birth_date,
            c.aav_usd,
            c.expiry_status,
            c.end_season
        from main.mart_player_shooting m
        join main.mart_players p on p.player_id = m.shooter_id
        left join main.mart_player_contracts c
            on c.player_id = m.shooter_id and c.season = m.season
        where m.shooter_id = ? and m.season = ?
    """, [player_id, season]).fetchone()
    conn.close()
    return row


@st.cache_data(ttl=3600)
def get_player_shots(player_id: int, season: int):
    conn = connect()
    df = conn.execute("""
        select
            game_id,
            game_date,
            event_type,
            shot_type,
            x_coord,
            y_coord,
            net_x,
            shot_distance,
            shot_angle,
            x_goal,
            strength,
            period,
            time_in_period,
            is_rush,
            is_rebound,
            highlight_clip_url
        from main.mart_shot_events
        where shooter_id = ? and season = ?
          and x_coord is not null and y_coord is not null
          and period < 5
    """, [player_id, season]).df()
    conn.close()
    return df

@st.cache_data(ttl=3600)
def get_player_game_log(player_id: int, season: int):
    conn = connect()
    df = conn.execute("""
        with player_games as (
            select
                game_id,
                team_id,
                count(*) as shots,
                count(*) filter (where event_type = 'goal') as goals,
                round(sum(coalesce(x_goal, 0)) filter (where event_type != 'blocked-shot'), 3) as xg
            from main.mart_shot_events
            where shooter_id = ? and season = ?
              and period < 5
            group by game_id, team_id
        )
        select
            pg.game_id,
            row_number() over (order by pg.game_id) as game_num,
            pg.shots,
            pg.goals,
            pg.xg,
            tg.opponent_abbrev as opponent,
            tg.is_home,
            tg.game_date
        from player_games pg
        join main.mart_team_games tg
          on tg.game_id = pg.game_id
         and tg.team_id = pg.team_id
        order by pg.game_id
    """, [player_id, season]).df()
    conn.close()
    return df

@st.cache_data(ttl=3600)
def get_all_players(season: int):
    conn = connect()
    df = conn.execute("""
        select
            p.player_id,
            p.full_name,
            p.position,
            m.primary_team_abbrev as team_abbrev
        from main.mart_player_shooting m
        join main.mart_players p on p.player_id = m.shooter_id
        where m.season = ? 
        and p.position <> 'G'
        order by p.last_name
    """, [season]).df()
    conn.close()
    return df

@st.cache_data(ttl=3600)
def get_teams(season: int):
    conn = connect()
    rows = conn.execute("""
        select distinct team_abbrev
        from main.mart_team_games
        where season = ?
        order by team_abbrev
    """, [season]).fetchall()
    conn.close()
    return [r[0] for r in rows]

@st.cache_data(ttl=3600)
def get_player_season_log(player_id: int):
    conn = connect()
    df = conn.execute("""
        select
            season,
            games_played,
            goals,
            coalesce(assists, 0) as assists,
            coalesce(points, 0) as points,
            shots_on_goal,
            sh_pct,
            round(total_xg, 1) as total_xg,
            round(xg_per_game, 3) as xg_per_game,
            goals_above_expected
        from main.mart_player_shooting
        where shooter_id = ?
        order by season asc
    """, [player_id]).df()
    conn.close()
    return df

@st.cache_data(ttl=3600)
def get_available_seasons():
    conn = connect()
    rows = conn.execute("""
        select distinct season from main.mart_team_games order by season desc
    """).fetchall()
    conn.close()
    return [r[0] for r in rows]

@st.cache_data(ttl=3600)
def get_team_game_log(team_abbrev: str, season: int, five_on_five: bool):
    suffix = "_5v5" if five_on_five else ""
    with connect() as conn:
        return conn.execute(f"""
            select
                game_id,
                row_number() over (order by game_date, game_id) as game_num,
                game_date,
                opponent_abbrev as opponent,
                is_home,
                gf,
                ga,
                xg_for{suffix} as xg_for,
                xg_against{suffix} as xg_against,
                result
            from main.mart_team_games
            where team_abbrev = ? and season = ? and game_type = 2
            order by game_date, game_id
        """, [team_abbrev, season]).df()


@st.cache_data(ttl=3600)
def get_all_team_stats(season: int, five_on_five: bool):
    suffix = "_5v5" if five_on_five else ""
    with connect() as conn:
        return conn.execute(f"""
            with situation_stats as (
                select
                    team_abbrev, games_played, wins, losses, otl, points,
                    goals_for{suffix} as goals_for,
                    goals_against{suffix} as goals_against,
                    sog_for{suffix} as sog_for,
                    unblocked_attempts_for{suffix} as unblocked_attempts_for,
                    unblocked_attempts_against{suffix} as unblocked_attempts_against,
                    xg_for{suffix} as xg_for,
                    xg_against{suffix} as xg_against,
                    games_with_xg{suffix} as games_with_xg
                from main.mart_team_season
                where season = ?
            )
            select *,
                points * 50.0 / nullif(games_played, 0) as points_pct,
                goals_for * 100.0 / nullif(goals_for + goals_against, 0) as gf_pct,
                goals_for * 100.0 / nullif(sog_for, 0) as sh_pct,
                goals_for * 1.0 / nullif(games_played, 0) as gf_per_game,
                goals_against * 1.0 / nullif(games_played, 0) as ga_per_game,
                unblocked_attempts_for * 100.0
                    / nullif(unblocked_attempts_for + unblocked_attempts_against, 0) as fenwick_pct,
                xg_for * 100.0 / nullif(xg_for + xg_against, 0) as xg_pct,
                xg_for / nullif(games_with_xg, 0) as xg_for_per_game,
                xg_against / nullif(games_with_xg, 0) as xg_against_per_game,
                (xg_for - xg_against) / nullif(games_with_xg, 0) as xg_diff_per_game
            from situation_stats
        """, [season]).df()


@st.cache_data(ttl=3600)
def get_team_roster(team_abbrev: str, season: int):
    conn = connect()
    df = conn.execute("""
        select
            p.player_id,
            p.full_name,
            p.last_name,
            p.position,
            p.headshot_url,
            m.primary_team_logo_url as team_logo_url,
            m.games_played,
            m.goals,
            coalesce(m.assists, 0)  as assists,
            coalesce(m.points, 0)  as points,
            m.shots_on_goal,
            m.sh_pct,
            round(m.total_xg, 1) as total_xg,
            round(m.xg_per_game, 3) as xg_per_game,
            m.goals_above_expected  as gax,
            c.aav_usd,
            c.end_season
        from main.mart_player_shooting m
        join main.mart_players p on p.player_id = m.shooter_id
        left join main.mart_player_contracts c
            on c.player_id = m.shooter_id and c.season = m.season
        where m.primary_team_abbrev = ? and m.season = ? and p.position <> 'G'
        order by m.total_xg desc
    """, [team_abbrev, season]).df()
    conn.close()
    return df


@st.cache_data(ttl=3600)
def get_games_per_date():
    with connect() as conn:
        rows = conn.execute("""
            select game_date, count(distinct game_id) as games
            from main.mart_team_games
            group by game_date
            order by game_date
        """).fetchall()
    return {game_date: games for game_date, games in rows}


@st.cache_data(ttl=3600)
def get_games_on_date(game_date):
    with connect() as conn:
        return conn.execute("""
            select
                home.game_id,
                away.team_abbrev as away_team,
                home.team_abbrev as home_team,
                away.gf as away_goals,
                home.gf as home_goals,
                home.last_period_type,
                away.xg_for as away_xg,
                home.xg_for as home_xg,
                away.sog_for as away_sog,
                home.sog_for as home_sog
            from main.mart_team_games as home
            join main.mart_team_games as away
                on away.game_id = home.game_id
                and not away.is_home
            where home.is_home
                and home.game_date = ?
            order by home.game_id
        """, [game_date]).df()


@st.cache_data(ttl=3600)
def get_game(game_id: int):
    with connect() as conn:
        cursor = conn.execute("""
            select
                home.game_id,
                home.season,
                home.game_type,
                home.game_date,
                away.team_abbrev as away_team,
                home.team_abbrev as home_team,
                away.gf as away_goals,
                home.gf as home_goals,
                home.last_period_type
            from main.mart_team_games as home
            join main.mart_team_games as away
                on away.game_id = home.game_id
                and not away.is_home
            where home.is_home
                and home.game_id = ?
        """, [game_id])
        row = cursor.fetchone()
        columns = [c[0] for c in cursor.description]
    return None if row is None else dict(zip(columns, row))


@st.cache_data(ttl=3600)
def get_game_periods(game_id: int):
    # Goals per team per period; shootout attempts excluded
    with connect() as conn:
        return conn.execute("""
            select
                t.team_abbrev,
                s.period,
                count(*) filter (where s.event_type = 'goal') as goals
            from main.mart_shot_events as s
            join main.mart_team_games as t
                on t.game_id = s.game_id
                and t.team_id = s.team_id
            where s.game_id = ?
                and not (t.game_type = 2 and s.period = 5)
            group by t.team_abbrev, s.period
        """, [game_id]).df()


@st.cache_data(ttl=3600)
def get_game_shots(game_id: int):
    with connect() as conn:
        return conn.execute("""
            select
                s.event_id,
                t.team_abbrev,
                t.is_home,
                s.period,
                s.time_in_period,
                s.seconds_in_period,
                s.event_type,
                s.x_coord,
                s.y_coord,
                s.net_x,
                s.shot_distance,
                s.is_empty_net,
                s.x_goal,
                s.strength,
                s.highlight_clip_url,
                s.shooter_id,
                shooter.full_name as shooter_name,
                shooter.position
            from main.mart_shot_events as s
            join main.mart_team_games as t
                on t.game_id = s.game_id
                and t.team_id = s.team_id
            left join main.mart_players as shooter
                on shooter.player_id = s.shooter_id
            where s.game_id = ?
                and s.x_coord is not null
                and s.y_coord is not null
                and not (t.game_type = 2 and s.period = 5)
            order by s.period, s.seconds_in_period
        """, [game_id]).df()
