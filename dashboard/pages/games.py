import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from datetime import date, timedelta

import streamlit as st

from dashboard.components.game_view import render_game
from dashboard.utils.colors import TEAM_COLORS, DEFAULT_COLORS, TEAM_NAMES, team_logo_url
from dashboard.utils.db import get_available_seasons, get_games_per_date, get_games_on_date, get_game

st.markdown("""
<style>
  .block-container {
    padding-top: 1rem !important;
    padding-left: 1.5rem !important;
    padding-right: 1.5rem !important;
    max-width: 100% !important;
  }
  .chart-card {
    background: #141922;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 8px;
    padding: 18px;
  }
  .section-header {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    letter-spacing: 0.4px;
    margin-bottom: 14px;
    font-weight: 650;
    color: rgba(255,255,255,0.88);
  }
  .section-header::before {
    content: "";
    width: 3px;
    height: 14px;
    border-radius: 1px;
    background: var(--team-primary, #C8102E);
  }
  .game-row {
    display: grid;
    grid-template-columns: minmax(0,1fr) 20px minmax(0,1fr) 48px 44px 44px 56px 36px;
    gap: 12px;
    align-items: center;
    padding: 9px 0;
    border-bottom: 1px solid rgba(255,255,255,0.05);
    font-size: 13px;
  }
  a.game-row { color: inherit; text-decoration: none; }
  a.game-row:hover { background: rgba(255,255,255,0.03); }
  .game-row--header {
    padding: 0 0 6px;
    border-bottom: 1px solid rgba(255,255,255,0.1);
    color: rgba(255,255,255,0.5);
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 1px;
  }
  .game-team { display: flex; align-items: center; gap: 8px; min-width: 0; white-space: nowrap; overflow: hidden; }
  .game-team img { width: 24px; height: 24px; object-fit: contain; }
  .game-num { font-family: monospace; font-size: 12px; text-align: right; }
  .game-tag {
    font-size: 10px; font-weight: 700; text-align: center;
    color: rgba(255,200,50,0.9); border: 1px solid rgba(255,200,50,0.4);
    background: rgba(255,200,50,0.12); border-radius: 4px; padding: 1px 0;
  }
</style>
""", unsafe_allow_html=True)

seasons = get_available_seasons()
season_labels = {s: f"{str(s)[:4]}-{str(s)[4:]}" for s in seasons}

url_season = None
try:
    url_season = int(st.query_params.get("season", ""))
except (ValueError, TypeError):
    pass

url_date = None
try:
    url_date = date.fromisoformat(st.query_params.get("date", ""))
except (ValueError, TypeError):
    pass

selected_season = st.sidebar.selectbox(
    "Season", options=seasons, format_func=lambda s: season_labels[s],
    index=seasons.index(url_season) if url_season in seasons else 0,
    key="g_season",
)

games_per_date = get_games_per_date(selected_season)
game_dates = list(games_per_date)

date_key = f"g_date_{selected_season}"
if date_key not in st.session_state:
    st.session_state[date_key] = url_date if url_date in games_per_date else game_dates[-1]

selected_date = st.sidebar.date_input(
    "Date",
    min_value=game_dates[0],
    max_value=game_dates[-1],
    key=date_key,
)

st.query_params["season"] = str(selected_season)
st.query_params["date"] = selected_date.isoformat()

# A game link adds ?game=<id>; show that game unless the sidebar date has moved off it
url_game = st.query_params.get("game", "")
if url_game:
    game = get_game(int(url_game)) if url_game.isdigit() else None
    if game is not None and game["game_date"] == selected_date:
        render_game(game)
        st.stop()
    del st.query_params["game"]

# Day buttons for the week (Mon-Sun) around the selected date, only days with games
week_start = selected_date - timedelta(days=selected_date.weekday())
week_days = [
    week_start + timedelta(days=i) for i in range(7)
    if week_start + timedelta(days=i) in games_per_date
]

day_key = f"g_day_{selected_date}"

def on_day_pick():
    picked = st.session_state[day_key]
    if picked:
        st.session_state[date_key] = picked

st.header(f"{selected_date:%A, %B} {selected_date.day}")

if week_days:
    st.pills(
        "Day",
        options=week_days,
        default=selected_date if selected_date in week_days else None,
        format_func=lambda d: f"{d:%a %b} {d.day} ({games_per_date[d]})",
        key=day_key,
        on_change=on_day_pick,
        label_visibility="collapsed",
    )

games = get_games_on_date(selected_date)
if games.empty:
    st.info("No games on this date. Pick another day in the sidebar.")
    st.stop()

def team_cell(team, won):
    weight = 700 if won else 400
    color = "#FAFAFA" if won else "rgba(255,255,255,0.6)"
    return (
        f"<div class='game-team' style='font-weight:{weight}; color:{color};'>"
        f"<img src='{team_logo_url(team)}' alt=''>{TEAM_NAMES.get(team, team)}</div>"
    )

def xg_cell(team, xg, other_xg):
    color = TEAM_COLORS.get(team, DEFAULT_COLORS)[0] if xg >= other_xg else "rgba(255,255,255,0.45)"
    return f"<div class='game-num' style='color:{color}; font-weight:700;'>{xg:.2f}</div>"

rows_html = ""
for game in games.itertuples():
    away_won = game.away_goals > game.home_goals
    tag = game.last_period_type if game.last_period_type in ("OT", "SO") else ""
    rows_html += (
        f"<a class='game-row' href='?season={selected_season}&date={selected_date}&game={game.game_id}' target='_self'>"
        + team_cell(game.away_team, away_won)
        + "<div style='color:rgba(255,255,255,0.45); text-align:center;'>at</div>"
        + team_cell(game.home_team, not away_won)
        + f"<div class='game-num' style='color:rgba(255,255,255,0.75);'>{game.away_goals}–{game.home_goals}</div>"
        + xg_cell(game.away_team, game.away_xg, game.home_xg)
        + xg_cell(game.home_team, game.home_xg, game.away_xg)
        + f"<div class='game-num' style='color:rgba(255,255,255,0.45);'>{game.away_sog}–{game.home_sog}</div>"
        + (f"<div class='game-tag'>{tag}</div>" if tag else "<div></div>")
        + "</a>"
    )

header_html = (
    "<div class='game-row game-row--header'>"
    "<div>Away</div><div></div><div>Home</div>"
    "<div style='text-align:right;'>Final</div>"
    "<div style='text-align:right;'>xG A</div><div style='text-align:right;'>xG H</div>"
    "<div style='text-align:right;'>SOG</div><div></div>"
    "</div>"
)

st.markdown(
    "<div class='chart-card'><div class='section-header'>Final Scores</div>"
    + header_html
    + rows_html
    + "</div>",
    unsafe_allow_html=True,
)
