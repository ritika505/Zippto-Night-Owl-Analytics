"""Generates and executes the 6 reproducible Jupyter notebooks in notebooks/."""

from pathlib import Path
import nbformat as nbf

from src.config import NOTEBOOKS_DIR
from src.logger import get_logger

logger = get_logger("zippto.notebook_generator")


def _make_nb(cells: list[tuple[str, str]]) -> nbf.NotebookNode:
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    nb.cells = [
        nbf.v4.new_markdown_cell(src) if kind == "md" else nbf.v4.new_code_cell(src)
        for kind, src in cells
    ]
    return nb


def _execute_notebook_in_process(nb: nbf.NotebookNode, cwd: Path) -> nbf.NotebookNode:
    """Execute code cells in-process capturing stdout, rich reprs, and matplotlib PNGs.

    Works fully offline without requiring nbclient/nbconvert or spawning ZMQ sockets.
    """
    import ast
    import base64
    import contextlib
    import io
    import os

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    prev_cwd = Path.cwd()
    os.chdir(cwd)
    ns: dict = {"__name__": "__main__"}
    exec_count = 0

    try:
        for cell in nb.cells:
            if cell.cell_type != "code":
                continue
            exec_count += 1
            cell.execution_count = exec_count
            cell.outputs = []
            src = cell.source
            stdout_buf = io.StringIO()
            last_val = None

            plt.close("all")
            with contextlib.redirect_stdout(stdout_buf):
                tree = ast.parse(src, mode="exec")
                # Patch plt.show() so figures stay open until captured
                orig_show = plt.show
                plt.show = lambda *a, **kw: None
                try:
                    if tree.body and isinstance(tree.body[-1], ast.Expr):
                        head = ast.Module(body=tree.body[:-1], type_ignores=[])
                        tail = ast.Expression(body=tree.body[-1].value)
                        if head.body:
                            exec(compile(head, "<notebook>", "exec"), ns)
                        last_val = eval(compile(tail, "<notebook>", "eval"), ns)
                    else:
                        exec(compile(tree, "<notebook>", "exec"), ns)
                finally:
                    plt.show = orig_show

            out_text = stdout_buf.getvalue()
            if out_text:
                cell.outputs.append(
                    nbf.v4.new_output(output_type="stream", name="stdout", text=out_text)
                )

            for fignum in plt.get_fignums():
                fig = plt.figure(fignum)
                img_buf = io.BytesIO()
                fig.savefig(img_buf, format="png", bbox_inches="tight", dpi=110)
                b64 = base64.b64encode(img_buf.getvalue()).decode("ascii")
                cell.outputs.append(
                    nbf.v4.new_output(
                        output_type="display_data",
                        data={"image/png": b64, "text/plain": ["<Figure>"]},
                    )
                )
            plt.close("all")

            if last_val is not None:
                data = {"text/plain": repr(last_val)}
                if isinstance(last_val, pd.DataFrame):
                    data["text/html"] = last_val.to_html(max_rows=30)
                    data["text/plain"] = last_val.to_string(max_rows=30)
                cell.outputs.append(
                    nbf.v4.new_output(
                        output_type="execute_result",
                        execution_count=exec_count,
                        data=data,
                    )
                )
    finally:
        os.chdir(prev_cwd)
    return nb


def build_all_notebooks(execute: bool = True) -> list[Path]:
    NOTEBOOKS_DIR.mkdir(parents=True, exist_ok=True)
    specs: dict[str, list[tuple[str, str]]] = {
        "01_data_understanding.ipynb": [
            ("md", "# 01 — Data Understanding & Schema Inspection\nZippto Night Delivery Analytics (read-only inspection of `Datasets/`)."),
            ("code", "import sys; sys.path.insert(0, '..')\nfrom src.data_loader import load_all_raw\nbundle = load_all_raw()\nfor name in ['orders', 'customers', 'stores', 'riders', 'experiment_assignment', 'cost_rider_by_hour']:\n    df = getattr(bundle, name)\n    print(f'{name:22s}: shape={df.shape}, nulls={int(df.isna().sum().sum())}')"),
            ("code", "bundle.orders['status'].value_counts()"),
            ("code", "bundle.orders['city'].value_counts()"),
            ("code", "bundle.stores.groupby(['city', 'night_enabled']).size().unstack(fill_value=0)"),
        ],
        "02_data_cleaning.ipynb": [
            ("md", "# 02 — Data Cleaning & M1 Quality Audit\nDemonstrates deduplication, UTC-to-IST conversion, test exclusion, and `-R` refund linkage."),
            ("code", "import sys; sys.path.insert(0, '..')\nimport pandas as pd\nwf = pd.read_csv('../data/outputs/m1_row_waterfall.csv')\nwf"),
            ("code", "orders = pd.read_parquet('../data/processed/orders_clean.parquet')\nprint('Delivered orders:', len(orders))\nprint('Min/Max IST:', orders['order_ts_ist'].min(), 'to', orders['order_ts_ist'].max())\nprint('Cities:', sorted(orders['city'].unique()))"),
            ("code", "refunds = pd.read_parquet('../data/processed/refunds_clean.parquet')\nprint('Refund rows:', len(refunds), '| Total refunded INR:', round(refunds['refund_amount'].sum(), 2))\nprint('Night/day boundary crossings from +6h lag:', int((refunds['is_night'] != refunds['parent_is_night']).sum()))"),
        ],
        "03_exploratory_analysis.ipynb": [
            ("md", "# 03 — Exploratory Data Analysis\nHourly demand curves, day vs night SLA, AOV, promos, and refund patterns."),
            ("code", "import sys; sys.path.insert(0, '..')\nimport duckdb\ncon = duckdb.connect('../data/processed/zippto.duckdb', read_only=True)\nhourly = con.execute('SELECT hour_ist, time_band, COUNT(*) AS orders, AVG(gmv) AS aov, 100.0*AVG(CAST(is_on_time AS INT)) AS on_time_pct FROM fct_orders_clean WHERE is_since_launch=TRUE GROUP BY hour_ist, time_band ORDER BY hour_ist').fetchdf()\ncon.close()\nhourly"),
            ("code", "import matplotlib.pyplot as plt\nfig, ax = plt.subplots(figsize=(9, 4))\ncolors = ['#ff7f0e' if b == 'Night' else '#1f77b4' for b in hourly['time_band']]\nax.bar(hourly['hour_ist'], hourly['orders'], color=colors)\nax.set_title('Hourly Order Volume Since Launch (IST)')\nax.set_xlabel('Hour (IST)'); ax.set_ylabel('Delivered Orders')\nplt.show()"),
        ],
        "04_unit_economics.ipynb": [
            ("md", "# 04 — Financial Reconciliation & Unit Economics\nCentralized margin waterfall, city profitability, break-even store-nights, and refund sensitivity."),
            ("code", "import pandas as pd\npd.read_csv('../data/outputs/ue_night_waterfall.csv')"),
            ("code", "pd.read_csv('../data/outputs/ue_city_night.csv')[['city', 'orders', 'aov', 'net_revenue_per_order', 'store_cost_per_order', 'cm_per_order', 'contribution_margin']]"),
            ("code", "pd.read_csv('../data/outputs/ue_breakeven_city.csv')"),
            ("code", "pd.read_csv('../data/outputs/ue_refund_sensitivity.csv')"),
        ],
        "05_experiment_analysis.ipynb": [
            ("md", "# 05 — Free Night Delivery Experiment Analysis (ITT)\nReliability diagnostics (SRM, balance, fidelity), hypothesis tests, power/MDE, and city heterogeneity."),
            ("code", "import pandas as pd\npd.read_csv('../data/outputs/experiment_balance.csv')"),
            ("code", "pd.read_csv('../data/outputs/experiment_summary.csv')[['metric', 'free_delivery_mean', 'control_mean', 'abs_diff', 'rel_lift_pct', 'welch_p_value', 'mwu_p_value', 'achieved_power']]"),
            ("code", "pd.read_csv('../data/outputs/experiment_proportions.csv')"),
            ("code", "pd.read_csv('../data/outputs/experiment_city_heterogeneity.csv')"),
        ],
        "06_demand_forecasting.ipynb": [
            ("md", "# 06 — Demand Forecasting & Strategic Profitability Scenarios\n14-day out-of-sample backtest, 8-week projection, and hub-consolidation scenarios."),
            ("code", "import pandas as pd\npd.read_csv('../data/outputs/forecast_backtest.csv')"),
            ("code", "pd.read_csv('../data/outputs/forecast_scenarios_8w.csv')"),
            ("code", "import matplotlib.pyplot as plt\nfc = pd.read_csv('../data/outputs/forecast_daily_night.csv')\nfc['date'] = pd.to_datetime(fc['date'])\nact = fc[fc['series_type']=='Actual']; prd = fc[fc['series_type']=='Forecast']\nplt.figure(figsize=(9, 4))\nplt.plot(act['date'], act['orders'], label='Actual')\nplt.plot(prd['date'], prd['orders'], '--', label='Forecast')\nplt.fill_between(prd['date'], prd['ci_low_95'], prd['ci_high_95'], alpha=0.2)\nplt.legend(); plt.title('Daily Night Orders: Actual vs 8-Week Forecast')\nplt.show()"),
        ],
    }

    written = []
    for fname, cells in specs.items():
        path = NOTEBOOKS_DIR / fname
        nb = _make_nb(cells)
        if execute:
            nb = _execute_notebook_in_process(nb, cwd=NOTEBOOKS_DIR)
        nbf.validate(nb)
        nbf.write(nb, str(path))
        written.append(path)
        n_out = sum(len(c.get("outputs", [])) for c in nb.cells if c.cell_type == "code")
        logger.info("Created %snotebook %s (outputs=%d)", "executed " if execute else "", path.name, n_out)
    return written


if __name__ == "__main__":
    build_all_notebooks()
