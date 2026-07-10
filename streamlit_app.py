#!/usr/bin/env python3
"""Interactive Streamlit dashboard for MemeTracker network-analysis results.

The app only visualizes CSV/JSON files exported by ``run_pipeline.py``.
All centrality and community values remain calculated by Cypher in Neo4j.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import networkx as nx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
CENTRALITY_METRICS = {
    "Degree": "degree",
    "Closeness": "closeness",
    "Betweenness": "betweenness",
    "Eigenvector": "eigenvector",
    "PageRank": "pagerank",
}
NUMERIC_COLUMNS = [
    "degree",
    "strength",
    "in_degree",
    "out_degree",
    "closeness",
    "betweenness",
    "eigenvector",
    "pagerank",
    "document_count",
    "in_link_mentions",
    "out_link_mentions",
]

st.set_page_config(
    page_title="MemeTracker Network Analysis",
    page_icon="🕸️",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner=False)
def load_results() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Load and normalize result files produced by the pipeline."""
    centralities_path = RESULTS / "centralities.csv"
    connections_path = RESULTS / "connections.csv"
    directed_path = RESULTS / "directed_links.csv"
    summary_path = RESULTS / "summary.json"

    missing = [
        path.name
        for path in (centralities_path, connections_path, directed_path, summary_path)
        if not path.exists()
    ]
    if missing:
        raise FileNotFoundError(", ".join(missing))

    nodes = pd.read_csv(centralities_path)
    edges = pd.read_csv(connections_path)
    directed = pd.read_csv(directed_path)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))

    required_node_columns = {"domain", *CENTRALITY_METRICS.values(), "community"}
    required_edge_columns = {"source", "target", "weight", "is_bridge"}
    missing_node_columns = required_node_columns - set(nodes.columns)
    missing_edge_columns = required_edge_columns - set(edges.columns)
    if missing_node_columns:
        raise ValueError(f"centralities.csv lacks columns: {sorted(missing_node_columns)}")
    if missing_edge_columns:
        raise ValueError(f"connections.csv lacks columns: {sorted(missing_edge_columns)}")

    for column in NUMERIC_COLUMNS:
        if column in nodes.columns:
            nodes[column] = pd.to_numeric(nodes[column], errors="coerce").fillna(0.0)
    for frame in (edges, directed):
        if "weight" in frame.columns:
            frame["weight"] = pd.to_numeric(frame["weight"], errors="coerce").fillna(0.0)

    edges["is_bridge"] = (
        edges["is_bridge"].astype(str).str.strip().str.lower().isin({"true", "1", "yes"})
    )
    nodes["community"] = nodes["community"].fillna("unknown").astype(str)
    return nodes, edges, directed, summary


@st.cache_data(show_spinner=False)
def dataframe_to_csv_bytes(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8-sig")


def safe_number(value: Any, digits: int = 4) -> str:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return "–"
    if math.isnan(numeric):
        return "–"
    return f"{numeric:,.{digits}f}"


def make_bar_chart(nodes: pd.DataFrame, metric: str, top_n: int) -> go.Figure:
    ranked = nodes.nlargest(top_n, metric).sort_values(metric)
    fig = px.bar(
        ranked,
        x=metric,
        y="domain",
        orientation="h",
        hover_data={"community": True, metric: ":.8g"},
        labels={metric: metric.title(), "domain": "Domain"},
        title=f"Top {min(top_n, len(ranked))} domains by {metric.title()}",
    )
    fig.update_layout(height=max(420, 28 * len(ranked) + 130), margin=dict(l=20, r=20, t=70, b=20))
    return fig


def make_correlation_heatmap(nodes: pd.DataFrame) -> go.Figure:
    columns = list(CENTRALITY_METRICS.values())
    corr = nodes[columns].corr(method="spearman")
    fig = go.Figure(
        data=go.Heatmap(
            z=corr.values,
            x=[label.title() for label in corr.columns],
            y=[label.title() for label in corr.index],
            zmin=-1,
            zmax=1,
            text=corr.round(3).values,
            texttemplate="%{text}",
            hovertemplate="%{y} vs %{x}<br>Spearman=%{z:.3f}<extra></extra>",
        )
    )
    fig.update_layout(title="Spearman correlation between centrality rankings", height=520)
    return fig


def normalize_node_sizes(values: list[float], minimum: float = 13, maximum: float = 46) -> list[float]:
    if not values:
        return []
    clean = [max(float(value), 0.0) for value in values]
    low, high = min(clean), max(clean)
    if math.isclose(low, high):
        return [(minimum + maximum) / 2] * len(clean)
    return [minimum + (math.sqrt(v) - math.sqrt(low)) / (math.sqrt(high) - math.sqrt(low)) * (maximum - minimum) for v in clean]


@st.cache_data(show_spinner=False)
def make_network_figure(
    nodes: pd.DataFrame,
    edges: pd.DataFrame,
    metric: str,
    minimum_weight: int,
    selected_community: str,
    label_count: int,
) -> tuple[go.Figure, int, int]:
    node_frame = nodes.copy()
    if selected_community != "ทั้งหมด":
        node_frame = node_frame[node_frame["community"] == selected_community]

    allowed_nodes = set(node_frame["domain"])
    edge_frame = edges[
        (edges["weight"] >= minimum_weight)
        & edges["source"].isin(allowed_nodes)
        & edges["target"].isin(allowed_nodes)
    ].copy()

    graph = nx.Graph()
    for row in node_frame.itertuples(index=False):
        graph.add_node(row.domain)
    for row in edge_frame.itertuples(index=False):
        graph.add_edge(row.source, row.target, weight=float(row.weight), is_bridge=bool(row.is_bridge))

    fig = go.Figure()
    if graph.number_of_nodes() == 0:
        fig.update_layout(title="No nodes match the current filters")
        return fig, 0, 0

    position = nx.spring_layout(graph, seed=42, weight="weight", iterations=100)
    normal_x: list[float | None] = []
    normal_y: list[float | None] = []
    bridge_x: list[float | None] = []
    bridge_y: list[float | None] = []

    for source, target, data in graph.edges(data=True):
        x0, y0 = position[source]
        x1, y1 = position[target]
        target_x = bridge_x if data.get("is_bridge") else normal_x
        target_y = bridge_y if data.get("is_bridge") else normal_y
        target_x.extend([x0, x1, None])
        target_y.extend([y0, y1, None])

    if normal_x:
        fig.add_trace(
            go.Scatter(
                x=normal_x,
                y=normal_y,
                mode="lines",
                line=dict(width=0.8),
                hoverinfo="skip",
                name="Connection",
            )
        )
    if bridge_x:
        fig.add_trace(
            go.Scatter(
                x=bridge_x,
                y=bridge_y,
                mode="lines",
                line=dict(width=3, dash="dash"),
                hoverinfo="skip",
                name="Bridge",
            )
        )

    metric_map = node_frame.set_index("domain")[metric].to_dict()
    community_map = node_frame.set_index("domain")["community"].to_dict()
    degree_map = dict(graph.degree())
    sorted_communities = sorted(set(community_map.values()))
    community_code = {community: index for index, community in enumerate(sorted_communities)}
    ranked_labels = set(node_frame.nlargest(min(label_count, len(node_frame)), metric)["domain"])

    ordered_nodes = list(graph.nodes())
    node_x = [position[node][0] for node in ordered_nodes]
    node_y = [position[node][1] for node in ordered_nodes]
    values = [float(metric_map.get(node, 0.0)) for node in ordered_nodes]
    sizes = normalize_node_sizes(values)
    colors = [community_code.get(community_map.get(node, "unknown"), -1) for node in ordered_nodes]
    labels = [node if node in ranked_labels else "" for node in ordered_nodes]
    hover = [
        (
            f"<b>{node}</b><br>"
            f"{metric.title()}: {metric_map.get(node, 0.0):.8g}<br>"
            f"Degree in filtered graph: {degree_map.get(node, 0)}<br>"
            f"Community: {community_map.get(node, 'unknown')}"
        )
        for node in ordered_nodes
    ]

    fig.add_trace(
        go.Scatter(
            x=node_x,
            y=node_y,
            mode="markers+text",
            text=labels,
            textposition="top center",
            hovertext=hover,
            hoverinfo="text",
            marker=dict(
                size=sizes,
                color=colors,
                showscale=len(sorted_communities) > 1,
                colorbar=dict(title="Community"),
                line=dict(width=0.7),
            ),
            name="Domains",
        )
    )
    fig.update_layout(
        title=f"Domain network — node size by {metric.title()}",
        height=760,
        showlegend=True,
        hovermode="closest",
        margin=dict(l=10, r=10, t=60, b=10),
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
    )
    return fig, graph.number_of_nodes(), graph.number_of_edges()


def show_missing_results(error: Exception) -> None:
    st.title("🕸️ MemeTracker Network Analysis")
    st.error("ยังไม่พบไฟล์ผลลัพธ์ที่ Streamlit ต้องใช้")
    st.write(f"รายละเอียด: `{error}`")
    st.markdown("รันคำสั่งต่อไปนี้ใน VS Code Terminal จากโฟลเดอร์โปรเจกต์:")
    st.code(
        "python prepare_memetracker.py --max-documents 50000 --top-sites 40 --min-edge-weight 1\n"
        "python run_pipeline.py\n"
        "python -m streamlit run streamlit_app.py",
        language="powershell",
    )
    st.info("Neo4j container ต้องเปิดอยู่ก่อนด้วยคำสั่ง `docker compose up -d`")


try:
    nodes_df, edges_df, directed_df, summary_data = load_results()
except (FileNotFoundError, ValueError, json.JSONDecodeError, pd.errors.ParserError) as exc:
    show_missing_results(exc)
    st.stop()

preparation = summary_data.get("preparation", {}) if isinstance(summary_data, dict) else {}
node_count = int(summary_data.get("nodes", len(nodes_df)))
edge_count = int(summary_data.get("undirected_edges", len(edges_df)))
bridge_count = int(edges_df["is_bridge"].sum())
community_count = int(nodes_df["community"].nunique())
modularity = summary_data.get("modularity", 0.0)

st.title("🕸️ MemeTracker Big Data Network Analysis")
st.caption(
    "Interactive dashboard for SNAP MemeTracker April 2009. "
    "Centrality and Louvain values are calculated in Neo4j with Cypher; Streamlit only presents the exported results."
)

with st.sidebar:
    st.header("ตัวกรอง")
    metric_label = st.selectbox("Centrality สำหรับจัดอันดับ/ขนาดโหนด", list(CENTRALITY_METRICS))
    selected_metric = CENTRALITY_METRICS[metric_label]
    top_n = st.slider("จำนวนอันดับที่แสดง", min_value=1, max_value=max(1, node_count), value=min(15, max(1, node_count)))
    maximum_weight = max(1, int(edges_df["weight"].max())) if not edges_df.empty else 1
    minimum_weight = st.slider("น้ำหนัก edge ขั้นต่ำใน Network", 1, maximum_weight, 1)
    communities = ["ทั้งหมด", *sorted(nodes_df["community"].unique().tolist())]
    selected_community = st.selectbox("Community", communities)
    label_count = st.slider("จำนวน label บน Network", 0, node_count, min(15, node_count))
    if st.button("โหลดผลลัพธ์ใหม่", width="stretch"):
        st.cache_data.clear()
        st.rerun()

st.subheader("ภาพรวม")
metric_columns = st.columns(6)
metric_columns[0].metric("Nodes", f"{node_count:,}", border=True)
metric_columns[1].metric("Undirected edges", f"{edge_count:,}", border=True)
metric_columns[2].metric("Directed edges", f"{len(directed_df):,}", border=True)
metric_columns[3].metric("Bridges", f"{bridge_count:,}", border=True)
metric_columns[4].metric("Communities", f"{community_count:,}", border=True)
metric_columns[5].metric("Modularity", safe_number(modularity, 4), border=True)

requested_sites = preparation.get("parameters", {}).get("top_sites") if isinstance(preparation, dict) else None
max_documents = preparation.get("parameters", {}).get("max_documents") if isinstance(preparation, dict) else None
min_edge = preparation.get("parameters", {}).get("min_edge_weight") if isinstance(preparation, dict) else None
if requested_sites or max_documents:
    st.info(
        f"ชุดผลนี้เตรียมจากเอกสารสูงสุด **{int(max_documents or 0):,}** รายการ, "
        f"ขอเลือกโดเมนสูงสุด **{int(requested_sites or node_count):,}** โหนด, "
        f"และกำหนด minimum edge weight = **{int(min_edge or 1)}**. "
        f"จำนวนโหนดหลังกรองจริงคือ **{node_count:,}**."
    )
else:
    st.info(
        f"ผลลัพธ์ปัจจุบันมี {node_count:,} โหนด. สำหรับชุดงานที่กำหนด ให้สร้างผลด้วย "
        "`--max-documents 50000 --top-sites 40 --min-edge-weight 1`."
    )

overview_tab, centrality_tab, network_tab, community_tab, bridge_tab, files_tab = st.tabs(
    ["Overview", "Centralities", "Network", "Louvain", "Bridges", "Files & Report"]
)

with overview_tab:
    left, right = st.columns([1.55, 1])
    with left:
        st.plotly_chart(make_bar_chart(nodes_df, selected_metric, top_n), width="stretch")
    with right:
        st.markdown(f"### Top domains by {metric_label}")
        leaderboard_columns = ["domain", selected_metric, "community"]
        leaderboard = nodes_df.nlargest(top_n, selected_metric)[leaderboard_columns].reset_index(drop=True)
        leaderboard.index = leaderboard.index + 1
        st.dataframe(leaderboard, width="stretch", height=520)

    if all(column in nodes_df.columns for column in ["degree", "pagerank", "betweenness"]):
        scatter = px.scatter(
            nodes_df,
            x="degree",
            y="pagerank",
            size="betweenness",
            color="community",
            hover_name="domain",
            title="Degree vs PageRank (bubble size = Betweenness)",
            labels={"degree": "Degree", "pagerank": "PageRank", "community": "Community"},
        )
        scatter.update_layout(height=560)
        st.plotly_chart(scatter, width="stretch")

with centrality_tab:
    chart_col, corr_col = st.columns([1.35, 1])
    with chart_col:
        st.plotly_chart(make_bar_chart(nodes_df, selected_metric, top_n), width="stretch", key="centrality_bar")
    with corr_col:
        st.plotly_chart(make_correlation_heatmap(nodes_df), width="stretch")

    display_columns = [
        column
        for column in [
            "domain",
            "degree",
            "strength",
            "in_degree",
            "out_degree",
            "closeness",
            "betweenness",
            "eigenvector",
            "pagerank",
            "community",
            "document_count",
            "in_link_mentions",
            "out_link_mentions",
        ]
        if column in nodes_df.columns
    ]
    st.markdown("### Centrality results")
    st.dataframe(
        nodes_df.sort_values(selected_metric, ascending=False)[display_columns],
        width="stretch",
        height=650,
        hide_index=True,
    )

with network_tab:
    network_figure, filtered_nodes, filtered_edges = make_network_figure(
        nodes_df,
        edges_df,
        selected_metric,
        minimum_weight,
        selected_community,
        label_count,
    )
    st.caption(
        f"Network filter: {filtered_nodes:,} nodes, {filtered_edges:,} edges, "
        f"weight ≥ {minimum_weight}, community = {selected_community}."
    )
    st.plotly_chart(network_figure, width="stretch", config={"scrollZoom": True})

with community_tab:
    community_sizes = (
        nodes_df.groupby("community", as_index=False)
        .agg(nodes=("domain", "count"), total_pagerank=("pagerank", "sum"), mean_degree=("degree", "mean"))
        .sort_values("nodes", ascending=False)
    )
    community_chart = px.bar(
        community_sizes.sort_values("nodes"),
        x="nodes",
        y="community",
        orientation="h",
        hover_data={"total_pagerank": ":.6f", "mean_degree": ":.3f"},
        title="Louvain community sizes",
        labels={"nodes": "Number of domains", "community": "Community"},
    )
    community_chart.update_layout(height=max(420, 34 * len(community_sizes) + 120))
    st.plotly_chart(community_chart, width="stretch")
    st.dataframe(community_sizes, width="stretch", hide_index=True)

    st.markdown("### Members by community")
    community_detail = nodes_df.sort_values(["community", "pagerank"], ascending=[True, False])[
        ["community", "domain", "pagerank", "degree", "betweenness"]
    ]
    st.dataframe(community_detail, width="stretch", height=560, hide_index=True)

with bridge_tab:
    bridges = edges_df[edges_df["is_bridge"]].sort_values("weight", ascending=False)
    if bridges.empty:
        st.success("ไม่พบ bridge edge ในกราฟชุดนี้")
    else:
        st.metric("จำนวน bridge edges", len(bridges), border=True)
        st.dataframe(bridges, width="stretch", hide_index=True)

    bridge_image = RESULTS / "bridges_network.png"
    if bridge_image.exists():
        st.image(str(bridge_image), caption="Bridge network exported by visualize_results.py", width="stretch")

with files_tab:
    st.markdown("### ดาวน์โหลดผลลัพธ์")
    download_columns = st.columns(3)
    download_columns[0].download_button(
        "ดาวน์โหลด centralities.csv",
        dataframe_to_csv_bytes(nodes_df),
        file_name="centralities.csv",
        mime="text/csv",
        width="stretch",
        on_click="ignore",
    )
    download_columns[1].download_button(
        "ดาวน์โหลด connections.csv",
        dataframe_to_csv_bytes(edges_df),
        file_name="connections.csv",
        mime="text/csv",
        width="stretch",
        on_click="ignore",
    )
    download_columns[2].download_button(
        "ดาวน์โหลด directed_links.csv",
        dataframe_to_csv_bytes(directed_df),
        file_name="directed_links.csv",
        mime="text/csv",
        width="stretch",
        on_click="ignore",
    )

    report_path = RESULTS / "report_th.md"
    if report_path.exists():
        report_text = report_path.read_text(encoding="utf-8")
        st.download_button(
            "ดาวน์โหลด report_th.md",
            report_text,
            file_name="report_th.md",
            mime="text/markdown",
            on_click="ignore",
        )
        st.divider()
        st.markdown("### Report preview")
        st.markdown(report_text)
    else:
        st.warning("ไม่พบ report_th.md ให้รัน `python build_report.py` หรือ `python run_pipeline.py` อีกครั้ง")
