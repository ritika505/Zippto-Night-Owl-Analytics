"""Reusable Python-vs-DuckDB SQL parity validation framework (Phase 4+).

Enforces:
- Exact equality (diff == 0) for integer counts
- Floating-point tolerance (abs(diff) <= FLOAT_TOLERANCE) for monetary & % metrics
Raises AssertionError on any failed check.
"""

from dataclasses import dataclass
from typing import Any

import pandas as pd

from src.config import (
    FLOAT_TOLERANCE,
    INT_TOLERANCE,
    VALIDATION_REPORT_CSV_PATH,
    VALIDATION_REPORT_MD_PATH,
    ensure_directories,
)
from src.logger import get_logger

logger = get_logger("zippto.validation")


@dataclass(frozen=True)
class ParityCheck:
    """Result of a single Python-vs-SQL metric comparison."""

    metric_name: str
    python_result: float | int | str
    sql_result: float | int | str
    difference: float | int | str
    tolerance: float | int | str
    status: str


class ParityValidator:
    """Accumulates and asserts exact Python-vs-DuckDB metric comparisons."""

    def __init__(self, float_tolerance: float = FLOAT_TOLERANCE, int_tolerance: int = INT_TOLERANCE) -> None:
        self.float_tolerance = float_tolerance
        self.int_tolerance = int_tolerance
        self.checks: list[ParityCheck] = []

    def check_int(self, metric_name: str, python_val: int, sql_val: int) -> ParityCheck:
        py_i = int(python_val)
        sq_i = int(sql_val)
        diff = abs(py_i - sq_i)
        status = "PASS" if diff <= self.int_tolerance else "FAIL"
        item = ParityCheck(metric_name, py_i, sq_i, diff, self.int_tolerance, status)
        self.checks.append(item)
        if status != "PASS":
            msg = f"INT PARITY FAIL [{metric_name}]: python={py_i}, sql={sq_i}, diff={diff}"
            logger.error(msg)
            raise AssertionError(msg)
        return item

    def check_float(
        self,
        metric_name: str,
        python_val: float,
        sql_val: float,
        tolerance: float | None = None,
    ) -> ParityCheck:
        tol = self.float_tolerance if tolerance is None else tolerance
        py_f = float(python_val)
        sq_f = float(sql_val)
        diff = abs(py_f - sq_f)
        status = "PASS" if diff <= tol else "FAIL"
        item = ParityCheck(metric_name, py_f, sq_f, diff, tol, status)
        self.checks.append(item)
        if status != "PASS":
            msg = (
                f"FLOAT PARITY FAIL [{metric_name}]: "
                f"python={py_f:.6f}, sql={sq_f:.6f}, diff={diff:.8f} > tol={tol}"
            )
            logger.error(msg)
            raise AssertionError(msg)
        return item

    def check_str(self, metric_name: str, python_val: Any, sql_val: Any) -> ParityCheck:
        py_s = str(python_val)
        sq_s = str(sql_val)
        status = "PASS" if py_s == sq_s else "FAIL"
        diff = "0" if status == "PASS" else f"{py_s} != {sq_s}"
        item = ParityCheck(metric_name, py_s, sq_s, diff, "exact", status)
        self.checks.append(item)
        if status != "PASS":
            msg = f"STR PARITY FAIL [{metric_name}]: python={py_s!r}, sql={sq_s!r}"
            logger.error(msg)
            raise AssertionError(msg)
        return item

    def to_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "Metric Name": c.metric_name,
                    "Python Result": c.python_result,
                    "SQL Result": c.sql_result,
                    "Difference": c.difference,
                    "Tolerance": c.tolerance,
                    "Validation Status": c.status,
                }
                for c in self.checks
            ]
        )

    def write_report(
        self,
        md_path=VALIDATION_REPORT_MD_PATH,
        csv_path=VALIDATION_REPORT_CSV_PATH,
        append: bool = False,
    ) -> pd.DataFrame:
        """Persist validation report as both CSV and Markdown table."""
        ensure_directories()
        new_df = self.to_dataframe()
        if append and csv_path.exists():
            existing = pd.read_csv(csv_path)
            # Replace duplicate metric names cleanly so re-runs stay idempotent
            combined = pd.concat(
                [existing[~existing["Metric Name"].isin(new_df["Metric Name"])], new_df],
                ignore_index=True,
            )
        else:
            combined = new_df

        combined.to_csv(csv_path, index=False)

        def _fmt(v: Any) -> str:
            if isinstance(v, float):
                if abs(v) < 1e-4 and v != 0:
                    return f"{v:.2e}"
                return f"{v:,.4f}"
            if isinstance(v, int):
                return f"{v:,}"
            return str(v)

        n_pass = int((combined["Validation Status"] == "PASS").sum())
        n_total = int(len(combined))
        lines = [
            "# Python–SQL Validation Report",
            "",
            f"**Checks Passed:** {n_pass} / {n_total}  ",
            f"**Integer Tolerance:** exact (`{self.int_tolerance}`) | **Float Tolerance:** `{self.float_tolerance}`",
            "",
            "| Metric Name | Python Result | SQL Result | Difference | Validation Status |",
            "|---|---:|---:|---:|:---:|",
        ]
        for _, r in combined.iterrows():
            lines.append(
                f"| {r['Metric Name']} | {_fmt(r['Python Result'])} | {_fmt(r['SQL Result'])} "
                f"| {_fmt(r['Difference'])} | **{r['Validation Status']}** |"
            )

        md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        logger.info("Wrote Python-SQL validation report: %d/%d PASS -> %s", n_pass, n_total, md_path)
        return combined
