#!/usr/bin/env bash
set -euo pipefail

echo "[1/4] Starting Neo4j..."
docker compose up -d

echo "[2/4] Preparing 50,000 documents and up to 40 domains..."
python prepare_memetracker.py --max-documents 50000 --top-sites 40 --min-edge-weight 1

echo "[3/4] Running Cypher pipeline..."
python run_pipeline.py

echo "[4/4] Starting Streamlit dashboard..."
python -m streamlit run streamlit_app.py
