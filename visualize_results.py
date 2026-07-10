#!/usr/bin/env python3
"""Create homework-ready PNG visualizations from Neo4j-exported CSV files."""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def save_bar(df: pd.DataFrame, metric: str, title: str, filename: str, top_n: int = 20) -> None:
    ranked = df.nlargest(top_n, metric).sort_values(metric)
    fig, ax = plt.subplots(figsize=(10, 7))
    ax.barh(ranked["domain"], ranked[metric])
    ax.set_title(title)
    ax.set_xlabel(metric)
    ax.set_ylabel("Domain")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(RESULTS / filename, dpi=180, bbox_inches="tight")
    plt.close(fig)


def build_graph(edges: pd.DataFrame, nodes: pd.DataFrame | None = None) -> nx.Graph:
    """Build the graph and preserve isolated domains from centralities.csv."""
    graph = nx.Graph()
    if nodes is not None and "domain" in nodes.columns:
        graph.add_nodes_from(nodes["domain"].dropna().astype(str))
    for row in edges.itertuples(index=False):
        graph.add_edge(str(row.source), str(row.target),
                       weight=float(row.weight), is_bridge=bool(row.is_bridge))
    return graph


def plot_bridges(graph: nx.Graph) -> None:
    if graph.number_of_nodes() == 0:
        return
    pos = nx.spring_layout(graph, seed=42, weight="weight")
    bridges = [(u, v) for u, v, data in graph.edges(data=True) if data.get("is_bridge")]
    ordinary = [(u, v) for u, v, data in graph.edges(data=True) if not data.get("is_bridge")]

    fig, ax = plt.subplots(figsize=(13, 10))
    nx.draw_networkx_edges(graph, pos, edgelist=ordinary, width=0.5, alpha=0.25, ax=ax)
    nx.draw_networkx_edges(graph, pos, edgelist=bridges, width=2.5, style="dashed", ax=ax)
    degree = dict(graph.degree())
    node_sizes = [80 + 30 * math.sqrt(max(degree.get(node, 0), 0)) for node in graph.nodes()]
    nx.draw_networkx_nodes(graph, pos, node_size=node_sizes, ax=ax)
    labels = {n: n for n, d in sorted(degree.items(), key=lambda x: x[1], reverse=True)[:20]}
    nx.draw_networkx_labels(graph, pos, labels=labels, font_size=7, ax=ax)
    ax.set_title("Bridge edges in the undirected domain graph\n(dashed/thicker edges are bridges)")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(RESULTS / "bridges_network.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_communities(graph: nx.Graph, nodes: pd.DataFrame) -> None:
    if graph.number_of_nodes() == 0:
        return
    community_map = dict(zip(nodes["domain"].astype(str), nodes["community"].fillna("unknown").astype(str)))
    communities = {name: idx for idx, name in enumerate(sorted(set(community_map.values())))}
    node_values = [communities.get(community_map.get(node, "unknown"), -1) for node in graph.nodes()]
    pagerank_map = dict(zip(nodes["domain"].astype(str), nodes["pagerank"].fillna(0.0)))
    max_pr = max(pagerank_map.values(), default=1.0) or 1.0
    node_sizes = [100 + 1100 * math.sqrt(max(pagerank_map.get(node, 0.0), 0.0) / max_pr)
                  for node in graph.nodes()]
    pos = nx.spring_layout(graph, seed=42, weight="weight")

    fig, ax = plt.subplots(figsize=(13, 10))
    nx.draw_networkx_edges(graph, pos, width=0.5, alpha=0.2, ax=ax)
    nx.draw_networkx_nodes(graph, pos, node_color=node_values, node_size=node_sizes, ax=ax)
    top_labels = nodes.nlargest(20, "pagerank")
    labels = {str(row.domain): str(row.domain)
              for row in top_labels.itertuples(index=False)
              if str(row.domain) in pos}
    nx.draw_networkx_labels(graph, pos, labels=labels, font_size=7, ax=ax)
    ax.set_title("Louvain communities\n(node size is proportional to PageRank)")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(RESULTS / "louvain_network.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_community_sizes(nodes: pd.DataFrame) -> None:
    counts = nodes.groupby("community", dropna=False).size().sort_values().tail(20)
    fig, ax = plt.subplots(figsize=(10, 7))
    ax.barh([str(x) for x in counts.index], counts.values)
    ax.set_title("Largest Louvain communities")
    ax.set_xlabel("Number of domains")
    ax.set_ylabel("Community label")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(RESULTS / "louvain_community_sizes.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    centrality_path = RESULTS / "centralities.csv"
    edge_path = RESULTS / "connections.csv"
    if not centrality_path.exists() or not edge_path.exists():
        raise FileNotFoundError("Run run_pipeline.py first; result CSV files are missing.")

    nodes = pd.read_csv(centrality_path)
    edges = pd.read_csv(edge_path)
    nodes["domain"] = nodes["domain"].astype(str)
    if not edges.empty:
        edges["source"] = edges["source"].astype(str)
        edges["target"] = edges["target"].astype(str)
    for column in ["degree", "strength", "closeness", "betweenness", "eigenvector", "pagerank"]:
        nodes[column] = pd.to_numeric(nodes[column], errors="coerce").fillna(0.0)
    if "is_bridge" in edges.columns:
        edges["is_bridge"] = edges["is_bridge"].astype(str).str.lower().isin(["true", "1", "yes"])

    save_bar(nodes, "degree", "Top domains by Degree centrality", "degree_top20.png")
    save_bar(nodes, "closeness", "Top domains by Closeness centrality", "closeness_top20.png")
    save_bar(nodes, "betweenness", "Top domains by Betweenness centrality", "betweenness_top20.png")
    save_bar(nodes, "eigenvector", "Top domains by Eigenvector centrality", "eigenvector_top20.png")
    save_bar(nodes, "pagerank", "Top domains by PageRank", "pagerank_top20.png")

    graph = build_graph(edges, nodes)
    plot_bridges(graph)
    plot_communities(graph, nodes)
    plot_community_sizes(nodes)
    print(f"Wrote visualizations to {RESULTS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
