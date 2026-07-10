$ErrorActionPreference = "Stop"

Write-Host "[1/4] Starting Neo4j..."
docker compose up -d

Write-Host "[2/4] Preparing 50,000 documents and up to 40 domains..."
python prepare_memetracker.py --max-documents 50000 --top-sites 40 --min-edge-weight 1

Write-Host "[3/4] Running Cypher pipeline..."
python run_pipeline.py

Write-Host "[4/4] Starting Streamlit dashboard..."
python -m streamlit run streamlit_app.py
