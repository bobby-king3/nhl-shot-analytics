import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from datetime import date

import streamlit as st

from dashboard.components.game_view import render_game
from dashboard.utils.colors import TEAM_NAMES, matchup_colors, team_logo_url
from dashboard.utils.db import get_games_per_date, get_games_on_date, get_game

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
  .game-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 12px;
  }
  a.game-tile {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 14px 16px;
    background: #141922;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 8px;
    color: inherit;
    text-decoration: none;
  }
  a.game-tile:hover { border-color: rgba(255,255,255,0.25); }
  .game-status { display: flex; justify-content: space-between; align-items: center; font-size: 11px; color: rgba(255,255,255,0.45); }
  .game-team { display: flex; align-items: center; gap: 10px; font-size: 15px; }
  .game-team img { width: 28px; height: 28px; object-fit: contain; }
  .game-team-name { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .game-score { font-size: 22px; font-weight: 700; }
  .game-stats {
    display: grid;
    grid-template-columns: auto 1fr auto;
    gap: 8px;
    align-items: center;
    padding-top: 10px;
    border-top: 1px solid rgba(255,255,255,0.07);
    font-family: monospace;
    font-size: 12px;
  }
  .game-tag {
    font-size: 10px; font-weight: 700; text-align: center; padding: 1px 6px;
    color: rgba(255,200,50,0.9); border: 1px solid rgba(255,200,50,0.4);
    background: rgba(255,200,50,0.12); border-radius: 4px;
  }
</style>
""", unsafe_allow_html=True)

url_date = None
try:
    url_date = date.fromisoformat(st.query_params.get("date", ""))
except (ValueError, TypeError):
    pass

# Every game day across all seasons; the date decides the season
games_per_date = get_games_per_date()
game_dates = list(games_per_date)

date_key = "g_date"
if date_key not in st.session_state:
    st.session_state[date_key] = url_date if url_date in games_per_date else game_dates[-1]

selected_date = st.sidebar.date_input(
    "Date",
    min_value=game_dates[0],
    max_value=game_dates[-1],
    key=date_key,
)

st.query_params.pop("season", None)
st.query_params["date"] = selected_date.isoformat()

# A game link adds ?game=<id>; show that game unless the sidebar date has moved off it
url_game = st.query_params.get("game", "")
if url_game:
    game = get_game(int(url_game)) if url_game.isdigit() else None
    if game is not None and game["game_date"] == selected_date:
        render_game(game)
        st.stop()
    del st.query_params["game"]

# Previous / next buttons jump to the nearest days that have games
earlier_days = [d for d in game_dates if d < selected_date]
later_days = [d for d in game_dates if d > selected_date]
prev_day = earlier_days[-1] if earlier_days else None
next_day = later_days[0] if later_days else None

def go_to_day(day):
    st.session_state[date_key] = day

prev_col, title_col, next_col = st.columns([1, 3, 1], vertical_alignment="center")
with prev_col:
    st.button(
        f"‹ {prev_day:%a, %b} {prev_day.day}" if prev_day else "‹",
        on_click=go_to_day, args=(prev_day,), disabled=prev_day is None, width="stretch", key="g_prev",
    )
with title_col:
    st.markdown(
        f"<h2 style='text-align:center; margin:0;'>{selected_date:%A, %B} {selected_date.day}</h2>",
        unsafe_allow_html=True,
    )
with next_col:
    st.button(
        f"{next_day:%a, %b} {next_day.day} ›" if next_day else "›",
        on_click=go_to_day, args=(next_day,), disabled=next_day is None, width="stretch", key="g_next",
    )

games = get_games_on_date(selected_date)
if games.empty:
    st.info("No games on this date. Pick another day in the sidebar.")
    st.stop()

def team_line(team, goals, won):
    color = "#FAFAFA" if won else "rgba(255,255,255,0.55)"
    weight = 700 if won else 400
    return (
        f"<div class='game-team' style='color:{color}; font-weight:{weight};'>"
        f"<img src='{team_logo_url(team)}' alt=''>"
        f"<span class='game-team-name'>{TEAM_NAMES.get(team, team)}</span>"
        f"<span class='game-score'>{goals}</span></div>"
    )

tiles_html = ""
for game in games.itertuples():
    away_won = game.away_goals > game.home_goals
    tag = game.last_period_type if game.last_period_type in ("OT", "SO") else ""
    tag_html = f"<span class='game-tag'>{tag}</span>" if tag else ""
    away_color, home_color = matchup_colors(game.away_team, game.home_team)
    away_share = game.away_xg / (game.away_xg + game.home_xg) * 100 if game.away_xg + game.home_xg else 50
    tiles_html += (
        f"<a class='game-tile' href='?date={selected_date}&game={game.game_id}' target='_self'>"
        f"<div class='game-status'><span>Final</span>{tag_html}</div>"
        + team_line(game.away_team, game.away_goals, away_won)
        + team_line(game.home_team, game.home_goals, not away_won)
        + "<div class='game-stats'>"
        f"<span style='color:{away_color}; font-weight:700;'>{game.away_xg:.2f}</span>"
        "<div style='display:flex; height:6px; border-radius:3px; overflow:hidden;'>"
        f"<div style='width:{away_share:.0f}%; background:{away_color};'></div>"
        f"<div style='flex:1; background:{home_color};'></div></div>"
        f"<span style='color:{home_color}; font-weight:700; text-align:right;'>{game.home_xg:.2f}</span>"
        f"<span style='color:rgba(255,255,255,0.45);'>xG</span><span></span>"
        f"<span style='color:rgba(255,255,255,0.45); text-align:right;'>{game.away_sog}–{game.home_sog} SOG</span>"
        "</div></a>"
    )

st.markdown(
    "<div class='section-header'>Final Scores</div>"
    f"<div class='game-grid'>{tiles_html}</div>",
    unsafe_allow_html=True,
)
