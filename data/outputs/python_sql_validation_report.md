# Python–SQL Validation Report

**Checks Passed:** 57 / 57  
**Integer Tolerance:** exact (`0`) | **Float Tolerance:** `0.0001`

| Metric Name | Python Result | SQL Result | Difference | Validation Status |
|---|---:|---:|---:|:---:|
| Q1: Delivered orders (all 16 wks) | 316981 | 316981 | 0.0000 | **PASS** |
| Q2: Net GMV — Bengaluru | 32123771.74 | 32123771.739999995 | 3.73e-09 | **PASS** |
| Q2: Rank — Bengaluru | 1 | 1 | 0.0000 | **PASS** |
| Q2: Net GMV — Mumbai | 29164027.49 | 29164027.489999928 | 7.08e-08 | **PASS** |
| Q2: Rank — Mumbai | 2 | 2 | 0.0000 | **PASS** |
| Q2: Net GMV — Gurugram | 17017372.66 | 17017372.65999995 | 4.84e-08 | **PASS** |
| Q2: Rank — Gurugram | 3 | 3 | 0.0000 | **PASS** |
| Q2: Net GMV — Hyderabad | 16815852.52 | 16815852.520000026 | 2.61e-08 | **PASS** |
| Q2: Rank — Hyderabad | 4 | 4 | 0.0000 | **PASS** |
| Q3: Total orders since launch | 173726 | 173726 | 0.0000 | **PASS** |
| Q3: Night orders since launch | 29343 | 29343 | 0.0000 | **PASS** |
| Q3: Night order share (%) | 16.890390615106547 | 16.890390615106547 | 0.0000 | **PASS** |
| Q4: Night AOV (GMV, ₹) | 475.07597246362 | 475.07597246362036 | 3.41e-13 | **PASS** |
| Q4: Day AOV (GMV, ₹) | 575.3007707278558 | 575.3007707278578 | 1.93e-12 | **PASS** |
| Q5: Night On-Time (%) | 80.31216985311659 | 80.31216985311659 | 0.0000 | **PASS** |
| Q5: Day On-Time (%) | 66.58401612378188 | 66.58401612378188 | 0.0000 | **PASS** |
| Q6: Night CM Total (₹) | -631513.4295999999 | -631513.4295999939 | 6.05e-09 | **PASS** |
| Q6: Night CM per Order (₹) | -21.521774515216574 | -21.521774515216368 | 2.06e-13 | **PASS** |
| Q6: Day CM Total (₹) | 14030313.7592 | 14030313.759199899 | 1.01e-07 | **PASS** |
| Q6: Day CM per Order (₹) | 97.17427785265578 | 97.17427785265508 | 6.96e-13 | **PASS** |
| Q7: Worst City (Night CM/Order) | Hyderabad | Hyderabad | 0.0000 | **PASS** |
| Q7: Night CM/Order — Hyderabad | -52.14308919185932 | -52.14308919185911 | 2.06e-13 | **PASS** |
| Q7: Night CM/Order — Gurugram | -50.654695896163396 | -50.65469589616333 | 6.39e-14 | **PASS** |
| Q7: Night CM/Order — Mumbai | -9.40840082469631 | -9.408400824696153 | 1.56e-13 | **PASS** |
| Q7: Night CM/Order — Bengaluru | -1.7691879642502586 | -1.7691879642504436 | 1.85e-13 | **PASS** |
| Q8: Night Customers | 8968 | 8968 | 0.0000 | **PASS** |
| Q8: Repeat Night Customers | 7687 | 7687 | 0.0000 | **PASS** |
| Q8: Night Repeat Rate (%) | 85.71587867975022 | 85.71587867975022 | 0.0000 | **PASS** |
| Q9: Night Refund Rate (%) | 2.7187524107068235 | 2.7187524107068217 | 1.78e-15 | **PASS** |
| Q9: Day Refund Rate (%) | 1.8103980846462955 | 1.810398084646286 | 9.55e-15 | **PASS** |
| Q10: Duplicate Order Rows Removed | 3702 | 3702 | 0.0000 | **PASS** |
| Q11: Raw UTC-Stamped Rows | 102224 | 102224 | 0.0000 | **PASS** |
| Q12: Control Night Orders/User (ITT) | 0.6501291742416994 | 0.6501291742416994 | 0.0000 | **PASS** |
| Q12: Free-Delivery Night Orders/User (ITT) | 0.74670584889563 | 0.74670584889563 | 0.0000 | **PASS** |
| Q12: Experiment Lift (%) | 14.854997818945147 | 14.854997818945147 | 0.0000 | **PASS** |
| UE: Night GMV (₹) | 13940154.260000002 | 13940154.260000013 | 1.12e-08 | **PASS** |
| UE: Night Discounts (₹) | 318078.94 | 318078.9399999999 | 1.16e-10 | **PASS** |
| UE: Night Refunds (₹) | 378998.27999999997 | 378998.2800000001 | 1.16e-10 | **PASS** |
| UE: Night Delivery Fee (₹) | 339725.0 | 339725.0 | 0.0000 | **PASS** |
| UE: Night Net Revenue (₹) | 3336581.5704 | 3336581.570400006 | 6.05e-09 | **PASS** |
| UE: Night Rider Cost (₹) | 1701894.0 | 1701894.0 | 0.0000 | **PASS** |
| UE: Night Packaging Cost (₹) | 205401.0 | 205401.0 | 0.0000 | **PASS** |
| UE: Total Store-Nights Spine | 896 | 896 | 0.0000 | **PASS** |
| UE: Zero-Order Store-Nights | 0 | 0 | 0.0000 | **PASS** |
| UE: Fixed Night Store Cost (₹) | 2060800.0 | 2060800.0 | 0.0000 | **PASS** |
| UE: Day GMV (₹) | 83063651.18 | 83063651.18000029 | 2.83e-07 | **PASS** |
| UE: Day Net Revenue (₹) | 20067264.7592 | 20067264.7591999 | 1.01e-07 | **PASS** |
| Exp Users — control | 20,902.0000 | 20,902.0000 | 0.0000 | **PASS** |
| Exp Night Orders/User — control | 0.6501 | 0.6501 | 0.0000 | **PASS** |
| Exp Night Activation Rate — control | 0.2118 | 0.2118 | 0.0000 | **PASS** |
| Exp Night Var CM/User (₹) — control | 40.2984 | 40.2984 | 7.11e-15 | **PASS** |
| Exp Day Orders/User — control | 3.4213 | 3.4213 | 0.0000 | **PASS** |
| Exp Users — free_delivery | 21,098.0000 | 21,098.0000 | 0.0000 | **PASS** |
| Exp Night Orders/User — free_delivery | 0.7467 | 0.7467 | 0.0000 | **PASS** |
| Exp Night Activation Rate — free_delivery | 0.2153 | 0.2153 | 0.0000 | **PASS** |
| Exp Night Var CM/User (₹) — free_delivery | 27.8211 | 27.8211 | 8.17e-14 | **PASS** |
| Exp Day Orders/User — free_delivery | 3.4539 | 3.4539 | 0.0000 | **PASS** |
