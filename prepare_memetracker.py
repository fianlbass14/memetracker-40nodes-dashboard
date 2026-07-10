#!/usr/bin/env python3
"""Stream a SNAP MemeTracker file and build a manageable domain-level graph.

The source file format is one field per line:
  P <document URL>
  T <timestamp>
  Q <quote/phrase>
  L <outbound hyperlink>

The program intentionally aggregates URLs to domains and keeps only the top-N
most active domains. Pure-Cypher shortest-path algorithms are too expensive on
all April 2009 documents, so this produces a reproducible induced subgraph.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import sys
import urllib.request
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, TextIO
from urllib.parse import urlsplit

DEFAULT_URL = "https://snap.stanford.edu/data/bigdata/memetracker9/quotes_2009-04.txt.gz"


def canonical_domain(url: str) -> str | None:
    url = url.strip()
    if not url:
        return None
    try:
        parsed = urlsplit(url if "://" in url else "http://" + url)
    except ValueError:
        return None
    host = (parsed.hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host or None


@contextmanager
def open_text_source(source: str) -> Iterator[TextIO]:
    """Open a local plain/gzip file or stream a remote gzip/plain file."""
    if source.startswith(("http://", "https://")):
        req = urllib.request.Request(
            source,
            headers={"User-Agent": "Mozilla/5.0 MemeTracker-HW2/1.0"},
        )
        response = urllib.request.urlopen(req, timeout=120)
        try:
            if source.endswith(".gz") or response.headers.get("Content-Type", "").endswith("gzip"):
                binary = gzip.GzipFile(fileobj=response)
            else:
                binary = response
            text = io.TextIOWrapper(binary, encoding="utf-8", errors="replace", newline="")
            try:
                yield text
            finally:
                text.detach()
        finally:
            response.close()
        return

    path = Path(source)
    if not path.exists():
        raise FileNotFoundError(f"Input not found: {path}")
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8", errors="replace", newline="") as f:
            yield f
    else:
        with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
            yield f


def iter_documents(lines: TextIO) -> Iterator[tuple[str, list[str]]]:
    current_url: str | None = None
    links: list[str] = []

    def emit() -> tuple[str, list[str]] | None:
        if current_url is None:
            return None
        return current_url, links.copy()

    for raw in lines:
        line = raw.rstrip("\r\n")
        if not line:
            doc = emit()
            if doc:
                yield doc
            current_url = None
            links = []
            continue

        if "\t" in line:
            tag, value = line.split("\t", 1)
        elif len(line) >= 2 and line[1] == " ":
            tag, value = line[0], line[2:]
        else:
            continue

        if tag == "P":
            if current_url is not None:
                doc = emit()
                if doc:
                    yield doc
                links = []
            current_url = value.strip()
        elif tag == "L" and current_url is not None:
            links.append(value.strip())

    doc = emit()
    if doc:
        yield doc


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_graph(source: str, output_dir: Path, max_documents: int, top_sites: int,
                min_edge_weight: int, include_self_links: bool) -> dict[str, int]:
    doc_count: Counter[str] = Counter()
    directed: Counter[tuple[str, str]] = Counter()
    documents_seen = 0
    links_seen = 0

    with open_text_source(source) as stream:
        for document_url, link_urls in iter_documents(stream):
            src = canonical_domain(document_url)
            if not src:
                continue
            documents_seen += 1
            doc_count[src] += 1
            for link_url in link_urls:
                dst = canonical_domain(link_url)
                if not dst:
                    continue
                if not include_self_links and src == dst:
                    continue
                directed[(src, dst)] += 1
                links_seen += 1
            if max_documents > 0 and documents_seen >= max_documents:
                break
            if documents_seen and documents_seen % 50_000 == 0:
                print(f"Processed {documents_seen:,} documents...", file=sys.stderr)

    activity: Counter[str] = Counter()
    for (src, dst), weight in directed.items():
        activity[src] += weight
        activity[dst] += weight
    for domain, count in doc_count.items():
        activity[domain] += count

    selected = {domain for domain, _ in activity.most_common(top_sites)}
    filtered_directed = Counter({
        pair: weight
        for pair, weight in directed.items()
        if pair[0] in selected and pair[1] in selected and weight >= min_edge_weight
    })

    # Retain all selected top-N domains, including isolates, so --top-sites 40
    # produces 40 Site nodes whenever at least 40 active domains are available.
    # Centrality queries already handle disconnected nodes explicitly.

    incoming: Counter[str] = Counter()
    outgoing: Counter[str] = Counter()
    for (src, dst), weight in filtered_directed.items():
        outgoing[src] += weight
        incoming[dst] += weight

    undirected: Counter[tuple[str, str]] = Counter()
    for (src, dst), weight in filtered_directed.items():
        a, b = sorted((src, dst))
        undirected[(a, b)] += weight

    site_rows = [
        {
            "domain": domain,
            "document_count": doc_count[domain],
            "in_link_mentions": incoming[domain],
            "out_link_mentions": outgoing[domain],
        }
        for domain in sorted(selected)
    ]
    link_rows = [
        {"source": src, "target": dst, "weight": weight}
        for (src, dst), weight in sorted(filtered_directed.items())
    ]
    connection_rows = [
        {"source": src, "target": dst, "weight": weight}
        for (src, dst), weight in sorted(undirected.items())
    ]

    write_csv(output_dir / "sites.csv",
              ["domain", "document_count", "in_link_mentions", "out_link_mentions"], site_rows)
    write_csv(output_dir / "links.csv", ["source", "target", "weight"], link_rows)
    write_csv(output_dir / "connections.csv", ["source", "target", "weight"], connection_rows)

    return {
        "documents_seen": documents_seen,
        "raw_links_seen": links_seen,
        "selected_sites": len(site_rows),
        "directed_edges": len(link_rows),
        "undirected_edges": len(connection_rows),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=DEFAULT_URL,
                        help="Local .txt/.gz path or URL (default: April 2009 SNAP file)")
    parser.add_argument("--output-dir", type=Path, default=Path("data/neo4j_import"))
    parser.add_argument("--max-documents", type=int, default=250_000,
                        help="Stop after this many valid documents; 0 means all")
    parser.add_argument("--top-sites", type=int, default=100,
                        help="Keep the top N domains by document/link activity")
    parser.add_argument("--min-edge-weight", type=int, default=2,
                        help="Discard directed domain edges below this frequency")
    parser.add_argument("--include-self-links", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        stats = build_graph(
            source=args.source,
            output_dir=args.output_dir,
            max_documents=args.max_documents,
            top_sites=args.top_sites,
            min_edge_weight=args.min_edge_weight,
            include_self_links=args.include_self_links,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    metadata = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": args.source,
        "parameters": {
            "max_documents": args.max_documents,
            "top_sites": args.top_sites,
            "min_edge_weight": args.min_edge_weight,
            "include_self_links": args.include_self_links,
        },
        "statistics": stats,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "preparation_summary.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("Prepared Neo4j import CSVs")
    for key, value in stats.items():
        print(f"  {key}: {value:,}")
    print(f"  metadata: {args.output_dir / 'preparation_summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
