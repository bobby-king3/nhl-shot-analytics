import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st

from dashboard.utils.db import get_available_seasons, get_game_dates, get_games_on_date

seasons = get_available_seasons()
season_labels = {s: f"{str(s)[:4]}-{str(s)[4:]}" for s in seasons}

selected_season = st.sidebar.selectbox(
    "Season", options=seasons, format_func=lambda s: season_labels[s],
    key="g_season",
)

game_dates = get_game_dates(selected_season)
selected_date = st.sidebar.date_input(
    "Date",
    value=game_dates[-1],
    min_value=game_dates[0],
    max_value=game_dates[-1],
    key=f"g_date_{selected_season}",
)

st.header(f"{selected_date:%A, %B} {selected_date.day}")

games = get_games_on_date(selected_date)
if games.empty:
    st.info("No games on this date. Pick another day in the sidebar.")
    st.stop()

games["Final"] = games["last_period_type"].map({"REG": "", "OT": "OT", "SO": "SO"})
games["Score"] = games["away_goals"].astype(str) + "–" + games["home_goals"].astype(str)

st.dataframe(
    games[["away_team", "home_team", "Score", "Final", "away_xg", "home_xg", "away_sog", "home_sog"]],
    column_config={
        "away_team": "Away",
        "home_team": "Home",
        "away_xg": st.column_config.NumberColumn("Away xG", format="%.2f"),
        "home_xg": st.column_config.NumberColumn("Home xG", format="%.2f"),
        "away_sog": "Away SOG",
        "home_sog": "Home SOG",
    },
    hide_index=True,
    width="stretch",
)
