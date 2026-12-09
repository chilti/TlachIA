"""
TlachIA Unified Prototype - Interactive Plotly JSON Adapter.

Converts analytical outputs and SOM/UMAP topology artifacts into serialized
{data, layout} Plotly JSON dictionaries for react-plotly.js without writing
temporary HTML files to disk. Optionally loads sos-mcp-services viz_tools.
"""
import importlib.util
from pathlib import Path
from typing import Any, Dict, List, Optional

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ..config import settings


def get_sos_viz_module():
    """Lazily loads sos-mcp-services viz_tools.py if present in workspace."""
    sos_dir = settings.resolve_path(settings.sos_mcp_dir)
    viz_path = sos_dir / "services" / "openalex" / "tools" / "viz_tools.py"
    if not viz_path.exists():
        return None
    spec = importlib.util.spec_from_file_location("sos_viz_tools", str(viz_path))
    if not spec or not spec.loader:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _serialize_fig(fig: go.Figure) -> Dict[str, Any]:
    payload = fig.to_plotly_json()
    return {
        "data": payload.get("data", []),
        "layout": payload.get("layout", {}),
    }


def build_timeseries_figure(
    annual_series: List[Dict[str, Any]],
    title: str = "Evolución Anual: Producción vs. FWCI",
) -> Dict[str, Any]:
    """Dual-axis bar + line chart (documents per year vs average FWCI)."""
    years = [row["year"] for row in annual_series]
    docs = [row["num_documents"] for row in annual_series]
    fwci = [row["fwci_avg"] for row in annual_series]

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=years, y=docs, name="Documentos", marker_color="#2563EB", opacity=0.85),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=years,
            y=fwci,
            name="FWCI Promedio",
            mode="lines+markers",
            line={"color": "#F59E0B", "width": 2.5},
        ),
        secondary_y=True,
    )
    if years:
        fig.add_hline(y=1.0, line_dash="dot", line_color="#94A3B8", secondary_y=True)

    fig.update_layout(
        title=title,
        template="plotly_white",
        hovermode="x unified",
        legend={"orientation": "h", "y": -0.2},
        margin={"l": 45, "r": 45, "t": 45, "b": 45},
    )
    fig.update_yaxes(title_text="Publicaciones", secondary_y=False)
    fig.update_yaxes(title_text="FWCI (Mundo = 1.0)", secondary_y=True)
    return _serialize_fig(fig)


def build_oa_donut_figure(
    oa_distribution: Dict[str, int],
    title: str = "Distribución por Vía de Acceso Abierto",
) -> Dict[str, Any]:
    """Donut chart covering the 6 Open Access pathways."""
    labels_map = [
        ("diamond", "Diamante", "#0EA5E9"),
        ("gold", "Gold APC", "#F59E0B"),
        ("hybrid", "Hybrid", "#8B5CF6"),
        ("green", "Green", "#10B981"),
        ("bronze", "Bronze", "#D97706"),
        ("closed", "Closed", "#64748B"),
    ]
    labels = [lbl for key, lbl, _ in labels_map if oa_distribution.get(key, 0) > 0]
    values = [oa_distribution.get(key, 0) for key, _, _ in labels_map if oa_distribution.get(key, 0) > 0]
    colors = [col for key, _, col in labels_map if oa_distribution.get(key, 0) > 0]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.52,
                marker={"colors": colors},
                textinfo="label+percent",
            )
        ]
    )
    fig.update_layout(
        title=title,
        template="plotly_white",
        margin={"l": 20, "r": 20, "t": 45, "b": 20},
    )
    return _serialize_fig(fig)


def build_benchmark_figure(
    comparison_rows: List[Dict[str, Any]],
    title: str = "Comparativa Institucional (Volumen vs. FWCI)",
) -> Dict[str, Any]:
    """Comparative dual-metric bar/marker chart across multiple institutions."""
    names = [r.get("short_name") or r["institution_ror"] for r in comparison_rows]
    docs = [r.get("num_documents", 0) for r in comparison_rows]
    fwci = [r.get("fwci_avg", 0.0) for r in comparison_rows]

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=names, y=docs, name="Documentos", marker_color="#0F4C81"),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=names,
            y=fwci,
            name="FWCI Promedio",
            mode="markers+lines",
            marker={"size": 10, "color": "#D97706"},
        ),
        secondary_y=True,
    )
    fig.add_hline(y=1.0, line_dash="dot", line_color="#94A3B8", secondary_y=True)
    fig.update_layout(
        title=title,
        template="plotly_white",
        margin={"l": 45, "r": 45, "t": 45, "b": 45},
    )
    return _serialize_fig(fig)


def build_som_umatrix_figure(
    hex_grid: List[Dict[str, Any]],
    umatrix: List[Any],
    clustering: List[int],
    frequencies: List[float],
    title: str = "Mapa Autoorganizado (SOM) — U-Matrix",
) -> Dict[str, Any]:
    """Interactive hexagonal SOM U-Matrix scatter plot."""
    flat_umatrix = (
        [float(val) for row in umatrix for val in row]
        if umatrix and isinstance(umatrix[0], list)
        else [float(val) for val in umatrix]
    )
    xs = [cell["x"] for cell in hex_grid]
    ys = [cell["y"] for cell in hex_grid]
    texts = [
        f"Neurona ({cell['row']},{cell['col']})<br>Cluster: {clustering[i]}<br>Frec. Norm: {float(frequencies[i]):.2f}<br>U-Dist: {flat_umatrix[i]:.3f}"
        for i, cell in enumerate(hex_grid)
    ]
    fig = go.Figure(
        data=[
            go.Scatter(
                x=xs,
                y=ys,
                mode="markers",
                text=texts,
                hoverinfo="text",
                marker={
                    "symbol": "hexagon",
                    "size": 18,
                    "color": flat_umatrix,
                    "colorscale": "Viridis",
                    "showscale": True,
                    "colorbar": {"title": "U-Matrix"},
                    "line": {"width": 1, "color": "#FFFFFF"},
                },
            )
        ]
    )
    fig.update_layout(
        title=title,
        template="plotly_white",
        xaxis={"showgrid": False, "zeroline": False, "showticklabels": False},
        yaxis={"showgrid": False, "zeroline": False, "showticklabels": False, "scaleanchor": "x"},
        margin={"l": 20, "r": 20, "t": 45, "b": 20},
    )
    return _serialize_fig(fig)


def build_umap_scatter_figure(
    points: List[Dict[str, Any]],
    title: str = "Proyección UMAP",
) -> Dict[str, Any]:
    """2D or 3D interactive UMAP scatter plot."""
    if not points:
        return _serialize_fig(go.Figure())

    has_z = "z" in points[0] and points[0]["z"] is not None
    labels = [p.get("label", "") for p in points]
    clusters = [str(p.get("cluster", 0)) for p in points]

    if has_z:
        trace = go.Scatter3d(
            x=[p["x"] for p in points],
            y=[p["y"] for p in points],
            z=[p["z"] for p in points],
            mode="markers",
            text=labels,
            marker={"size": 5, "color": [p.get("cluster", 0) for p in points], "colorscale": "Turbo"},
        )
    else:
        trace = go.Scatter(
            x=[p["x"] for p in points],
            y=[p["y"] for p in points],
            mode="markers",
            text=[f"{lbl} (Cluster {cl})" for lbl, cl in zip(labels, clusters)],
            hoverinfo="text",
            marker={"size": 8, "color": [p.get("cluster", 0) for p in points], "colorscale": "Turbo"},
        )

    fig = go.Figure(data=[trace])
    fig.update_layout(
        title=title,
        template="plotly_white",
        margin={"l": 25, "r": 25, "t": 45, "b": 25},
    )
    return _serialize_fig(fig)
