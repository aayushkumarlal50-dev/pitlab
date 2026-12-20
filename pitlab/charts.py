"""Plotly building blocks for the live Streamlit application."""

import numpy as np
import plotly.graph_objects as go

TEAL, INK, ORANGE, PALE, GREY = "#00766a", "#183947", "#c76532", "#9ccdc6", "#627b80"
GRADE = [
    [0, "#e1ebe8"],
    [0.18, "#83bdb5"],
    [0.35, "#187e78"],
    [0.57, INK],
    [0.81, ORANGE],
    [1, "#ffbf70"],
]


def style(fig, height=330):
    fig.update_layout(
        height=height,
        margin=dict(l=71, r=39, b=55, t=17),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Source Sans, Source Sans Pro, DejaVu Sans, Arial, sans-serif",
            color=INK,
            size=13,
        ),
        legend=dict(orientation="h", y=-0.26, x=0),
        colorway=[TEAL, ORANGE, INK, PALE],
    )
    fig.update_xaxes(
        gridcolor="#e0e9e6", zeroline=False, automargin=True, title_standoff=10
    )
    fig.update_yaxes(
        gridcolor="#e0e9e6", zeroline=False, automargin=True, title_standoff=10
    )
    return fig


def section(m, values, y, title="Cu %", zmax=1.6, colors=GRADE):
    x, ys, z = m.grid.T
    mask = ys == y
    grid = np.full((z.max() + 1, x.max() + 1), np.nan)
    grid[z[mask], x[mask]] = values[mask]
    fig = go.Figure(
        go.Heatmap(
            z=grid,
            x=np.arange(grid.shape[1]) * 20,
            y=np.arange(grid.shape[0]) * 15,
            zmin=0,
            zmax=zmax,
            colorscale=colors,
            colorbar=dict(title=title, thickness=12),
            hoverongaps=False,
            hovertemplate="X %{x} m · Z %{y} m<br>"
            + title
            + " %{z:.3f}<extra></extra>",
        )
    )
    fig.update_layout(xaxis_title="X (m)", yaxis_title="Z (m)")
    return style(fig, 255)


def mesh(m, mask, feed):
    """Render only exposed quad faces. Internal faces between blocks are omitted."""
    grid = m.grid
    xyz = grid[mask]
    dims = grid.max(axis=0) + 3
    occupied = np.zeros(dims, dtype=bool)
    occupied[tuple((xyz + 1).T)] = True
    vertices = []
    colors = []
    for axis in range(3):
        for sign in [-1, 1]:
            offset = np.eye(3, dtype=int)[axis] * sign
            boundary = ~occupied[tuple((xyz + 1 + offset).T)]
            corners = np.array(
                [[sign, -1, -1], [sign, 1, -1], [sign, 1, 1], [sign, -1, 1]]
            )
            if sign < 0:
                corners = corners[::-1]
            corners = np.roll(corners, axis, axis=1)
            points = (xyz[boundary, None, :] + corners / 2) * [20, 20, 15]
            vertices.append(points.reshape(-1, 3))
            colors.extend(
                np.repeat(np.where(feed[mask][boundary], ORANGE, "#83bcb8"), 2).tolist()
            )
    a, b, c = np.vstack(vertices).T
    faces = np.arange(len(a)).reshape(-1, 4)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
    fig = go.Figure(
        go.Mesh3d(
            x=a,
            y=b,
            z=c,
            i=faces[:, 0],
            j=faces[:, 1],
            k=faces[:, 2],
            facecolor=colors,
            flatshading=True,
            hoverinfo="skip",
            lighting=dict(ambient=0.78, diffuse=0.63, specular=0.1),
        )
    )
    axes = dict(showbackground=False, gridcolor="#d2dfdc", nticks=5)
    fig.update_layout(
        scene=dict(
            aspectmode="data",
            xaxis=dict(**axes, title="X (m)"),
            yaxis=dict(**axes, title="Y (m)"),
            zaxis=dict(**axes, title="Z (m)"),
            camera=dict(
                eye=dict(x=0.75, y=-1.85, z=0.85), projection=dict(type="orthographic")
            ),
        )
    )
    return style(fig, 440)
