#!/usr/bin/env python3
"""Build a Thai Markdown report from the exported centrality results."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def table(df: pd.DataFrame, metric: str, n: int = 10) -> str:
    ranked = df.nlargest(n, metric)[["domain", metric]].copy()
    ranked.insert(0, "rank", range(1, len(ranked) + 1))
    ranked[metric] = ranked[metric].map(lambda x: f"{x:.8g}")
    header = f"| อันดับ | Domain | {metric} |\n|---:|---|---:|"
    rows = "\n".join(f"| {r['rank']} | {r['domain']} | {r[metric]} |" for _, r in ranked.iterrows())
    return header + "\n" + rows


def main() -> int:
    df = pd.read_csv(RESULTS / "centralities.csv")
    edges = pd.read_csv(RESULTS / "connections.csv")
    summary_path = RESULTS / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    preparation = summary.get("preparation", {}) if isinstance(summary, dict) else {}
    parameters = preparation.get("parameters", {}) if isinstance(preparation, dict) else {}
    statistics = preparation.get("statistics", {}) if isinstance(preparation, dict) else {}
    for col in ["degree", "closeness", "betweenness", "eigenvector", "pagerank"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    bridge_count = edges["is_bridge"].astype(str).str.lower().isin(["true", "1", "yes"]).sum()
    community_count = df["community"].nunique(dropna=True)

    sections = []
    for metric, image in [
        ("degree", "degree_top20.png"),
        ("closeness", "closeness_top20.png"),
        ("betweenness", "betweenness_top20.png"),
        ("eigenvector", "eigenvector_top20.png"),
        ("pagerank", "pagerank_top20.png"),
    ]:
        sections.append(
            f"## {metric.title()}\n\n{table(df, metric)}\n\n![{metric}]({image})\n"
        )

    report = f"""# HW2: Big Data Network Analysis — MemeTracker April 2009

## 1. Dataset และการสร้างกราฟ

ใช้ไฟล์ `quotes_2009-04.txt.gz` ของ SNAP MemeTracker โดยข้อมูลแต่ละเอกสารประกอบด้วย URL (`P`), เวลา (`T`), วลี (`Q`) และลิงก์ออก (`L`) จากนั้นรวม URL เป็นระดับโดเมนเพื่อให้การคำนวณด้วย Cypher ล้วนทำได้จริงบนเครื่องทั่วไป

- โหนด: `Site` หนึ่งโหนดต่อหนึ่งโดเมน
- ความสัมพันธ์มีทิศทาง: `LINKS_TO` พร้อม `weight` เท่ากับจำนวนลิงก์จากโดเมนต้นทางไปปลายทาง
- ความสัมพันธ์ไม่สนทิศทางสำหรับ shortest-path/community: `CONNECTED` โดยรวมค่าน้ำหนักสองทิศทาง
- จำนวนเอกสารที่อ่านสูงสุด: **{parameters.get('max_documents', 'ไม่ระบุ')}**
- จำนวนโดเมนที่ขอเลือก (`top-sites`): **{parameters.get('top_sites', 'ไม่ระบุ')}**
- Minimum edge weight: **{parameters.get('min_edge_weight', 'ไม่ระบุ')}**
- จำนวนเอกสารที่อ่านจริง: **{statistics.get('documents_seen', 'ไม่ระบุ')}**
- จำนวนโหนดที่วิเคราะห์หลังกรอง: **{summary.get('nodes', len(df))}**
- จำนวนความสัมพันธ์ `CONNECTED`: **{summary.get('undirected_edges', len(edges))}**

การลดขนาดกราฟใช้เอกสารช่วงต้น **{parameters.get('max_documents', 'ไม่ระบุ')}** รายการและเลือกโดเมนสูงสุด **{parameters.get('top_sites', 'ไม่ระบุ')}** โหนดตามค่าที่ระบุใน metadata ของผลลัพธ์ โหนดที่ไม่มี edge หลังการกรองยังคงถูกเก็บไว้เพื่อรักษาจำนวนโดเมนตาม `top-sites`

## 2. วิธีคำนวณ

ค่าทั้งหมดคำนวณใน Neo4j ด้วย Cypher และบันทึกเป็น property ของโหนด/ความสัมพันธ์ ส่วน Python ใช้เพียงสั่งรัน query, export CSV และสร้างภาพ

- Degree: จำนวนเพื่อนบ้านในกราฟ `CONNECTED`
- Closeness: normalized closeness แบบปรับสำหรับกราฟไม่เชื่อมทั้งหมด
- Betweenness: สัดส่วนของ all-shortest-paths ที่ผ่านโหนดนั้น และ normalize สำหรับกราฟไม่กำกับ
- Bridges: ความสัมพันธ์ที่ไม่มีเส้นทางอื่นเชื่อมปลายทั้งสองเมื่อไม่นับความสัมพันธ์นั้น
- Eigenvector: power iteration บน adjacency matrix แบบถ่วงน้ำหนัก
- PageRank: weighted directed PageRank, damping factor = 0.85 และจัดการ dangling nodes
- Louvain: local-moving modularity optimization ทำซ้ำจนไม่มีโหนดย้ายชุมชนหรือถึงจำนวนรอบสูงสุด

## 3. ผลลัพธ์ Centrality

{''.join(sections)}

## 4. Bridges

พบ bridge edges จำนวน **{bridge_count}** เส้น ความสัมพันธ์เหล่านี้เป็นจุดเชื่อมที่เมื่อเอาออกแล้วปลายทั้งสองจะไม่สามารถเชื่อมถึงกันผ่านเส้นทางอื่นในกราฟตัวอย่าง

![bridges](bridges_network.png)

## 5. Louvain Community Detection

พบชุมชนจำนวน **{community_count}** ชุมชน และ modularity หลังจบ local-moving phase เท่ากับ **{summary.get('modularity', 0):.6f}**

![louvain](louvain_network.png)

![community sizes](louvain_community_sizes.png)

## 6. ข้อจำกัด

ผลลัพธ์นี้เป็นกราฟระดับโดเมนและเป็น induced subgraph ที่สร้างจากตัวอย่างเอกสาร ไม่ใช่กราฟเอกสารทั้งเดือน การใช้ pure Cypher ทำให้ betweenness, closeness และ bridge detection มีต้นทุนสูงมาก จึงต้องจำกัดจำนวนโหนด นอกจากนี้ส่วน Louvain ที่ใช้เป็น local-moving phase โดยไม่มี multilevel graph coarsening จึงควรอธิบายเป็น Louvain phase 1 ในรายงาน

## 7. แหล่งข้อมูล

- SNAP MemeTracker: https://snap.stanford.edu/data/memetracker9.html
- Dataset file: https://snap.stanford.edu/data/bigdata/memetracker9/quotes_2009-04.txt.gz
"""
    (RESULTS / "report_th.md").write_text(report, encoding="utf-8")
    print(f"Wrote {RESULTS / 'report_th.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
