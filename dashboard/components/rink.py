import io
import base64
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import plotly.graph_objects as go
import streamlit as st
from sportypy.surfaces.hockey import NHLRink

# Rink limits in feet
RINK_RANGES = {
    "offense": ((24.0, 103.0), (-43.5, 43.5)),
    "full": ((-101.0, 101.0), (-43.5, 43.5)),
}

@st.cache_data(show_spinner=False)
def _get_rink_image(display_range="offense"):
    (x_min, x_max), (y_min, y_max) = RINK_RANGES[display_range]
    # Size the figure to the rink window so the image keeps true proportions
    fig = plt.figure(figsize=(12, 12 * (y_max - y_min) / (x_max - x_min)))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()

    rink = NHLRink()
    rink.draw(ax=ax, display_range=display_range, xlim=(x_min, x_max), ylim=(y_min, y_max))
    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min, y_max)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, transparent=True)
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
    on_ice = display_range == "offense"
    fig.update_layout(
        plot_bgcolor="white" if on_ice else "rgba(0,0,0,0)",
        paper_bgcolor="#0A0E1A" if on_ice else "rgba(0,0,0,0)",
        margin=dict(l=0, r=0, t=0, b=0),
        height=height,
        dragmode=False,
    )
    return fig
