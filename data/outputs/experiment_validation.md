# Experiment Validation & Statistical Analysis Report

**Experimental Unit:** `customer_id` (all 42,000 customers randomized on `2026-09-28`)  
**Estimator:** Intention-to-Treat (ITT) across `free_delivery` (**21,098**) vs `control` (**20,902**)  
**Observation Window:** 8 weeks post-launch (Weeks 9–16, `2026-09-28` to `2026-11-22`)

---

## 1. Experiment Reliability Diagnostics

| Check | Result | Verdict |
|---|---|---|
| **Sample Ratio Mismatch (SRM)** | `free_delivery`: 50.23% (21,098) vs expected 50.00%; χ² = 0.9147, p = 0.3389 | **PASS (No SRM)** |
| **City Distribution Balance** | χ² = 2.4062, p = 0.4925 | **PASS** |
| **Treatment Fidelity (Night Fee)** | 100% of `free_delivery` night orders charged ₹0; 100% of `control` charged ₹25; 100% of Day orders charged ₹15 | **PASS (100% clean)** |
| **Pre-Launch Balance** | Min p-value across pre-launch orders, GMV & tenure = 0.0088 | **CHECK** |

---

## 2. Primary & Secondary ITT Results

| Metric | Causal Status | Free Delivery | Control | Diff | Lift % | 95% Welch CI | Welch p | MWU p | Power |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| Night Orders / Assigned User (Primary ITT) | Causal (Randomized) | 0.7467 | 0.6501 | +0.0966 | +14.85% | [+0.0670, +0.1262] | <0.0001 | 0.0160 | 100.0% |
| Night GMV / Assigned User (₹) | Causal (Randomized) | 355.0855 | 308.5141 | +46.5714 | +15.10% | [+32.0306, +61.1122] | <0.0001 | 0.0232 | 100.0% |
| Night Net GMV / Assigned User (₹) | Causal (Randomized) | 345.4810 | 300.0765 | +45.4045 | +15.13% | [+31.2223, +59.5866] | <0.0001 | 0.0243 | 100.0% |
| Night Net Revenue / Assigned User (₹) | Causal (Randomized) | 76.3569 | 82.5568 | -6.1999 | -7.51% | [-9.6694, -2.7305] | 0.0005 | 0.9572 | 93.9% |
| Night Variable CM (pre-store) / User (₹) | Causal (Randomized) | 27.8211 | 40.2984 | -12.4774 | -30.96% | [-14.1554, -10.7993] | <0.0001 | <0.0001 | 100.0% |
| Night Full CM (incl. alloc store) / User (₹) | Causal (Randomized) | -24.5768 | -5.4058 | -19.1711 | +354.64% | [-20.5000, -17.8421] | <0.0001 | <0.0001 | 100.0% |
| Day Orders / Assigned User (Halo Check) | Exploratory (ITT Halo) | 3.4539 | 3.4213 | +0.0326 | +0.95% | [-0.0260, +0.0912] | 0.2752 | 0.9189 | 19.3% |
| Day GMV / Assigned User (₹, Halo Check) | Exploratory (ITT Halo) | 1991.3397 | 1963.9444 | +27.3953 | +1.39% | [-7.6892, +62.4798] | 0.1259 | 0.5765 | 33.4% |
| Total Orders (Night+Day) / User | Causal Total ITT | 4.2006 | 4.0714 | +0.1292 | +3.17% | [+0.0635, +0.1949] | 0.0001 | 0.0177 | 97.1% |
| Total CM (Night+Day) / User (₹) | Causal Total ITT | 311.9727 | 326.1314 | -14.1587 | -4.34% | [-20.3886, -7.9288] | <0.0001 | <0.0001 | 99.4% |

---

## 3. Economic Verdict on Free Night Delivery (Does the Lift Pay for Itself?)
- **Orders Lift (Causal ITT):** **+14.85%** (`+0.0966` night orders/user; p = <0.0001; MDE@80% power = ±`6.51%`).
- **Night AOV Difference (Conditional on ordering):** `₹475.54` (`free_delivery`) vs `₹474.54` (`control`), diff = `₹+0.99`, p = 0.7072.
- **Variable CM (Before Fixed Store Cost) per User:** `₹27.82` vs `₹40.30`, **diff = `₹-12.48/user`** (Welch 95% CI: `[₹-14.16, ₹-10.80]`, p = <0.0001).
- **Economic Interpretation:** Although free delivery causes a statistically significant **+14.85%** lift in night orders, waiving the ₹25 delivery fee removes ₹25/order of margin across ALL orders (including baseline demand). Over 42,000 users, scaling free delivery from 0%→100% changes variable CM (before fixed store cost) by **`₹-524,050.24`** over 8 weeks (total waived fee on the treatment arm alone = `₹393,850.00`).
- **Daytime Halo Check (Exploratory):** Day orders/user changed by `+0.0326` (`+0.95%`, p = 0.2752) — **NOT statistically significant**; do not claim a daytime halo effect unless supported.

---

## 4. Assumption Checks & Statistical Notes
- **Zero-inflation & Skewness (Night Orders/User):** `78.5%` zeros (`free_delivery`) vs `78.8%` zeros (`control`); skewness = `2.28`. Because `n ≈ 21,000` per arm, the Central Limit Theorem makes Welch's t-test accurate for the mean; non-parametric Mann–Whitney U and percentile bootstrap 95% CIs (`[+0.0678, +0.1258]`) confirm identical conclusions.
- **Clustering:** Every metric in the primary ITT table is aggregated to **one row per randomized `customer_id`**, eliminating repeated-order clustering bias.
- **Multiple Testing:** City subgroup p-values are adjusted using Benjamini–Hochberg FDR (`experiment_city_heterogeneity.csv`).
