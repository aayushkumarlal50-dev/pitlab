"""Export a true-scale solid pit envelope and a cutaway of material inside it."""

import numpy as np


def render_3d(blocks, dest):
    import pyvista as pv

    dest.mkdir(parents=True, exist_ok=True)
    xyz = blocks[["x", "y", "z"]].to_numpy(int)
    dims = xyz.max(axis=0) + 1
    grid = pv.ImageData(
        dimensions=dims + 1, spacing=(20, 20, 15), origin=(-10, -10, -7.5)
    )
    index = np.ravel_multi_index(xyz.T, dims, order="F")
    for name in ["id", "cu_pct", "year", "mill"]:
        a = np.full(grid.n_cells, -1.0, dtype=float)
        a[index] = blocks[name].to_numpy(float)
        grid.cell_data[name] = a
    chosen = blocks.pit.to_numpy()

    def surface(selector):
        return grid.extract_cells(index[selector]).extract_surface()

    surface(chosen).save(dest / "pit.vtp")
    # Remove a near-side slice so that mill feed is visible through the waste cap.
    view = chosen & (xyz[:, 1] >= 16)
    plot = pv.Plotter(off_screen=True, window_size=(2000, 960), lighting="light kit")
    plot.set_background("#f7f8f5")
    for feed, color, edge in [
        (False, "#82b8b6", "#326163"),
        (True, "#e88c4f", "#854325"),
    ]:
        mesh = surface(view & (blocks.mill.to_numpy() == feed))
        if mesh.n_cells:
            plot.add_mesh(
                mesh,
                color=color,
                show_edges=True,
                edge_color=edge,
                line_width=0.7,
                ambient=0.33,
                diffuse=0.72,
                specular=0.05,
                show_scalar_bar=False,
            )
    plot.camera_position = [(1840, -2140, 1560), (760, 510, 135), (0, 0, 1)]
    plot.enable_parallel_projection()
    plot.reset_camera()
    plot.camera.zoom(1.85)
    plot.show(screenshot=str(dest / "pit.png"))


if __name__ == "__main__":
    from . import ROOT
    import pandas as pd

    render_3d(pd.read_csv(ROOT / "results/blocks.csv"), ROOT / "results/figures")
