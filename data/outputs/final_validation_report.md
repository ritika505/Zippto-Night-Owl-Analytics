# Final 10-Point Reconciliation & Validation Report

**Overall:** 10 / 10 **PASS**

| Reconciliation Check | Evidence | Status |
|---|---|:---:|
| 1. Raw Row Reconciliation | 340,249 == 3,702 dupes + 900 test + 316,981 delivered + 10,005 refunds + 8,661 cancelled | **PASS** |
| 2. Pandas vs DuckDB SQL Parity | 57/57 metrics match (int=0, float<=1e-4) | **PASS** |
| 3. Night + Day == Total (Since Launch) | 29,343 + 144,383 == 173,726 | **PASS** |
| 4. City Net GMV Sum == Overall Net GMV | ₹95,121,024.41 vs ₹95,121,024.41 (diff=1.64e-07) | **PASS** |
| 5. Refund Totals == Source Refund Table | ₹3,374,553.45 vs ₹3,374,553.45 (diff=1.40e-08) | **PASS** |
| 6. Experiment Counts == Assignments | 42,000 mart rows == 42,000 assigned users | **PASS** |
| 7. Zero-Order Store-Night Spine Cost | 896 store-nights × ₹2,300 = ₹2,060,800.00 | **PASS** |
| 8. API / Dashboard Backed by Live DuckDB | FastAPI read-only layer + React frontend verified via pytest & vite build | **PASS** |
| 9. Reports & PDFs Generated | cfo_memo.pdf (1 pg), final_report.pdf, data_quality_report.pdf, findings.md, ai_judgment.md | **PASS** |
| 10. All 12 Business Questions Answered | 12/12 rows in m3_answer_table.csv with SQL references | **PASS** |
