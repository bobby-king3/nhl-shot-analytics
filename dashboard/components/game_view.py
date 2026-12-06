import streamlit as st

from dashboard.utils.colors import TEAM_COLORS, DEFAULT_COLORS, TEAM_NAMES, team_logo_url
from dashboard.utils.chart_builders import build_game_shot_map, build_cumulative_xg_chart
from dashboard.utils.data_prep import orient_shots_full_rink, cumulative_xg, shooter_summary
from dashboard.utils.db import get_all_players, get_game_periods, get_game_shots
from dashboard.utils.styling import hex_to_rgb
from dashboard.utils.video import get_video_url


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


def goal_labels(shots, game_type):
    # Goal list label -> highlight clip URL, in game order
    goals = shots[shots["event_type"] == "goal"]
    return {
        f"{period_label(g.period, game_type)} {g.time_in_period} · {g.team_abbrev} · {g.shooter_name or 'Unknown'} · {g.x_goal:.2f} xG": g.highlight_clip_url
        for g in goals.itertuples()
    }


def render_goal_highlights(shots, clip_key, game_type):
    st.markdown(
        "<div class='section-header' style='margin-bottom:0;'>Goal Highlights</div>",
        unsafe_allow_html=True,
    )

    labels = goal_labels(shots, game_type)
    radio_key = f"{clip_key}_radio"

    # Open on the game's first goal that has a clip
    if clip_key not in st.session_state:
        with_clips = [label for label, clip in labels.items() if clip]
        if with_clips:
            st.session_state[clip_key] = labels[with_clips[0]]
            st.session_state[radio_key] = with_clips[0]
        else:
            st.session_state[radio_key] = None

    def on_goal_pick():
        st.session_state[clip_key] = labels.get(st.session_state[radio_key])

    clip_url = st.session_state.get(clip_key)
    if clip_url:
        with st.spinner("Loading clip..."):
            video_url = get_video_url(clip_url)
        if video_url:
            st.video(video_url)
        else:
            st.markdown(f"""
<div style="position:relative; padding-bottom:56.25%; height:0; border-radius:8px; overflow:hidden;">
  <iframe src="{clip_url}" style="position:absolute; top:0; left:0; width:100%; height:100%; border:none;" allowfullscreen></iframe>
</div>
""", unsafe_allow_html=True)
    else:
        st.markdown("""
<div style="
    display:flex; flex-direction:column; align-items:center; justify-content:center;
    padding: 32px 16px; border-radius:8px;
    background:rgba(255,255,255,0.03); border:1px dashed rgba(255,255,255,0.12);
    color:rgba(255,255,255,0.3); font-size:13px; text-align:center; gap:8px;
">
  <div style="font-size:28px;">▶</div>
  <div>Click a goal on the shot map or pick one below</div>
</div>
""", unsafe_allow_html=True)

    if labels:
        st.radio(
            "Goals", list(labels),
            key=radio_key,
            label_visibility="collapsed",
            on_change=on_goal_pick,
        )
    else:
        st.caption("No goals in this game.")


def shooter_table_html(team, team_shooters, color, season, linkable_ids, max_xg):
    rows = ""
    for row in team_shooters.itertuples():
        name = row.shooter_name or "Unknown"
        if row.shooter_id in linkable_ids:
            name = (
                f"<a href='player_card?player={int(row.shooter_id)}&season={season}' target='_self' "
                f"style='color:rgba(255,255,255,0.85); text-decoration:underline; text-underline-offset:3px; "
                f"text-decoration-color:rgba(255,255,255,0.25);'>{name}</a>"
            )
        bar_width = row.xg / max_xg * 100 if max_xg else 0
        goals_style = "font-weight:800; color:#FAFAFA;" if row.goals else "color:rgba(255,255,255,0.35);"
        rows += (
            "<div class='shooter-row'>"
            f"<div style='min-width:0; overflow:hidden; white-space:nowrap; text-overflow:ellipsis;'>{name} "
            f"<span style='font-size:10px; color:rgba(255,255,255,0.45);'>{row.position or ''}</span></div>"
            f"<div class='game-num'>{row.attempts}</div>"
            f"<div class='game-num'>{row.on_goal}</div>"
            f"<div class='game-num' style='{goals_style}'>{row.goals}</div>"
            f"<div style='height:5px; background:rgba(255,255,255,0.08); border-radius:3px; overflow:hidden;'>"
            f"<div style='width:{bar_width:.0f}%; height:100%; background:{color};'></div></div>"
            f"<div class='game-num' style='font-weight:700;'>{row.xg:.2f}</div>"
            "</div>"
        )
    header = (
        "<div class='shooter-row game-row--header'>"
        "<div style='text-align:left;'>Player</div><div style='text-align:right;'>Att</div>"
        "<div style='text-align:right;'>SOG</div><div style='text-align:right;'>G</div>"
        "<div></div><div style='text-align:right;'>xG</div></div>"
    )
    return (
        f"<div class='chart-card'><div class='section-header' style='--team-primary:{color};'>"
        f"{TEAM_NAMES.get(team, team)} Shooters</div>{header}{rows}</div>"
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
  /* st.container(key="game-card-...") gets the same look as .chart-card */
  [class*="st-key-game-card"] {
    background: #141922;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 8px;
    padding: 14px 16px;
  }
  .box-score { border-collapse: collapse; margin: 0 auto; font-size: 14px; }
  .box-score th, .box-score td { padding: 4px 10px; text-align: center; border: 0; }
  .box-score thead th {
    font-size: 10px; font-weight: 400; text-transform: uppercase;
    letter-spacing: 1px; color: rgba(255,255,255,0.5);
  }
  .box-score td { font-family: monospace; }
  .box-xg { font-size: 11px; color: rgba(255,255,255,0.4); margin-left: 4px; }
  .shooter-row {
    display: grid;
    grid-template-columns: minmax(0,1fr) 36px 36px 28px 64px 40px;
    gap: 10px;
    align-items: center;
    padding: 7px 0;
    border-bottom: 1px solid rgba(255,255,255,0.05);
    font-size: 13px;
  }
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
    map_col, video_col = st.columns([3, 2])
    clip_key = f"game_clip_{game['game_id']}"

    with map_col, st.container(key="game-card-map"):
        st.markdown(
            "<div class='section-header' style='margin-bottom:6px;'>Shot Map</div>"
            "<div style='display:flex; justify-content:space-between; font-size:12px; color:rgba(255,255,255,0.5);'>"
            f"<span>‹ {away} attacking</span><span>{home} attacking ›</span></div>",
            unsafe_allow_html=True,
        )
        period_labels = {
            period_label(p, game["game_type"]): p for p in sorted(shots["period"].unique())
        }
        picked = st.pills(
            "Period",
            options=["All"] + list(period_labels),
            default="All",
            key=f"game_period_{game['game_id']}",
            label_visibility="collapsed",
        )
        map_shots = shots if picked in (None, "All") else shots[shots["period"] == period_labels[picked]]

        event = st.plotly_chart(
            build_game_shot_map(map_shots, team_colors, height=300),
            width="stretch",
            on_select="rerun",
            selection_mode="points",
            key=f"game_shot_map_{game['game_id']}",
        )
        st.markdown(
            "<div style='font-size:11px; color:rgba(255,255,255,0.4);'>"
            "★ Goal · ● Shot on goal or missed, sized by xG · ✕ Blocked · click a goal to play it</div>",
            unsafe_allow_html=True,
        )

        # Only a new click on the map changes the video, so a pick from the goal list isn't overwritten
        points = event.selection.points if event else []
        map_clip = points[-1]["customdata"][6] if points else ""
        last_map_key = f"{clip_key}_last_map"
        if map_clip and map_clip != st.session_state.get(last_map_key):
            st.session_state[clip_key] = map_clip
            # Mark the same goal in the goal list
            clip_to_label = {clip: label for label, clip in goal_labels(shots, game["game_type"]).items()}
            st.session_state[f"{clip_key}_radio"] = clip_to_label.get(map_clip)
        st.session_state[last_map_key] = map_clip

    with video_col, st.container(key="game-card-highlights"):
        render_goal_highlights(shots, clip_key, game["game_type"])

    st.markdown("<div style='margin-top:20px'></div>", unsafe_allow_html=True)
    with st.container(key="game-card-xg"):
        st.markdown(
            "<div class='section-header' style='margin-bottom:0;'>Cumulative xG · All situations</div>",
            unsafe_allow_html=True,
        )
        st.plotly_chart(
            build_cumulative_xg_chart(cumulative_xg(shots), team_colors),
            width="stretch",
            key=f"game_xg_chart_{game['game_id']}",
        )

    shooters = shooter_summary(shots)
    linkable_ids = set(get_all_players(int(game["season"]))["player_id"])
    max_xg = shooters["xg"].max() if not shooters.empty else 0
    st.markdown("<div style='margin-top:20px'></div>", unsafe_allow_html=True)
    for column, team in zip(st.columns(2), [away, home]):
        with column:
            st.markdown(
                shooter_table_html(
                    team, shooters[shooters["team_abbrev"] == team], team_colors[team],
                    game["season"], linkable_ids, max_xg,
                ),
                unsafe_allow_html=True,
            )
    st.caption("Att counts every shot attempt, including blocked shots. xG counts unblocked attempts only.")
