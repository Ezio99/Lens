"""Generate PNG visualisations of the Analyst and Explorer agent graphs.

Usage:
    python -m agents.visualize
"""

from __future__ import annotations

from pathlib import Path

OUTPUT_DIR = Path(__file__).parent


def save_graph_png(graph, name: str) -> Path:
    png_bytes = graph.get_graph().draw_mermaid_png()
    path = OUTPUT_DIR / f"{name}.png"
    path.write_bytes(png_bytes)
    print(f"Saved {path}")
    return path


if __name__ == "__main__":
    # Import here so module-level LLM/DB singletons are only created when running the script
    from agents.analyst.graph import analyst_graph
    from agents.explorer.graph import explorer_graph

    save_graph_png(analyst_graph, "analyst_graph")
    save_graph_png(explorer_graph, "explorer_graph")
