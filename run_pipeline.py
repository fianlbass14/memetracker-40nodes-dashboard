#!/usr/bin/env python3
"""Run all centrality/community calculations as Cypher queries in Neo4j.

Python only orchestrates query execution and exports results; every requested
score is calculated and stored by Cypher.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parent
CYPHER_DIR = ROOT / "cypher"
RESULTS_DIR = ROOT / "results"
PREPARATION_SUMMARY = ROOT / "data" / "neo4j_import" / "preparation_summary.json"


def strip_comments(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))


def load_statements(filename: str) -> list[str]:
    text = strip_comments((CYPHER_DIR / filename).read_text(encoding="utf-8"))
    return [part.strip() for part in text.split(";") if part.strip()]


def run_file(session, filename: str, return_last: bool = False) -> list[dict[str, Any]]:
    last_rows: list[dict[str, Any]] = []
    for statement in load_statements(filename):
        result = session.run(statement)
        if return_last:
            last_rows = [record.data() for record in result]
        else:
            result.consume()
    return last_rows


def write_rows(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uri", default=os.getenv("NEO4J_URI", "bolt://localhost:7687"))
    parser.add_argument("--user", default=os.getenv("NEO4J_USER", "neo4j"))
    parser.add_argument("--password", default=os.getenv("NEO4J_PASSWORD", "ChangeMe12345"))
    parser.add_argument("--database", default=os.getenv("NEO4J_DATABASE", "neo4j"))
    parser.add_argument("--no-reset", action="store_true", help="Keep the existing database")
    parser.add_argument("--skip-import", action="store_true")
    parser.add_argument("--eigen-iterations", type=int, default=50)
    parser.add_argument("--pagerank-iterations", type=int, default=50)
    parser.add_argument("--louvain-iterations", type=int, default=30)
    parser.add_argument("--tolerance", type=float, default=1e-9)
    parser.add_argument("--skip-betweenness", action="store_true",
                        help="Useful for quick tests; final homework should not skip it")
    parser.add_argument("--skip-visuals", action="store_true")
    return parser.parse_args()


def scalar(rows: list[dict[str, Any]], key: str, default: float = 0.0) -> float:
    if not rows or rows[0].get(key) is None:
        return default
    return float(rows[0][key])


def main() -> int:
    args = parse_args()
    RESULTS_DIR.mkdir(exist_ok=True)
    summary: dict[str, Any] = {}
    if PREPARATION_SUMMARY.exists():
        try:
            summary["preparation"] = json.loads(PREPARATION_SUMMARY.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            print(f"WARNING: Could not read preparation metadata: {exc}", file=sys.stderr)

    driver = GraphDatabase.driver(args.uri, auth=(args.user, args.password))
    try:
        driver.verify_connectivity()
        with driver.session(database=args.database) as session:
            if not args.no_reset and not args.skip_import:
                print("[1/9] Reset database")
                run_file(session, "00_reset.cypher")
            if not args.skip_import:
                print("[2/9] Import CSV graph")
                run_file(session, "01_schema_import.cypher")

            counts = session.run(
                "MATCH (s:Site) WITH count(s) AS nodes "
                "OPTIONAL MATCH ()-[r:CONNECTED]->() RETURN nodes, count(r) AS edges"
            ).single()
            summary["nodes"] = counts["nodes"] if counts else 0
            summary["undirected_edges"] = counts["edges"] if counts else 0
            if summary["nodes"] == 0:
                raise RuntimeError("No :Site nodes found. Run prepare_memetracker.py and import first.")

            print("[3/9] Degree centrality")
            run_file(session, "02_degree.cypher")

            print("[4/9] Closeness centrality")
            run_file(session, "03_closeness.cypher")

            if not args.skip_betweenness:
                print("[5/9] Betweenness centrality (this is the slowest exact query)")
                run_file(session, "04_betweenness.cypher")
            else:
                session.run("MATCH (s:Site) SET s.betweenness = 0.0").consume()

            print("[6/9] Bridge detection")
            run_file(session, "05_bridges.cypher")

            print("[7/9] Eigenvector centrality")
            run_file(session, "06_eigenvector_init.cypher")
            eigen_delta = None
            for iteration in range(1, args.eigen_iterations + 1):
                rows = run_file(session, "07_eigenvector_step.cypher", return_last=True)
                eigen_delta = scalar(rows, "max_delta")
                print(f"  iteration {iteration:02d}: max_delta={eigen_delta:.3e}")
                if eigen_delta < args.tolerance:
                    break
            summary["eigenvector_iterations"] = iteration
            summary["eigenvector_delta"] = eigen_delta

            print("[8/9] PageRank")
            run_file(session, "08_pagerank_init.cypher")
            pagerank_delta = None
            for iteration in range(1, args.pagerank_iterations + 1):
                rows = run_file(session, "09_pagerank_step.cypher", return_last=True)
                pagerank_delta = scalar(rows, "max_delta")
                print(f"  iteration {iteration:02d}: max_delta={pagerank_delta:.3e}")
                if pagerank_delta < args.tolerance:
                    break
            summary["pagerank_iterations"] = iteration
            summary["pagerank_delta"] = pagerank_delta

            print("[9/9] Louvain local-moving phase")
            run_file(session, "10_louvain_init.cypher")
            moved = None
            for iteration in range(1, args.louvain_iterations + 1):
                rows = run_file(session, "11_louvain_step.cypher", return_last=True)
                moved = int(scalar(rows, "moved"))
                print(f"  sweep {iteration:02d}: moved={moved}")
                if moved == 0:
                    break
            summary["louvain_sweeps"] = iteration
            summary["last_moved"] = moved
            modularity_rows = run_file(session, "12_louvain_modularity.cypher", return_last=True)
            summary["modularity"] = scalar(modularity_rows, "modularity")

            node_rows = [record.data() for record in session.run(load_statements("13_results.cypher")[0])]
            edge_rows = [record.data() for record in session.run(
                "MATCH (a:Site)-[r:CONNECTED]->(b:Site) "
                "RETURN a.domain AS source, b.domain AS target, r.weight AS weight, "
                "r.is_bridge AS is_bridge ORDER BY source, target"
            )]
            directed_rows = [record.data() for record in session.run(
                "MATCH (a:Site)-[r:LINKS_TO]->(b:Site) "
                "RETURN a.domain AS source, b.domain AS target, r.weight AS weight "
                "ORDER BY source, target"
            )]

        write_rows(RESULTS_DIR / "centralities.csv", node_rows)
        write_rows(RESULTS_DIR / "connections.csv", edge_rows,
                   ["source", "target", "weight", "is_bridge"])
        write_rows(RESULTS_DIR / "directed_links.csv", directed_rows,
                   ["source", "target", "weight"])
        (RESULTS_DIR / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        if not args.skip_visuals:
            subprocess.run([sys.executable, str(ROOT / "visualize_results.py")], check=True)
            subprocess.run([sys.executable, str(ROOT / "build_report.py")], check=True)

        print(f"Done. Results are in: {RESULTS_DIR}")
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        driver.close()


if __name__ == "__main__":
    raise SystemExit(main())
