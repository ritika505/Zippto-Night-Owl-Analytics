# M3 Answer Table — 12 Business Questions (Validated Python–SQL Parity)

All answers computed on cleaned `fct_orders_clean` (316,981 delivered orders, IST timezone, refunds linked 1:1 to parent orders, store-night spine preserving zero-order nights). Exact SQL queries live in [`sql/business_questions.sql`](../../sql/business_questions.sql).

| Q# | Business Question | Validated Answer | Query Reference |
|---|---|---|---|
| Q1 | Delivered orders after cleaning (all 16 weeks) | 316,981 | `sql/business_questions.sql — Q1` |
| Q2 | Net GMV (GMV − refunds) by city since launch, ranked | #1 Bengaluru: ₹32,123,771.74; #2 Mumbai: ₹29,164,027.49; #3 Gurugram: ₹17,017,372.66; #4 Hyderabad: ₹16,815,852.52 | `sql/business_questions.sql — Q2` |
| Q3 | Night order share since launch (%) | 16.8904% (29,343 / 173,726) | `sql/business_questions.sql — Q3` |
| Q4 | Average Order Value (GMV) since launch | Night: ₹475.08 | Day: ₹575.30 | `sql/business_questions.sql — Q4` |
| Q5 | On-time % (delivered ≤ promised) since launch | Night: 80.31% | Day: 66.58% | `sql/business_questions.sql — Q5` |
| Q6 | Contribution Margin per order since launch (incl. store-nights) | Night: ₹-21.52 (Total: ₹-631,513.43) | Day: ₹97.17 (Total: ₹14,030,313.76) | `sql/business_questions.sql — Q6` |
| Q7 | City with most negative CM per night order | **Hyderabad** (Hyderabad: ₹-52.14; Gurugram: ₹-50.65; Mumbai: ₹-9.41; Bengaluru: ₹-1.77) | `sql/business_questions.sql — Q7` |
| Q8 | Night repeat rate (≥2 orders among night buyers) | 85.72% (7,687 / 8,968) | `sql/business_questions.sql — Q8` |
| Q9 | Refund rate (refunded GMV % of GMV) since launch | Night: 2.72% | Day: 1.81% | `sql/business_questions.sql — Q9` |
| Q10 | Duplicate order rows removed | 3,702 | `sql/business_questions.sql — Q10` |
| Q11 | Raw rows stamped in UTC | 102,224 | `sql/business_questions.sql — Q11` |
| Q12 | Experiment ITT: night orders/user & % lift | free_delivery: 0.7467 | control: 0.6501 | Lift: +14.85% | `sql/business_questions.sql — Q12` |

## Supporting Detail Tables

### Q2 — Net GMV by City (Since Launch)
| Rank | City | Gross GMV (₹) | Refunded GMV (₹) | Net GMV (₹) |
|---:|---|---:|---:|---:|
| 1 | Bengaluru | 32,768,928.70 | 645,156.96 | 32,123,771.74 |
| 2 | Mumbai | 29,750,190.00 | 586,162.51 | 29,164,027.49 |
| 3 | Gurugram | 17,351,666.92 | 334,294.26 | 17,017,372.66 |
| 4 | Hyderabad | 17,133,019.82 | 317,167.30 | 16,815,852.52 |

### Q7 — Night Contribution Margin by City (Since Launch)
| City | Night Orders | Net Revenue (₹) | Rider Cost (₹) | Packaging (₹) | Store Fixed Cost (₹) | Total CM (₹) | CM / Order (₹) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hyderabad | 5,061 | 580,268.83 | 293,538.00 | 35,427.00 | 515,200.00 | -263,896.17 | -52.14 |
| Gurugram | 5,239 | 590,355.05 | 303,862.00 | 36,673.00 | 515,200.00 | -265,379.95 | -50.65 |
| Mumbai | 8,973 | 1,014,023.42 | 520,434.00 | 62,811.00 | 515,200.00 | -84,421.58 | -9.41 |
| Bengaluru | 10,070 | 1,151,934.28 | 584,060.00 | 70,490.00 | 515,200.00 | -17,815.72 | -1.77 |
