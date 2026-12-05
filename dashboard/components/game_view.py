import streamlit as st

from dashboard.utils.colors import TEAM_COLORS, DEFAULT_COLORS, TEAM_NAMES, team_logo_url
from dashboard.utils.chart_builders import build_game_shot_map
from dashboard.utils.data_prep import orient_shots_full_rink
from dashboard.utils.db import get_game_periods, get_game_shots
from dashboard.utils.styling import hex_to_rgb


def period_label(period, game_type):
    if period <= 3:
        return ["1st", "2nd", "3rd"][period - 1]
    if game_type == 2 or period == 4:
        return "OT"
    return f"{period - 3}OT"


def team_block(team, goals, won, side):
    primary = TEAM_COLORS.get(team, DEFAULT_COLORS)[0]
    r, g, b = hex_to_rgb(primary)
    logo_bg = "rgba(255,255,255,0.22)" if (0.299 * r + 0.587 * g + 0.114 * b) < 115 else "rgba(255,255,255,0.04)"
    direction = "row" if side == "Away" else "row-reverse"
    align = "left" if side == "Away" else "right"
    score_color = primary if won else "rgba(255,255,255,0.55)"
    return f"""
<div style="display:flex; flex-direction:{direction}; align-items:center; gap:20px;">
  <div style="flex-shrink:0; background:{logo_bg}; border-radius:8px; padding:12px; border:1px solid rgba(255,255,255,0.08);">
    <img src="{team_logo_url(team)}" alt="{TEAM_NAMES.get(team, team)} logo" style="display:block; height:72px; width:72px; object-fit:contain; overflow:hidden;" />
  </div>
  <div style="text-align:{align}; min-width:0;">
    <div style="font-size:26px; font-weight:700; color:#FAFAFA; line-height:1.15; letter-spacing:-0.5px; word-break:normal; overflow-wrap:normal;">{TEAM_NAMES.get(team, team)}</div>
    <div style="font-size:13px; color:rgba(255,255,255,0.4); margin-top:4px; letter-spacing:0.8px;">{side}</div>
  </div>
  <div style="margin-{'left' if side == 'Away' else 'right'}:auto; font-size:64px; font-weight:700; line-height:1; color:{score_color};">{goals}</div>
</div>"""


def box_score_html(game):
    periods_df = get_game_periods(int(game["game_id"]))
    periods = sorted(periods_df["period"].unique()) if not periods_df.empty else [1, 2, 3]
    teams = [game["away_team"], game["home_team"]]
    finals = {game["away_team"]: int(game["away_goals"]), game["home_team"]: int(game["home_goals"])}
    shootout = game["last_period_type"] == "SO"

    head = "".join(f"<th>{period_label(p, game['game_type'])}</th>" for p in periods)
    head += "<th>SO</th>" if shootout else ""
    head += "<th>T</th>"

    body = ""
    for team in teams:
        team_rows = periods_df[periods_df["team_abbrev"] == team].set_index("period")
        cells, period_goals = "", 0
        for p in periods:
            goals = int(team_rows.at[p, "goals"]) if p in team_rows.index else 0
            xg = float(team_rows.at[p, "xg"]) if p in team_rows.index else 0.0
            period_goals += goals
            cells += f"<td>{goals}<span class='box-xg'>{xg:.1f}</span></td>"
        if shootout:
            # The shootout winner gets one extra goal on the final score
            cells += f"<td>{finals[team] - period_goals}</td>"
        color = TEAM_COLORS.get(team, DEFAULT_COLORS)[0]
        body += (
            f"<tr><th style='color:{color}; text-align:left;'>{team}</th>{cells}"
            f"<td style='font-weight:800;'>{finals[team]}</td></tr>"
        )

    return (
        "<table class='box-score'>"
        f"<thead><tr><th></th>{head}</tr></thead><tbody>{body}</tbody></table>"
        "<div style='font-size:11px; color:rgba(255,255,255,0.35); margin-top:4px;'>Goals, with xG beside</div>"
    )


def render_game(game):
    away, home = game["away_team"], game["home_team"]
    away_won = game["away_goals"] > game["home_goals"]
    game_date = game["game_date"]
    status = {"OT": "Final/OT", "SO": "Final/SO"}.get(game["last_period_type"], "Final")
    away_color = TEAM_COLORS.get(away, DEFAULT_COLORS)[0]
    home_color = TEAM_COLORS.get(home, DEFAULT_COLORS)[0]
    ar, ag, ab = hex_to_rgb(away_color)
    hr, hg, hb = hex_to_rgb(home_color)

    st.markdown("""
<style>
  .box-score { border-collapse: collapse; margin: 0 auto; font-size: 14px; }
  .box-score th, .box-score td { padding: 4px 10px; text-align: center; border: 0; }
  .box-score thead th {
    font-size: 10px; font-weight: 400; text-transform: uppercase;
    letter-spacing: 1px; color: rgba(255,255,255,0.5);
  }
  .box-score td { font-family: monospace; }
  .box-xg { font-size: 11px; color: rgba(255,255,255,0.4); margin-left: 4px; }
</style>
""", unsafe_allow_html=True)

    back_href = f"?season={game['season']}&date={game_date:%Y-%m-%d}"
    st.markdown(
        f"<a href='{back_href}' target='_self' style='font-size:13px; color:rgba(255,255,255,0.55); text-decoration:none;'>"
        f"‹ All games on {game_date:%b} {game_date.day}</a>",
        unsafe_allow_html=True,
    )

    st.markdown(f"""
<div style="
  background: linear-gradient(90deg, rgba({ar},{ag},{ab},0.14) 0%, #11151d 50%, rgba({hr},{hg},{hb},0.14) 100%);
  border-bottom: 2px solid;
  border-image: linear-gradient(90deg, {away_color} 50%, {home_color} 50%) 1;
  padding: 24px 20px 20px;
  margin-top: 8px;
  display: grid;
  grid-template-columns: minmax(0,1fr) auto minmax(0,1fr);
  gap: 28px;
  align-items: center;
">
  {team_block(away, game['away_goals'], away_won, 'Away')}
  <div style="text-align:center;">
    <div style="font-size:15px; font-weight:600; color:#FAFAFA;">{status}</div>
    <div style="font-size:13px; color:rgba(255,255,255,0.4); margin:2px 0 10px; letter-spacing:0.8px;">{game_date:%a, %b} {game_date.day}, {game_date.year}</div>
    {box_score_html(game)}
  </div>
  {team_block(home, game['home_goals'], not away_won, 'Home')}
</div>
""", unsafe_allow_html=True)

    shots = orient_shots_full_rink(get_game_shots(int(game["game_id"])))
    team_colors = {away: away_color, home: home_color}

    st.markdown("<div style='margin-top:20px'></div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='chart-card' style='padding:12px 16px;'><div class='section-header' style='margin-bottom:6px;'>Shot Map</div>"
        "<div style='display:flex; justify-content:space-between; font-size:12px; color:rgba(255,255,255,0.5);'>"
        f"<span>‹ {away} attacking</span><span>{home} attacking ›</span></div></div>",
        unsafe_allow_html=True,
    )
    st.plotly_chart(build_game_shot_map(shots, team_colors), width="stretch", key="game_shot_map")
    st.markdown(
        "<div style='font-size:11px; color:rgba(255,255,255,0.4);'>"
        "★ Goal · ● Shot on goal or missed, sized by xG · ✕ Blocked</div>",
        unsafe_allow_html=True,
    )
