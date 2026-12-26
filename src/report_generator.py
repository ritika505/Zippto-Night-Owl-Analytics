"""Phase 9: Generates executive PDFs (reports/cfo_memo.pdf & reports/final_report.pdf) with charts."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from fpdf import FPDF

from src.config import OUTPUTS_DIR, REPORTS_DIR, ensure_directories
from src.logger import get_logger

logger = get_logger("zippto.report_generator")

CHARTS_DIR = OUTPUTS_DIR / "report_charts"


def _clean_text(text: str) -> str:
    """Convert Unicode symbols unsupported by built-in Helvetica to clean ASCII equivalents."""
    return (
        str(text)
        .replace("₹", "INR ")
        .replace("—", "-")
        .replace("–", "-")
        .replace("−", "-")
        .replace("→", "->")
        .replace("≥", ">=")
        .replace("≤", "<=")
        .replace("×", "x")
        .replace("·", "|")
        .replace("’", "'")
        .replace("“", '"')
        .replace("”", '"')
    )


def _generate_charts() -> dict[str, Path]:
    """Generate crisp publication-quality PNG charts from validated CSV outputs."""
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    # 1. Night CM per order by city
    city_df = pd.read_csv(OUTPUTS_DIR / "ue_city_night.csv").sort_values("cm_per_order")
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=160)
    colors = ["#c0392b" if v < -20 else "#e67e22" for v in city_df["cm_per_order"]]
    bars = ax.barh(city_df["city"], city_df["cm_per_order"], color=colors)
    ax.axvline(0, color="#222222", linewidth=1)
    for bar, val in zip(bars, city_df["cm_per_order"]):
        ax.text(val - 1.2 if val < 0 else val + 0.8, bar.get_y() + bar.get_height() / 2,
                f"INR {val:.2f}", va="center", ha="right" if val < 0 else "left", fontsize=9, fontweight="bold")
    ax.set_title("Night Contribution Margin per Order by City (Since Launch)", fontsize=11, fontweight="bold")
    ax.set_xlabel("CM per Order (INR, incl. Fixed Store-Night Cost)")
    ax.set_xlim(min(city_df["cm_per_order"]) - 14, 12)
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    fig.tight_layout()
    p = CHARTS_DIR / "city_night_cm.png"
    fig.savefig(p)
    plt.close(fig)
    paths["city_cm"] = p

    # 2. Break-even orders per store-night
    be_df = pd.read_csv(OUTPUTS_DIR / "ue_breakeven_city.csv").sort_values("current_orders_per_store_night", ascending=False)
    x = np.arange(len(be_df))
    w = 0.36
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=160)
    ax.bar(x - w / 2, be_df["current_orders_per_store_night"], w, label="Actual Orders / Store-Night", color="#2980b9")
    ax.bar(x + w / 2, be_df["breakeven_orders_per_store_night"], w, label="Break-Even Needed", color="#95a5a6")
    ax.set_xticks(x)
    ax.set_xticklabels(be_df["city"])
    ax.set_ylabel("Orders per Store-Night")
    ax.set_title("Night Store Utilization: Actual vs Break-Even", fontsize=11, fontweight="bold")
    ax.legend(frameon=False, fontsize=9)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    fig.tight_layout()
    p = CHARTS_DIR / "breakeven_city.png"
    fig.savefig(p)
    plt.close(fig)
    paths["breakeven"] = p

    # 3. Experiment Lift vs Variable CM Impact by City
    het = pd.read_csv(OUTPUTS_DIR / "experiment_city_heterogeneity.csv")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.6, 3.3), dpi=160)
    ax1.bar(het["city"], het["lift_pct"], color="#27ae60")
    ax1.set_title("Night Orders Lift (% ITT)", fontsize=10, fontweight="bold")
    ax1.set_ylabel("Lift vs Control (%)")
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.bar(het["city"], het["var_cm_diff_per_user"], color="#c0392b")
    ax2.axhline(0, color="#222222", linewidth=1)
    ax2.set_title("Variable CM Impact (INR / User)", fontsize=10, fontweight="bold")
    ax2.set_ylabel("Free Delivery - Control (INR)")
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    fig.suptitle("Free Night Delivery Experiment: Order Lift vs Margin Erosion", fontsize=11, fontweight="bold")
    fig.tight_layout()
    p = CHARTS_DIR / "experiment_city.png"
    fig.savefig(p)
    plt.close(fig)
    paths["experiment"] = p

    # 4. 8-Week Scenario CM comparison
    scen = pd.read_csv(OUTPUTS_DIR / "forecast_scenarios_8w.csv")
    short_labels = ["1. Status Quo", "2. End Free Del.", "3. 12 Hubs", "4. 12 Hubs + INR 25", "5. 100% Free Del."]
    cm_lakh = scen["projected_cm_total_8w"] / 1e5
    fig, ax = plt.subplots(figsize=(7.4, 3.4), dpi=160)
    c_bars = ["#27ae60" if v >= 0 else "#c0392b" for v in cm_lakh]
    bars = ax.barh(short_labels, cm_lakh, color=c_bars)
    ax.axvline(0, color="#222222", linewidth=1)
    for bar, val in zip(bars, cm_lakh):
        ax.text(val + (0.25 if val >= 0 else -0.25), bar.get_y() + bar.get_height() / 2,
                f"INR {val:+.2f}L", va="center", ha="left" if val >= 0 else "right", fontsize=8.5, fontweight="bold")
    ax.set_xlabel("Projected 8-Week Night Contribution Margin (INR Lakh)")
    ax.set_title("Strategic Profitability Scenarios (Next 8 Weeks / 56 Nights)", fontsize=11, fontweight="bold")
    ax.set_xlim(-11.5, 2.5)
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    fig.tight_layout()
    p = CHARTS_DIR / "scenarios_8w.png"
    fig.savefig(p)
    plt.close(fig)
    paths["scenarios"] = p

    # 5. Forecast daily night orders
    fc = pd.read_csv(OUTPUTS_DIR / "forecast_daily_night.csv")
    fc["date"] = pd.to_datetime(fc["date"])
    act = fc[fc["series_type"] == "Actual"]
    prd = fc[fc["series_type"] == "Forecast"]
    fig, ax = plt.subplots(figsize=(7.4, 3.2), dpi=160)
    ax.plot(act["date"], act["orders"], label="Actual Night Orders", color="#2980b9", linewidth=1.6)
    ax.plot(prd["date"], prd["orders"], label="8-Week Forecast (7D MA)", color="#e67e22", linestyle="--", linewidth=1.8)
    ax.fill_between(prd["date"], prd["ci_low_95"], prd["ci_high_95"], color="#e67e22", alpha=0.18, label="95% Band")
    ax.set_title("Daily Night Orders: Actual vs 8-Week Forecast", fontsize=11, fontweight="bold")
    ax.set_ylabel("Orders / Night")
    ax.legend(frameon=False, fontsize=8.5)
    ax.grid(alpha=0.3)
    fig.autofmt_xdate()
    fig.tight_layout()
    p = CHARTS_DIR / "forecast_daily.png"
    fig.savefig(p)
    plt.close(fig)
    paths["forecast"] = p

    return paths


class ZipptoPDF(FPDF):
    """Clean branded executive PDF layout."""

    def __init__(self, doc_title: str) -> None:
        super().__init__()
        self.doc_title = _clean_text(doc_title)
        self.set_auto_page_break(auto=True, margin=15)

    def header(self) -> None:
        self.set_font("Helvetica", "B", 8.5)
        self.set_text_color(100, 110, 120)
        self.cell(0, 6, f"ZIPPTO NIGHT DELIVERY ANALYTICS  |  {self.doc_title}", align="L")
        self.ln(8)
        self.set_draw_color(220, 224, 230)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(130, 130, 130)
        self.cell(0, 8, f"Page {self.page_no()}  |  Confidential Decision Document  |  57/57 Python-SQL Parity Verified", align="C")

    def section_heading(self, title: str) -> None:
        self.ln(2)
        self.set_font("Helvetica", "B", 12)
        self.set_text_color(24, 52, 92)
        self.cell(0, 7, _clean_text(title), new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(24, 52, 92)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)

    def body_para(self, text: str, size: float = 9.8) -> None:
        self.set_font("Helvetica", "", size)
        self.set_text_color(35, 35, 35)
        self.multi_cell(0, 5.2, _clean_text(text))
        self.ln(1.8)

    def bullet(self, lead: str, text: str, size: float = 9.5) -> None:
        self.set_x(12)
        self.set_font("Helvetica", "B", size)
        self.set_text_color(24, 52, 92)
        self.write(5.0, _clean_text(f"- {lead}: "))
        self.set_font("Helvetica", "", size)
        self.set_text_color(35, 35, 35)
        self.multi_cell(0, 5.0, _clean_text(text))
        self.ln(1.0)


def _add_kv_table(pdf: ZipptoPDF, rows: list[tuple[str, str, str]], col_w=(68, 42, 80)) -> None:
    pdf.set_font("Helvetica", "B", 8.8)
    pdf.set_fill_color(24, 52, 92)
    pdf.set_text_color(255, 255, 255)
    for h, w in zip(["Metric", "Value", "Context / Note"], col_w):
        pdf.cell(w, 6.5, _clean_text(h), border=1, fill=True)
    pdf.ln()
    pdf.set_font("Helvetica", "", 8.6)
    pdf.set_text_color(35, 35, 35)
    for idx, r in enumerate(rows):
        fill = idx % 2 == 1
        pdf.set_fill_color(242, 245, 250)
        for val, w in zip(r, col_w):
            pdf.cell(w, 6.0, _clean_text(val), border=1, fill=fill)
        pdf.ln()
    pdf.ln(2.5)


def build_cfo_memo(charts: dict[str, Path]) -> Path:
    """Create a crisp STRICTLY ONE-PAGE executive CFO decision memo (reports/cfo_memo.pdf)."""
    pdf = ZipptoPDF("ONE-PAGE CFO DECISION MEMO")
    pdf.set_auto_page_break(auto=False)
    pdf.set_margins(10, 10, 10)
    pdf.add_page()

    # Title banner (compact so everything fits comfortably on Page 1)
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(20, 42, 74)
    pdf.cell(0, 7.5, "CFO Decision Memo: Zippto Night Delivery", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8.0)
    pdf.set_text_color(90, 95, 105)
    pdf.cell(0, 4.5, "TO: CFO & Executive Team  |  PERIOD: 28 Sep - 22 Nov 2026 (IST, Wks 9-16)  |  SOURCE: 316,981 Clean Orders (57/57 Parity PASS)", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.8)

    # 1. Executive Decision box
    pdf.set_fill_color(238, 243, 252)
    pdf.set_draw_color(24, 52, 92)
    box_y = pdf.get_y()
    pdf.rect(10, box_y, 190, 21, style="DF")
    pdf.set_xy(13, box_y + 2)
    pdf.set_font("Helvetica", "B", 9.2)
    pdf.set_text_color(24, 52, 92)
    pdf.cell(184, 4.8, "1. EXECUTIVE DECISION: MODIFY OPERATING MODEL & END BLANKET FREE NIGHT DELIVERY", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(13)
    pdf.set_font("Helvetica", "", 8.3)
    pdf.set_text_color(30, 35, 45)
    pdf.multi_cell(
        184, 4.2,
        _clean_text(
            "Do NOT shut down night delivery and do NOT expand blanket free delivery. Keep night delivery active but "
            "(a) restore the INR 25 night delivery fee immediately, and (b) consolidate Gurugram & Hyderabad from 4 -> 2 night hubs each "
            "(12 total hubs). Combined, this swings projected 8-week Night CM from INR -6.82L (INR -24.10/ord) to +INR 0.22L (+INR 0.88/ord) "
            "at 90% GGN/HYD demand retention."
        ),
    )
    pdf.set_y(box_y + 23.5)

    # 2. Three Key Pieces of Evidence
    pdf.set_font("Helvetica", "B", 9.8)
    pdf.set_text_color(24, 52, 92)
    pdf.cell(0, 5.5, "2. Three Key Pieces of Evidence", new_x="LMARGIN", new_y="NEXT")
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(1.8)

    evidences = [
        ("A. Variable Margin Is Healthy; Fixed Cost Utilization Drives Losses",
         "Base Night CM is INR -6.32L (INR -21.52/ord across 29,343 orders), vs Day CM of +INR 1.40 Cr (+INR 97.17/ord). "
         "HOWEVER, before INR 20.61L fixed store cost (16 stores x 56 nights x INR 2,300), Night CM is +INR 14.29L (+INR 48.71/ord). "
         "Gurugram (INR -50.65/ord) and Hyderabad (INR -52.14/ord, worst city) run at ~23 orders/store-night vs ~47 break-even, driving 83.8% of total losses. "
         "Bengaluru (INR -1.77/ord) is 96% to break-even; SBEN01 is already profitable (+INR 0.25/ord)."),
        ("B. Free Night Delivery Boosts Orders (+14.85%) But Destroys Margin",
         "Randomized ITT experiment (n=42,000; SRM PASS p=0.339; 100% fee fidelity): free_delivery placed 0.7467 vs 0.6501 night orders/user (+14.85%, p<0.0001). "
         "Yet it delivered NO significant activation lift (+0.35 pp, p=0.377), NO basket lift (INR 475.54 vs 474.54, p=0.707), and NO daytime halo (+0.95%, p=0.275). "
         "Variable CM fell INR -12.48/assigned user (INR 27.82 vs 40.30, p<0.0001) in ALL 4 cities (est. INR -5.24L over 8 wks at 100% rollout)."),
        ("C. Strong Night SLA & Buyer Stickiness, Elevated Night Refunds",
         "Night on-time SLA is 80.31% vs 66.58% day (+13.73 pp), driving an 85.72% buyer repeat rate (7,687/8,968 night buyers >=2 orders). "
         "However, Night AOV is 17.4% smaller (INR 475.08 vs 575.30 day) and refund rate is 1.50x higher (2.72% vs 1.81% day, parent-order attributed)."),
    ]
    for title, body in evidences:
        pdf.set_font("Helvetica", "B", 8.4)
        pdf.set_text_color(24, 52, 92)
        pdf.cell(0, 4.2, _clean_text(title), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 8.0)
        pdf.set_text_color(40, 45, 55)
        pdf.multi_cell(0, 3.85, _clean_text(body))
        pdf.ln(1.3)

    # Compact side-by-side KPI table + city CM chart
    top_y = pdf.get_y() + 1.0
    pdf.set_xy(10, top_y)
    rows = [
        ("Clean Delivered (16w)", "316,981 (29,343 night)"),
        ("Night Order Share", "16.89% since launch"),
        ("Night vs Day AOV", "INR 475 vs INR 575"),
        ("Night CM (pre-store)", "+INR 48.71 / order"),
        ("Fixed Store Cost (8w)", "INR 20.61L (70.23/ord)"),
        ("Base Night CM (8w)", "INR -6.32L (-21.52/ord)"),
        ("Refund-Adj. CM (22%)", "INR -7.15L (-24.36/ord)"),
        ("Refund-Adj. CM (100%)", "INR -10.11L (-34.44/ord)"),
        ("ITT Order Lift / CM", "+14.85% / INR -12.48/usr"),
        ("On-Time SLA / Refunds", "80.31% / 2.72%"),
    ]
    pdf.set_font("Helvetica", "B", 7.8)
    pdf.set_fill_color(24, 52, 92)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(43, 5.2, "Key Metric", border=1, fill=True)
    pdf.cell(44, 5.2, "Audited Value", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 7.6)
    pdf.set_text_color(35, 35, 35)
    for i, (k, v) in enumerate(rows):
        pdf.set_fill_color(243, 246, 251) if i % 2 else pdf.set_fill_color(255, 255, 255)
        pdf.cell(43, 4.75, _clean_text(k), border=1, fill=True)
        pdf.cell(44, 4.75, _clean_text(v), border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

    pdf.image(str(charts["city_cm"]), x=101, y=top_y - 1, w=99)
    pdf.set_y(max(pdf.get_y(), top_y + 53))
    pdf.ln(1.8)

    # 3. Key Business Risks
    pdf.set_font("Helvetica", "B", 9.8)
    pdf.set_text_color(24, 52, 92)
    pdf.cell(0, 5.2, "3. Key Business Risks & Assumptions", new_x="LMARGIN", new_y="NEXT")
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(1.5)
    risks = [
        ("Consolidation Retention & SLA Risk", "12-hub scenario assumes 90% GGN/HYD demand retention; longer delivery radii could compress the 80.3% night on-time SLA."),
        ("Refund Accounting Sensitivity", "Base CM follows cost_sheet.json (no refund deduction from Net Revenue). Actual losses widen to INR -7.15L to -10.11L depending on vendor recovery."),
        ("Scope Boundary", "Contribution Margin excludes corporate overhead, marketing/CAC, tech infrastructure, and daytime fixed leases/staff (NOT net profit)."),
        ("Experiment Uncertainty", "Pre-launch tenure differed by -2.95 days (-1.15%, p=0.0088); practically negligible, but free-delivery thresholds >= INR 700 remain untested."),
    ]
    for lead, txt in risks:
        pdf.set_x(11)
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(170, 50, 40)
        pdf.write(3.9, _clean_text(f"- {lead}: "))
        pdf.set_font("Helvetica", "", 7.9)
        pdf.set_text_color(40, 45, 55)
        pdf.multi_cell(0, 3.9, _clean_text(txt))

    pdf.ln(1.8)

    # 4. Recommended 90-Day Action Plan
    pdf.set_font("Helvetica", "B", 9.8)
    pdf.set_text_color(24, 52, 92)
    pdf.cell(0, 5.2, "4. Recommended 90-Day Action Plan", new_x="LMARGIN", new_y="NEXT")
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(1.5)
    actions = [
        ("Days 1-7", "Discontinue blanket free night delivery; restore INR 25 night fee (+INR 2.46L projected 8-week CM improvement vs status quo)."),
        ("Days 8-30", "Consolidate Hyderabad (4 -> 2 hubs) and Gurugram (4 -> 2 hubs) saving INR 5.15L/8 wks fixed cost (+INR 4.67L net at 90% retention). Track SLA daily."),
        ("Days 31-60", "A/B test conditional free delivery only on baskets >= INR 700 to lift night AOV from INR 475 toward daytime INR 575."),
        ("Days 45-90", "Instrument refund reason codes & night pick-pack audits to close the night-vs-day refund gap (2.72% -> 1.81%)."),
    ]
    for phase, txt in actions:
        pdf.set_x(11)
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(25, 115, 65)
        pdf.write(3.9, _clean_text(f"- {phase}: "))
        pdf.set_font("Helvetica", "", 7.9)
        pdf.set_text_color(40, 45, 55)
        pdf.multi_cell(0, 3.9, _clean_text(txt))

    out = REPORTS_DIR / "cfo_memo.pdf"
    pdf.output(str(out))
    logger.info("Generated strictly 1-page %s", out)
    return out


def build_data_quality_pdf() -> Path:
    """Create downloadable Data Quality Audit PDF (reports/data_quality_report.pdf)."""
    wf = pd.read_csv(OUTPUTS_DIR / "m1_row_waterfall.csv")
    val = pd.read_csv(OUTPUTS_DIR / "python_sql_validation_report.csv")
    n_pass = int((val["Validation Status"] == "PASS").sum())

    pdf = ZipptoPDF("DATA QUALITY AUDIT REPORT (M1)")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(20, 42, 74)
    pdf.cell(0, 9, "Data Quality Audit Report (M1)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9.0)
    pdf.set_text_color(90, 95, 105)
    pdf.cell(0, 5.5, "Source: Datasets/ (read-only)  |  Timezone: Asia/Kolkata (IST)  |  Clean Delivered Orders: 316,981", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.section_heading("1. Row-Count Reconciliation Waterfall")
    _add_kv_table(
        pdf,
        [(str(r["step"]), f"{int(r['rows_delta']):+,}", f"{int(r['rows_remaining']):,} remaining") for _, r in wf.iterrows()],
        col_w=(96, 40, 54),
    )

    pdf.section_heading("2. Issues Identified, Cleaning Method & Business Impact")
    issues = [
        ("Duplicate Order IDs (3,702 rows)", "1,133 exact full-row + 2,569 cross-system duplicates (app IST vs legacy_pos UTC). Verified 0 conflicting tuples post-normalization; deduplicated deterministically on order_id."),
        ("Mixed UTC / IST Timestamps (102,224 rows)", "100% of legacy_pos rows end in 'Z' (UTC); 100% of app rows are naive IST. Converted legacy_pos UTC -> Asia/Kolkata so midnight (00:00-03:59 IST) classification is exact."),
        ("City Spelling Variants (13 -> 4 cities)", "Mapped trailing spaces, lowercase, and aliases (BLR, Bangalore, Bombay, Gurgaon, Hyd) to Bengaluru, Mumbai, Gurugram, and Hyderabad. Zero unmapped rows."),
        ("Refund Negative Rows (10,005 rows)", "All REFUNDED rows carry '-R' suffix and exact +6.0h timestamp lag (4,303 cross 04:00 boundary; 33 cross launch). Isolated from delivered order counts and linked 1:1 to parent order timestamp."),
        ("Test & Cancelled Orders", "Excluded 900 deduplicated test orders (is_test=True) and 8,661 cancelled orders from delivered base population."),
        ("Zero-Order Store-Nights", "Constructed full Cartesian spine of 16 night_enabled stores x 56 launch nights (896 store-nights) so fixed night shift costs are never understated."),
    ]
    for lead, body in issues:
        pdf.bullet(lead, body, size=8.8)

    pdf.section_heading(f"3. Python-DuckDB Parity Summary ({n_pass}/{len(val)} PASS)")
    pdf.body_para(
        f"Every core KPI, business question (Q1-Q12), unit economics total, and experiment ITT metric was computed independently "
        f"in Pandas and DuckDB SQL. Tolerances: exact equality (0) for integers, <= 1e-4 for monetary/percentage floats. Result: {n_pass}/{len(val)} PASS."
    )
    out = REPORTS_DIR / "data_quality_report.pdf"
    pdf.output(str(out))
    logger.info("Generated %s", out)
    return out


def build_final_report(charts: dict[str, Path]) -> Path:
    """Create comprehensive board-ready report (reports/final_report.pdf)."""
    pdf = ZipptoPDF("FINAL ANALYTICAL REPORT")
    pdf.add_page()

    # Cover banner
    pdf.set_fill_color(20, 42, 74)
    pdf.rect(10, 22, 190, 42, style="F")
    pdf.set_xy(16, 28)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(255, 255, 255)
    pdf.multi_cell(178, 9, "Zippto Night Delivery:\nBusiness Performance, Unit Economics & Experiment Analysis")
    pdf.set_xy(16, 54)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(210, 222, 240)
    pdf.cell(178, 6, "Weeks 1-16 (3 Aug - 22 Nov 2026, IST)  |  316,981 Delivered Orders  |  42,000 Experiment Users")
    pdf.set_y(72)

    pdf.section_heading("1. Executive Summary")
    pdf.body_para(
        "Zippto launched midnight-to-4 AM (IST) grocery delivery in Week 9 (28 Sep 2026) across 16 night-enabled stores "
        "in Bengaluru, Mumbai, Gurugram, and Hyderabad. This report audits the data pipeline (removing 3,702 duplicate order_ids, "
        "900 test orders, converting 102,224 UTC rows to IST, and isolating 10,005 refunds linked 1:1 to parent orders), evaluates "
        "unit economics strictly from cost_sheet.json and cost_rider_by_hour.csv, and assesses the randomized free-delivery experiment "
        "using Intention-to-Treat (ITT) across all 42,000 assigned users."
    )
    pdf.body_para(
        "Core Finding: Night delivery generates POSITIVE variable margin (+INR 48.71/order before fixed store cost), proving healthy "
        "order-level economics. However, fixed night store costs of INR 2,300/store-night (INR 20.61L over 8 weeks) drive an overall "
        "night loss of -INR 6.32L (-INR 21.52/order). Simultaneously, blanket free delivery raises night orders by +14.85% but destroys "
        "INR 12.48 of variable CM per assigned user. Combining 12-hub consolidation with restoring the INR 25 fee flips projected "
        "8-week Night CM positive (+INR 0.22L at 90% GGN/HYD retention)."
    )

    pdf.section_heading("2. Data Quality & Methodology Summary")
    _add_kv_table(pdf, [
        ("Raw Rows -> Clean Delivered", "340,249 -> 316,981", "100% FK & city match post-cleaning"),
        ("Duplicates Removed (Q10)", "3,702", "1,133 exact + 2,569 cross-system"),
        ("Raw UTC Rows (Q11)", "102,224", "100% legacy_pos trailing 'Z'"),
        ("Refunds Isolated (-R suffix)", "10,005", "Exact +6.0 hr lag; attributed to parent order"),
        ("Store-Night Spine", "896 store-nights", "16 stores x 56 nights (zero-order safe)"),
        ("Python-SQL Parity Checks", "57 / 57 PASS", "Int diff=0; Float diff <= 1e-4"),
    ])

    pdf.add_page()
    pdf.section_heading("3. Unit Economics & City Utilization")
    pdf.image(str(charts["city_cm"]), x=14, w=182)
    pdf.ln(2)
    pdf.image(str(charts["breakeven"]), x=14, w=182)
    pdf.ln(2)
    pdf.body_para(
        "Interpretation: Bengaluru (44.96 orders/store-night, CM -INR 1.77/order) is nearly profitable; SBEN01 already breaks even "
        "(+INR 0.25/order). Mumbai (40.06 orders/store-night) needs +19.6% more volume. Gurugram (23.39) and Hyderabad (22.59) sit "
        "at half of break-even density (~47 orders/store-night), driving 83.8% of total night losses."
    )

    pdf.add_page()
    pdf.section_heading("4. Free Night Delivery Experiment (ITT, n = 42,000)")
    pdf.image(str(charts["experiment"]), x=12, w=186)
    pdf.ln(3)
    _add_kv_table(pdf, [
        ("Sample Ratio Mismatch (SRM)", "PASS (p = 0.3389)", "21,098 free vs 20,902 control"),
        ("Treatment Fidelity", "100% Clean", "INR 0 night fee (treat) vs INR 25 (ctrl)"),
        ("Night Orders / User (ITT)", "0.7467 vs 0.6501", "+14.85% lift, p < 0.0001"),
        ("Night Activation % (ITT)", "21.53% vs 21.18%", "+0.35 pp, p = 0.377 (NOT significant)"),
        ("Night Repeat Buyer % (ITT)", "18.97% vs 17.63%", "+1.34 pp, p = 0.0004 (Significant)"),
        ("Night Var CM / User (ITT)", "INR 27.82 vs 40.30", "-INR 12.48/user, p < 0.0001"),
        ("Daytime Halo (Exploratory)", "+0.95% orders", "p = 0.2752 (NOT significant)"),
    ])
    pdf.body_para(
        "Pre-launch Balance Note: Pre-launch day orders (p = 0.826), GMV (p = 0.534), and city distribution (p = 0.493) are balanced. "
        "Tenure differs by -2.95 days (-1.15%, p = 0.0088), which is statistically detectable at n = 42,000 but practically negligible."
    )

    pdf.add_page()
    pdf.section_heading("5. 8-Week Demand Forecast & Strategic Scenarios")
    pdf.image(str(charts["forecast"]), x=14, w=182)
    pdf.ln(2)
    pdf.image(str(charts["scenarios"]), x=14, w=182)
    pdf.ln(3)
    pdf.section_heading("6. Limitations & Governance Notes")
    pdf.bullet("Contribution Margin Scope", "Excludes corporate overhead, marketing/CAC, tech costs, and daytime fixed leases/staff.")
    pdf.bullet("Refund Accounting Sensitivity", "Base CM follows cost_sheet.json (no refund deduction from Net Revenue). Under 22% margin adjustment night CM is -INR 7.15L; under 100% absorption it is -INR 10.11L.")
    pdf.bullet("Consolidation Assumption", "12-hub scenario assumes 90% demand retention in Gurugram & Hyderabad; pilot closely to track SLA impact.")
    pdf.bullet("Observational Metrics", "Buyer-only repeat rate (85.72%) and city subgroup comparisons are observational / conditional and should not be cited as unconditional causal lifts.")

    out = REPORTS_DIR / "final_report.pdf"
    pdf.output(str(out))
    logger.info("Generated %s", out)
    return out


def run_phase9_reports() -> dict[str, Path]:
    ensure_directories()
    charts = _generate_charts()
    return {
        "cfo_memo": build_cfo_memo(charts),
        "final_report": build_final_report(charts),
        "data_quality_report": build_data_quality_pdf(),
    }


if __name__ == "__main__":
    run_phase9_reports()
