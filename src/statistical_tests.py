"""Reusable statistical testing, confidence intervals, power/MDE, and FDR utilities."""

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from src.config import RANDOM_SEED


def srm_chi_square_test(n_treat: int, n_control: int, expected_treat_share: float = 0.5) -> dict[str, Any]:
    """Sample Ratio Mismatch (SRM) chi-square goodness-of-fit test."""
    total = n_treat + n_control
    expected = np.array([total * expected_treat_share, total * (1.0 - expected_treat_share)])
    observed = np.array([n_treat, n_control])
    chi2, p_val = stats.chisquare(f_obs=observed, f_exp=expected)
    return {
        "n_treat": int(n_treat),
        "n_control": int(n_control),
        "treat_share": float(n_treat / total),
        "expected_share": float(expected_treat_share),
        "chi2_stat": float(chi2),
        "p_value": float(p_val),
        "srm_detected_alpha_001": bool(p_val < 0.01),
    }


def wilson_ci(successes: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Wilson score confidence interval for a single binomial proportion."""
    if n <= 0:
        return (0.0, 0.0)
    z = stats.norm.ppf(1.0 - alpha / 2.0)
    p = successes / n
    denom = 1.0 + z**2 / n
    center = (p + z**2 / (2.0 * n)) / denom
    margin = (z * np.sqrt((p * (1.0 - p) + z**2 / (4.0 * n)) / n)) / denom
    return (float(max(0.0, center - margin)), float(min(1.0, center + margin)))


def two_proportion_z_test(
    s_treat: int, n_treat: int, s_ctrl: int, n_ctrl: int, alpha: float = 0.05
) -> dict[str, Any]:
    """Two-sided pooled z-test for two independent proportions with Wald 95% CI."""
    p_t = s_treat / n_treat
    p_c = s_ctrl / n_ctrl
    diff = p_t - p_c
    p_pool = (s_treat + s_ctrl) / (n_treat + n_ctrl)
    se_pool = np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n_treat + 1.0 / n_ctrl))
    z_stat = diff / se_pool if se_pool > 0 else 0.0
    p_val = 2.0 * (1.0 - stats.norm.cdf(abs(z_stat)))

    se_unpooled = np.sqrt(p_t * (1.0 - p_t) / n_treat + p_c * (1.0 - p_c) / n_ctrl)
    z_crit = stats.norm.ppf(1.0 - alpha / 2.0)
    ci_low = diff - z_crit * se_unpooled
    ci_high = diff + z_crit * se_unpooled
    rel_lift_pct = 100.0 * (p_t / p_c - 1.0) if p_c > 0 else np.nan
    return {
        "treat_rate": float(p_t),
        "ctrl_rate": float(p_c),
        "abs_diff": float(diff),
        "rel_lift_pct": float(rel_lift_pct),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "z_stat": float(z_stat),
        "p_value": float(p_val),
        "significant": bool(p_val < alpha),
    }


def welch_and_nonparametric_test(
    treat: np.ndarray,
    ctrl: np.ndarray,
    alpha: float = 0.05,
    n_boot: int = 2000,
    seed: int = RANDOM_SEED,
) -> dict[str, Any]:
    """Run Welch's t-test, Mann-Whitney U, Levene variance test, and bootstrap CI."""
    t_arr = np.asarray(treat, dtype="float64")
    c_arr = np.asarray(ctrl, dtype="float64")
    m_t, m_c = float(t_arr.mean()), float(c_arr.mean())
    s_t, s_c = float(t_arr.std(ddof=1)), float(c_arr.std(ddof=1))
    n_t, n_c = len(t_arr), len(c_arr)
    diff = m_t - m_c
    rel_lift_pct = 100.0 * (m_t / m_c - 1.0) if m_c != 0 else np.nan

    # Welch t-test & Welch-Satterthwaite CI
    se = np.sqrt(s_t**2 / n_t + s_c**2 / n_c)
    t_stat, t_pval = stats.ttest_ind(t_arr, c_arr, equal_var=False)
    df_num = (s_t**2 / n_t + s_c**2 / n_c) ** 2
    df_den = ((s_t**2 / n_t) ** 2) / (n_t - 1) + ((s_c**2 / n_c) ** 2) / (n_c - 1)
    df = df_num / df_den if df_den > 0 else n_t + n_c - 2
    t_crit = stats.t.ppf(1.0 - alpha / 2.0, df)
    ci_low, ci_high = diff - t_crit * se, diff + t_crit * se

    # Mann-Whitney U & Levene variance equality test
    mwu_stat, mwu_pval = stats.mannwhitneyu(t_arr, c_arr, alternative="two-sided")
    lev_stat, lev_pval = stats.levene(t_arr, c_arr)

    # Deterministic percentile bootstrap CI for difference in means
    rng = np.random.default_rng(seed)
    boot_diffs = np.empty(n_boot, dtype="float64")
    for i in range(n_boot):
        bt = rng.choice(t_arr, size=n_t, replace=True).mean()
        bc = rng.choice(c_arr, size=n_c, replace=True).mean()
        boot_diffs[i] = bt - bc
    boot_ci_low, boot_ci_high = np.percentile(boot_diffs, [100.0 * alpha / 2.0, 100.0 * (1.0 - alpha / 2.0)])

    # Post-hoc MDE (80% power, two-sided alpha=0.05) & achieved power
    z_alpha = stats.norm.ppf(1.0 - alpha / 2.0)
    z_beta = stats.norm.ppf(0.80)
    mde_abs = (z_alpha + z_beta) * se
    mde_rel_pct = 100.0 * mde_abs / abs(m_c) if m_c != 0 else np.nan
    power = 1.0 - stats.norm.cdf(z_alpha - abs(diff) / se) if se > 0 else 1.0

    # Assumption diagnostics
    skew_t = float(stats.skew(t_arr)) if s_t > 0 else 0.0
    skew_c = float(stats.skew(c_arr)) if s_c > 0 else 0.0
    zero_share_t = float(np.mean(t_arr == 0))
    zero_share_c = float(np.mean(c_arr == 0))
    pooled_sd = np.sqrt(((n_t - 1) * s_t**2 + (n_c - 1) * s_c**2) / (n_t + n_c - 2))
    cohens_d = diff / pooled_sd if pooled_sd > 0 else 0.0

    return {
        "treat_mean": m_t,
        "ctrl_mean": m_c,
        "treat_std": s_t,
        "ctrl_std": s_c,
        "abs_diff": float(diff),
        "rel_lift_pct": float(rel_lift_pct),
        "welch_ci_low": float(ci_low),
        "welch_ci_high": float(ci_high),
        "boot_ci_low": float(boot_ci_low),
        "boot_ci_high": float(boot_ci_high),
        "welch_t_stat": float(t_stat),
        "welch_p_value": float(t_pval),
        "mwu_stat": float(mwu_stat),
        "mwu_p_value": float(mwu_pval),
        "levene_p_value": float(lev_pval),
        "cohens_d": float(cohens_d),
        "mde_abs_80pct": float(mde_abs),
        "mde_rel_pct_80pct": float(mde_rel_pct),
        "achieved_power": float(power),
        "skew_treat": skew_t,
        "skew_ctrl": skew_c,
        "zero_share_treat": zero_share_t,
        "zero_share_ctrl": zero_share_c,
        "significant_alpha_005": bool(t_pval < alpha),
    }


def benjamini_hochberg_adjust(p_values: list[float]) -> list[float]:
    """Compute Benjamini-Hochberg FDR-adjusted q-values."""
    m = len(p_values)
    if m == 0:
        return []
    order = np.argsort(p_values)
    ranked = np.asarray(p_values, dtype="float64")[order]
    q = np.empty(m, dtype="float64")
    running_min = 1.0
    for i in range(m - 1, -1, -1):
        rank = i + 1
        val = ranked[i] * m / rank
        running_min = min(running_min, val)
        q[i] = running_min
    out = np.empty(m, dtype="float64")
    out[order] = q
    return [float(x) for x in out]
