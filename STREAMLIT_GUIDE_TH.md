# คู่มือ Streamlit สำหรับผล MemeTracker แบบ 40 โหนด

## 1. เปิดโปรเจกต์ใน VS Code

แตกไฟล์ ZIP แล้วเลือก **File → Open Folder** จากนั้นเลือกโฟลเดอร์ `memetracker_hw2` ที่มี `streamlit_app.py`, `docker-compose.yml` และ `requirements.txt`

เปิด Terminal ด้วย **Terminal → New Terminal**

## 2. สร้าง Python environment

Windows PowerShell:

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## 3. เปิด Neo4j

เปิด Docker Desktop แล้วรัน:

```powershell
docker compose up -d
docker compose ps
```

Neo4j Browser อยู่ที่ `http://localhost:7474`

- Username: `neo4j`
- Password: `ChangeMe12345`

## 4. เตรียม dataset 50,000 เอกสาร และเลือกสูงสุด 40 โหนด

ใช้คำสั่งตามที่กำหนด:

```powershell
python prepare_memetracker.py --max-documents 50000 --top-sites 40 --min-edge-weight 1
```

ผลขั้นกลางจะอยู่ใน `data/neo4j_import/`:

- `sites.csv`
- `links.csv`
- `connections.csv`
- `preparation_summary.json`

`--top-sites 40` จะเก็บโดเมนที่ active สูงสุด 40 โหนดไว้ รวมถึง isolate หลังกรอง edge จำนวนจริงจะเป็น 40 เมื่อข้อมูลมีโดเมนที่ใช้งานอย่างน้อย 40 โดเมน และจะถูกบันทึกใน `results/summary.json`

## 5. รัน Cypher และสร้างผลลัพธ์

```powershell
python run_pipeline.py
```

โปรแกรมจะคำนวณ Degree, Closeness, Betweenness, Bridges, Eigenvector, PageRank และ Louvain ด้วย Cypher จากนั้น export ไปที่ `results/`

ต้องรอ Betweenness ให้เสร็จ และไม่ควรใช้ `--skip-betweenness` สำหรับงานส่ง

## 6. เปิด Streamlit

```powershell
python -m streamlit run streamlit_app.py
```

เบราว์เซอร์จะเปิด `http://localhost:8501`

หน้า Dashboard ประกอบด้วย:

- **Overview:** KPI และอันดับ centrality
- **Centralities:** กราฟ Top N, correlation และตารางผลทั้งหมด
- **Network:** กราฟโต้ตอบ ปรับ metric, minimum edge weight, community และ labels
- **Louvain:** ขนาดชุมชนและสมาชิก
- **Bridges:** รายการ bridge edges และภาพ network
- **Files & Report:** ดาวน์โหลด CSV และดู `report_th.md`

## 7. รันรวดเดียว

Windows PowerShell:

```powershell
.\run_40_nodes_and_dashboard.ps1
```

macOS/Linux:

```bash
./run_40_nodes_and_dashboard.sh
```

สคริปต์จะเปิด Neo4j, เตรียมข้อมูล, รัน pipeline และเปิด Streamlit ตามลำดับ

## 8. เมื่อรัน pipeline ใหม่

Streamlit อ่านไฟล์จาก `results/` เมื่อ pipeline เสร็จ ให้กด **โหลดผลลัพธ์ใหม่** ใน sidebar หรือรีเฟรชหน้าเว็บ

## 9. ปิดระบบ

หยุด Streamlit ด้วย `Ctrl+C` ใน Terminal แล้วปิด Neo4j ด้วย:

```powershell
docker compose down
```
