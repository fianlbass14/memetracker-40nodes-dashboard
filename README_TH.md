# HW2 Big Data Network Analysis — SNAP MemeTracker April 2009

โปรเจกต์นี้ใช้ dataset:

`https://snap.stanford.edu/data/bigdata/memetracker9/quotes_2009-04.txt.gz`

และคำนวณด้วย **Cypher** ตามหัวข้อในโจทย์:

- Betweenness
- Bridges
- Closeness
- Degree
- Eigenvector
- PageRank
- Louvain community detection

Python ในโปรเจกต์ทำหน้าที่เพียง 3 อย่าง: แปลงไฟล์ดิบเป็น CSV, สั่งรัน Cypher ทีละ iteration และสร้างภาพจากค่าที่ Cypher บันทึกไว้ใน Neo4j ไม่มีการใช้ NetworkX/GDS/APOC เพื่อคำนวณ centrality


## วิธีรันชุดงาน 40 โหนดและเปิด Streamlit (แนะนำ)

เปิดโปรเจกต์ใน VS Code, เปิด Docker Desktop และรันใน Terminal:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
docker compose up -d
python prepare_memetracker.py --max-documents 50000 --top-sites 40 --min-edge-weight 1
python run_pipeline.py
python -m streamlit run streamlit_app.py
```

Streamlit จะเปิดที่ `http://localhost:8501` และอ่านผลจาก `results/` โดยตรง Dashboard มี Overview, centrality rankings, interactive network, Louvain communities, bridges, ตารางข้อมูล และปุ่มดาวน์โหลด CSV/รายงาน

หรือรันรวดเดียวบน Windows PowerShell:

```powershell
.\run_40_nodes_and_dashboard.ps1
```

> `--top-sites 40` จะคงโดเมนที่ active สูงสุด 40 โหนดไว้ รวมถึงโหนดที่เป็น isolate หลังกรอง edge ดังนั้นเมื่อข้อมูลมีอย่างน้อย 40 โดเมน ผลใน Neo4j จะมี 40 โหนด

## 1. แบบจำลองกราฟ

ไฟล์ MemeTracker มีข้อมูลระดับเอกสาร โดย `P` คือ URL ของเอกสาร และ `L` คือลิงก์ออกจากเอกสารนั้น โปรเจกต์รวม URL เป็นระดับโดเมนเพื่อทำให้ exact shortest-path queries ด้วย Cypher ล้วนสามารถรันได้บนเครื่องทั่วไป

- `(:Site {domain})` = โดเมน
- `(:Site)-[:LINKS_TO {weight}]->(:Site)` = จำนวนลิงก์แบบมีทิศทาง
- `(:Site)-[:CONNECTED {weight}]->(:Site)` = ความสัมพันธ์แบบไม่สนทิศทางสำหรับ Degree, Closeness, Betweenness, Eigenvector, Bridges และ Louvain

ค่า default อ่าน 250,000 เอกสารแรก เลือก 100 โดเมนที่ active สูงสุด และตัด directed edge ที่เกิดน้อยกว่า 2 ครั้ง สามารถแก้ผ่าน command-line options ได้

> เหตุผลที่ต้อง sample: Betweenness, Closeness และ Bridge detection แบบ exact ด้วย pure Cypher มีต้นทุนสูงมาก ไม่เหมาะกับกราฟเอกสารทั้งเดือน

## 2. โครงสร้างไฟล์

```text
memetracker_hw2/
├── prepare_memetracker.py       # download/parse/aggregate dataset
├── run_pipeline.py              # สั่งรัน Cypher และ export ผล
├── visualize_results.py         # สร้าง PNG จากผลที่คำนวณใน Neo4j
├── build_report.py              # สร้างรายงานภาษาไทยอัตโนมัติ
├── streamlit_app.py             # Dashboard สำหรับผลลัพธ์จาก Neo4j
├── run_40_nodes_and_dashboard.ps1
├── run_40_nodes_and_dashboard.sh
├── docker-compose.yml
├── requirements.txt
├── cypher/
│   ├── 01_schema_import.cypher
│   ├── 02_degree.cypher
│   ├── 03_closeness.cypher
│   ├── 04_betweenness.cypher
│   ├── 05_bridges.cypher
│   ├── 06_eigenvector_init.cypher
│   ├── 07_eigenvector_step.cypher
│   ├── 08_pagerank_init.cypher
│   ├── 09_pagerank_step.cypher
│   ├── 10_louvain_init.cypher
│   ├── 11_louvain_step.cypher
│   └── 12_louvain_modularity.cypher
└── results/                     # CSV, PNG และ report_th.md
```

## 3. วิธีรัน

### 3.1 เตรียม Python

```bash
cd memetracker_hw2
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
```

macOS/Linux:

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

### 3.2 เปิด Neo4j

ต้องติดตั้ง Docker Desktop ก่อน แล้วรัน:

```bash
docker compose up -d
```

Neo4j Browser: `http://localhost:7474`

- Username: `neo4j`
- Password: `ChangeMe12345`

### 3.3 เตรียม dataset

ดาวน์โหลดและ stream จาก URL โดยตรง:

```bash
python prepare_memetracker.py
```

คำสั่งที่แนะนำสำหรับทดลองเร็ว:

```bash
python prepare_memetracker.py \
  --max-documents 50000 \
  --top-sites 50 \
  --min-edge-weight 1
```

คำสั่งที่แนะนำสำหรับส่งงาน:

```bash
python prepare_memetracker.py \
  --max-documents 250000 \
  --top-sites 100 \
  --min-edge-weight 2
```

หากดาวน์โหลดจาก SNAP ผ่าน script ไม่ได้ ให้ดาวน์โหลดไฟล์ด้วย browser แล้วใช้ local path:

```bash
python prepare_memetracker.py \
  --source /path/to/quotes_2009-04.txt.gz \
  --max-documents 250000 \
  --top-sites 100 \
  --min-edge-weight 2
```

ไฟล์ที่ได้จะอยู่ใน `data/neo4j_import/` ซึ่งถูก mount เข้า Neo4j container อัตโนมัติ

### 3.4 คำนวณทุกค่าและสร้างภาพ

```bash
python run_pipeline.py
```

ถ้า exact betweenness ใช้เวลานาน ให้ลด `--top-sites` ในขั้นเตรียมข้อมูล ไม่ควรใช้ `--skip-betweenness` สำหรับงานฉบับส่ง

ผลลัพธ์:

```text
results/
├── centralities.csv
├── connections.csv
├── directed_links.csv
├── summary.json
├── degree_top20.png
├── closeness_top20.png
├── betweenness_top20.png
├── eigenvector_top20.png
├── pagerank_top20.png
├── bridges_network.png
├── louvain_network.png
├── louvain_community_sizes.png
└── report_th.md
```

## 4. ความหมายของ Query

### Degree

นับจำนวน `CONNECTED` ของแต่ละโดเมน และเก็บ weighted degree เป็น `strength`

### Closeness

ใช้ `shortestPath()` ระหว่างทุกคู่ และใช้สูตร normalized closeness ที่ปรับกรณีกราฟไม่เชื่อมทั้งหมด:

```text
(reachable / totalDistance) × (reachable / (N - 1))
```

### Betweenness

ใช้ `allShortestPaths()` ระหว่างคู่โหนดแบบไม่ซ้ำ นับสัดส่วน shortest paths ที่มีโหนดตัวกลางนั้น แล้ว normalize ด้วย:

```text
2 × raw / ((N - 1)(N - 2))
```

### Bridges

ความสัมพันธ์ `CONNECTED` เป็น bridge เมื่อไม่มีเส้นทางอื่นจากปลายหนึ่งไปอีกปลายหนึ่งที่ไม่ใช้ความสัมพันธ์เส้นนั้น

### Eigenvector

ใช้ weighted power iteration และ normalize เวกเตอร์ด้วย L2 norm ในทุก iteration

### PageRank

ใช้ directed weighted `LINKS_TO`, damping factor `0.85`, กระจาย dangling mass เท่ากันทุกโหนด และ normalize ผลรวมเป็น 1

### Louvain

ไฟล์ `11_louvain_step.cypher` ใช้ local-moving modularity gain และทำ synchronous sweeps จนไม่มีการย้ายชุมชนหรือครบจำนวนรอบสูงสุด

ข้อควรเขียนในรายงาน: implementation นี้คือ **Louvain phase 1 (local-moving phase)** และไม่ได้ทำ multilevel graph coarsening เพราะข้อกำหนด pure Cypher

## 5. Query สำหรับแสดงผลใน Neo4j Browser

Top PageRank:

```cypher
MATCH (s:Site)
RETURN s.domain, s.pagerank
ORDER BY s.pagerank DESC
LIMIT 20;
```

แสดง bridges:

```cypher
MATCH p = (a:Site)-[r:CONNECTED]->(b:Site)
WHERE r.is_bridge = true
RETURN p;
```

แสดง community พร้อม PageRank:

```cypher
MATCH p = (a:Site)-[:CONNECTED]-(b:Site)
WHERE a.pagerank IS NOT NULL
RETURN p
LIMIT 500;
```

จากนั้นตั้ง caption เป็น `domain`, node size ตาม `pagerank` และแยกสีตาม `community` ใน Neo4j Browser/Bloom ได้

## 6. การทดสอบ parser แบบไม่ต้องดาวน์โหลดไฟล์ใหญ่

```bash
python prepare_memetracker.py \
  --source sample/sample_quotes.txt \
  --output-dir data/neo4j_import \
  --max-documents 0 \
  --top-sites 10 \
  --min-edge-weight 1
```

คำสั่งนี้มีไว้ทดสอบระบบเท่านั้น ไม่ใช่ผลสำหรับส่งงาน
