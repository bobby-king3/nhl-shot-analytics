import numpy as np

def prepare_filtered_shots(shots_df, game_log_df, strength_sel, period_sel, event_sel):
    strength_opts = shots_df["strength"].dropna().unique()
    period_opts = shots_df["period"].dropna().unique()
    event_opts = shots_df["event_type"].dropna().unique()

    active_strength = strength_sel if strength_sel else strength_opts
    active_period = period_sel if period_sel else period_opts
    active_event = event_sel if event_sel else event_opts

    filtered = shots_df[
        shots_df["strength"].isin(active_strength) &
        shots_df["period"].isin(active_period) &
        shots_df["event_type"].isin(active_event)
    ].copy()

    mask = filtered["net_x"] < 0
    filtered.loc[mask, "x_coord"] = -filtered.loc[mask, "x_coord"]
    filtered.loc[mask, "y_coord"] = -filtered.loc[mask, "y_coord"]

    filtered = filtered.merge(
        game_log_df[["game_id", "opponent", "is_home"]], on="game_id", how="left"
    )

    filtered["date_str"] = filtered["game_date"].dt.strftime("%b %d").fillna("—")
    prefix = np.where(filtered["is_home"], "vs ", "at ")
    filtered["opp_label"] = prefix + filtered["opponent"].fillna("—")

    return filtered

def split_shots_by_type(filtered_shots):
    goals = filtered_shots[filtered_shots["event_type"] == "goal"]
    blocked = filtered_shots[filtered_shots["event_type"] == "blocked-shot"]
    nongoals = filtered_shots[~filtered_shots["event_type"].isin(["goal", "blocked-shot"])]
    return goals, blocked, nongoals

def apply_shot_type_filter(goals_df, blocked_df, nongoals_df, selected_shot_type):
    if selected_shot_type:
        return (
            goals_df[goals_df["shot_type"] == selected_shot_type],
            blocked_df[blocked_df["shot_type"] == selected_shot_type],
            nongoals_df[nongoals_df["shot_type"] == selected_shot_type],
        )
    return goals_df, blocked_df, nongoals_df

def validate_selected_shot_type(filtered_shots, selected_shot_type):
    if selected_shot_type is None:
        return None

    available_shot_types = set(filtered_shots["shot_type"].dropna())
    return selected_shot_type if selected_shot_type in available_shot_types else None

def prepare_shot_type_breakdown(filtered_shots):
    breakdown = (
        filtered_shots[filtered_shots["shot_type"].notna()]
        .groupby("shot_type")
        .agg(shots=("event_type", "count"), goals=("event_type", lambda x: (x == "goal").sum()))
        .reset_index()
        .assign(
            shots=lambda d: d["shots"].astype(int),
            goals=lambda d: d["goals"].astype(int),
            sh_pct=lambda d: (d["goals"].astype(float) / d["shots"].astype(float) * 100).round(1),
            volume_pct=lambda d: (d["shots"].astype(float) / d["shots"].sum() * 100).round(1),
        )
        .sort_values("shots", ascending=True)
    )
    return breakdown

def extract_clip_url(customdata):
    n = len(customdata)
    if n == 9:
        idx = 6   # non goal selection (event_type, dist, angle, xg, strength, period, clip_url, date, opp)
    elif n == 8:
        idx = 5   # goal selection (dist, angle, xg, strength, period, clip_url, date, opp)
    else:
        return "" 
    url = str(customdata[idx])
    if url not in ("", "nan", "None"):
        return url
    return ""

def orient_shots_full_rink(shots_df):
    # Home team shoots at the right net, away team at the left
    shots = shots_df.copy()
    shoots_right = shots["net_x"] > 0
    # Shots over 100 ft have the wrong net_x and belong at the other net,
    # except empty-net shots, which really are taken from that far out
    wrong_net = (shots["shot_distance"] > 100) & ~shots["is_empty_net"].fillna(False).astype(bool)
    shoots_right = shoots_right ^ wrong_net
    flip = shoots_right != shots["is_home"]
    shots.loc[flip, ["x_coord", "y_coord"]] *= -1
    return shots

def cumulative_xg(shots_df):
    # Running xG per team by game minute; blocked shots carry no xG
    unblocked = shots_df[shots_df["event_type"] != "blocked-shot"].copy()
    unblocked["minute"] = ((unblocked["period"] - 1) * 1200 + unblocked["seconds_in_period"]) / 60
    unblocked = unblocked.sort_values("minute")
    unblocked["cum_xg"] = unblocked["x_goal"].fillna(0).groupby(unblocked["team_abbrev"]).cumsum()
    return unblocked

def shooter_summary(shots_df):
    shots = shots_df.assign(
        on_goal=shots_df["event_type"].isin(["shot-on-goal", "goal"]),
        goal=shots_df["event_type"] == "goal",
        # Blocked shots don't count toward xG
        xg=shots_df["x_goal"].fillna(0).where(shots_df["event_type"] != "blocked-shot", 0),
    )
    return (
        shots.groupby(["team_abbrev", "shooter_id", "shooter_name", "position"], dropna=False)
        .agg(attempts=("event_type", "size"), on_goal=("on_goal", "sum"), goals=("goal", "sum"), xg=("xg", "sum"))
        .reset_index()
        .sort_values(["xg", "attempts"], ascending=False)
    )
