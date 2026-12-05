import io
import base64
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import plotly.graph_objects as go
import streamlit as st
from sportypy.surfaces.hockey import NHLRink

# x and y limits in feet for each view; "offense" is the half rink the Players page uses
RINK_RANGES = {
    "offense": ((24.0, 103.0), (-43.5, 43.5)),
    "full": ((-101.0, 101.0), (-43.5, 43.5)),
}

@st.cache_data(show_spinner=False)
def _get_rink_image(display_range="offense"):
    (x_min, x_max), (y_min, y_max) = RINK_RANGES[display_range]
    fig, ax = plt.subplots(figsize=(12, 8), facecolor="white")
    plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
    ax.set_axis_off()

    rink = NHLRink()
    rink.draw(ax=ax, display_range=display_range, xlim=(x_min, x_max), ylim=(y_min, y_max))

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, facecolor="white", bbox_inches="tight", pad_inches=0)
    plt.close(fig)
    buf.seek(0)

    return f"data:image/png;base64,{base64.b64encode(buf.read()).decode()}"

def make_rink_figure(height=460, display_range="offense"):
    (x_min, x_max), (y_min, y_max) = RINK_RANGES[display_range]
    fig = go.Figure()

    fig.add_layout_image(dict(
        source=_get_rink_image(display_range),
        xref="x", yref="y",
        x=x_min, y=y_max,
        sizex=x_max - x_min,
        sizey=y_max - y_min,
        sizing="stretch",
        layer="below",
        opacity=1.0,
    ))

    fig.update_xaxes(range=[x_min, x_max], showgrid=False, zeroline=False, showticklabels=False, fixedrange=True)
    fig.update_yaxes(range=[y_min, y_max], showgrid=False, zeroline=False, showticklabels=False, fixedrange=True,
                     scaleanchor="x", scaleratio=1)
    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="#0A0E1A",
        margin=dict(l=0, r=0, t=0, b=0),
        height=height,
        dragmode=False,
    )
    return fig
