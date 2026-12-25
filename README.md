# Zippto Night Delivery: Business Performance, Unit Economics & Experiment Analysis

A reproducible, end-to-end Data Analytics & Business Decision System evaluating Zippto's midnight-to-4 AM (IST) grocery delivery service across Bengaluru, Mumbai, Gurugram, and Hyderabad.

> **Disclaimer:** Contribution Margin (CM) excludes corporate overhead, marketing/CAC, tech infrastructure, payment gateway fees, and daytime fixed leases/staff. It is **not** company net profit.

---

## Quick Start — ZIPPTO NIGHT OWL SaaS Dashboard (Windows PowerShell)

```powershell
# Terminal 1 — Start the read-only FastAPI analytics backend (port 8000)
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Install & start the React + Vite + Tailwind frontend (port 5173)
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000` (configurable via `frontend/.env` using `VITE_API_BASE_URL`).

## Pipeline, Tests & Legacy Streamlit App

```powershell
# 1. Install Python dependencies
python -m pip install -r requirements.txt

# 2. Run the full end-to-end pipeline (cleaning -> DuckDB -> Q1-Q12 parity -> UE -> experiment -> forecast -> PDFs -> notebooks)
python run.py

# 3. Run automated tests (includes API, DuckDB, UE, stats & dashboard checks)
python -m pytest -v

# 4. (Optional) Launch the legacy Streamlit dashboard
python -m streamlit run dashboard/app.py
```

---

## Key Verified Results (Weeks 9–16, Since Launch `2026-09-28 00:00 IST`)

| Metric | Result |
|---|---|
| Clean Delivered Orders (all 16 wks) | **316,981** (from 340,249 raw rows) |
| Duplicate Order Rows Removed (Q10) | **3,702** (1,133 exact + 2,569 cross-system) |
| Raw UTC-Stamped Rows (Q11) | **102,224** (`source_system = 'legacy_pos'`) |
| Night Orders Since Launch | **29,343** (**16.89%** share) |
| Night AOV vs Day AOV | **₹475.08** vs **₹575.30** |
| Night On-Time SLA % | **80.31%** vs **66.58%** day |
| Night Repeat Rate (buyers) | **85.72%** (7,687 / 8,968) |
| Night Refund Rate (parent-order attributed) | **2.72%** vs **1.81%** day |
| Night CM Before Fixed Store Cost | **+₹48.71/order** (+₹14.29L total) |
| Night CM Total (incl. ₹20.61L fixed store cost) | **−₹21.52/order** (**−₹6.32L total**) |
| Worst City (Night CM/Order) | **Hyderabad** (−₹52.14/order) |
| Experiment ITT Lift (`free_delivery` vs `control`) | **+14.85%** (0.7467 vs 0.6501 orders/user, `p < 0.0001`) |
| Experiment Variable CM Impact (ITT) | **−₹12.48/user** (`p < 0.0001`, negative in all 4 cities) |
| Python–DuckDB SQL Parity | **57 / 57 PASS** |

---

## Repository Structure

```text
Zippto_Analysis/
├── Datasets/                  # Original read-only source files (never modified)
├── data/
│   ├── processed/             # Cleaned Parquet tables & zippto.duckdb
│   └── outputs/               # Validation report, M1/M3 tables, CSV exports, charts
├── logs/pipeline.log          # Structured execution logs
├── sql/                       # Standalone DuckDB SQL scripts (DQ, schema, Q1-Q12, experiment)
├── src/                       # Modular Python analytics engine
├── dashboard/                 # Streamlit app + 7 modular pages
├── notebooks/                 # 6 reproducible Jupyter notebooks
├── reports/                   # Data dictionary, inspection, methodology, findings, PDFs
├── tests/                     # Pytest automated test suite
├── run.py                     # End-to-end orchestrator
└── requirements.txt
```

## Key Deliverables
- **Phase 1:** [`reports/data_dictionary.md`](reports/data_dictionary.md), [`reports/dataset_inspection.md`](reports/dataset_inspection.md), [`reports/analysis_methodology.md`](reports/analysis_methodology.md)
- **Phase 2:** [`data/outputs/m1_data_quality_audit.md`](data/outputs/m1_data_quality_audit.md), [`sql/data_quality.sql`](sql/data_quality.sql)
- **Phase 3:** `data/processed/zippto.duckdb`
- **Phase 4–5:** [`data/outputs/m3_answer_table.md`](data/outputs/m3_answer_table.md), [`data/outputs/python_sql_validation_report.md`](data/outputs/python_sql_validation_report.md), [`src/unit_economics.py`](src/unit_economics.py)
- **Phase 6:** [`data/outputs/experiment_validation.md`](data/outputs/experiment_validation.md), [`sql/experiment_analysis.sql`](sql/experiment_analysis.sql)
- **Phase 7–8:** [`dashboard/app.py`](dashboard/app.py), [`src/forecasting.py`](src/forecasting.py), [`src/ask_the_data.py`](src/ask_the_data.py)
- **Phase 9:** [`reports/findings.md`](reports/findings.md), [`reports/cfo_memo.pdf`](reports/cfo_memo.pdf), [`reports/final_report.pdf`](reports/final_report.pdf), 6 notebooks in `notebooks/`
# zippto-night-owl-data-analysis
