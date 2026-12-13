"""
Paired Wilcoxon analysis for the P=5 vs P=10 bottleneck candidate-pool experiments.

Primary analysis:
    1. Average gap_percent over the 10 seeds within each instance.
    2. Apply a two-sided paired Wilcoxon signed-rank test to the 20 instance means.

Secondary analysis:
    Apply the test to all 200 instance-seed pairs. Treat this as supplementary because
    runs within the same instance are not independent experimental instances.

Example:
    python wilcoxon_analysis.py --p5 results_P5_clean/raw_results.csv \
        --p10 results_P10_clean/raw_results.csv

Requires pandas, scipy:
    pip install pandas scipy
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from scipy.stats import wilcoxon


KEYS = ["instance", "seed"]
REQUIRED_COLUMNS = {"instance", "seed", "gap_percent"}


def load_results(path: str, label: str) -> pd.DataFrame:
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"{label} file not found: {file_path}")

    df = pd.read_csv(file_path)
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"{label} CSV is missing columns: {sorted(missing)}")

    df = df[KEYS + ["gap_percent"]].copy()
    df["instance"] = df["instance"].astype(str)
    df["seed"] = pd.to_numeric(df["seed"], errors="raise").astype(int)
    df["gap_percent"] = pd.to_numeric(df["gap_percent"], errors="raise")

    if df.duplicated(KEYS).any():
        duplicates = df.loc[df.duplicated(KEYS, keep=False), KEYS]
        raise ValueError(
            f"{label} contains duplicate instance-seed rows:\n"
            f"{duplicates.to_string(index=False)}"
        )

    if df["gap_percent"].isna().any():
        raise ValueError(f"{label} contains missing gap_percent values.")

    return df


def run_test(x, y, label: str) -> None:
    """Run a two-sided paired Wilcoxon test and print interpretable summaries."""
    differences = x - y  # Negative means P=5 has a lower (better) gap.
    nonzero = differences[differences != 0]

    print(f"\n{label}")
    print("-" * len(label))
    print(f"Paired observations: {len(differences)}")
    print(f"Non-zero paired differences: {len(nonzero)}")
    print(f"P=5 mean gap: {x.mean():.6f}%")
    print(f"P=10 mean gap: {y.mean():.6f}%")
    print(f"Mean paired difference (P5 - P10): {differences.mean():.6f} pp")
    print(f"Median paired difference (P5 - P10): {differences.median():.6f} pp")

    if len(nonzero) == 0:
        print("All paired differences are zero; Wilcoxon test is not informative.")
        return

    result = wilcoxon(
        x,
        y,
        alternative="two-sided",
        zero_method="wilcox",
        method="auto",
    )
    print(f"Wilcoxon statistic: {result.statistic:.6f}")
    print(f"Two-sided p-value: {result.pvalue:.6g}")
    print("Decision at alpha=0.05:", 
          "Reject H0 (statistically significant difference)."
          if result.pvalue < 0.05
          else "Do not reject H0 (no statistically significant difference detected).")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare P=5 and P=10 using paired Wilcoxon signed-rank tests."
    )
    parser.add_argument("--p5", required=True, help="Path to the P=5 raw_results.csv")
    parser.add_argument("--p10", required=True, help="Path to the P=10 raw_results.csv")
    args = parser.parse_args()

    p5 = load_results(args.p5, "P=5")
    p10 = load_results(args.p10, "P=10")

    merged = p5.merge(
        p10,
        on=KEYS,
        how="outer",
        suffixes=("_p5", "_p10"),
        indicator=True,
        validate="one_to_one",
    )

    unmatched = merged.loc[merged["_merge"] != "both", KEYS + ["_merge"]]
    if not unmatched.empty:
        raise ValueError(
            "P=5 and P=10 do not contain identical instance-seed pairs. "
            "Resolve the mismatch before testing:\n"
            + unmatched.to_string(index=False)
        )

    merged = merged.sort_values(KEYS).reset_index(drop=True)
    print("Matched experiment data")
    print("-----------------------")
    print(f"P=5 rows: {len(p5)}")
    print(f"P=10 rows: {len(p10)}")
    print(f"Matched instance-seed pairs: {len(merged)}")
    print(f"Instances: {merged['instance'].nunique()}")
    print(f"Seeds per instance (expected 10):")
    print(merged.groupby("instance").size().value_counts().sort_index().to_string())

    # Primary analysis: one paired observation per benchmark instance.
    instance_means = (
        merged.groupby("instance", as_index=False)
        .agg(gap_p5=("gap_percent_p5", "mean"),
             gap_p10=("gap_percent_p10", "mean"))
        .sort_values("instance")
    )
    run_test(
        instance_means["gap_p5"],
        instance_means["gap_p10"],
        "PRIMARY: paired test on 20 instance-level mean gaps",
    )

    # Supplementary analysis: paired runs using the same instance and seed.
    run_test(
        merged["gap_percent_p5"],
        merged["gap_percent_p10"],
        "SUPPLEMENTARY: paired test on all instance-seed runs",
    )

    print("\nInterpretation note")
    print("-------------------")
    print(
        "Use the instance-level test as the primary inferential result in the report. "
        "The 200-run test is supplementary because the 10 seeds belonging to one "
        "instance do not represent 10 independent benchmark instances. A p-value "
        "above 0.05 means the test did not detect a statistically significant "
        "difference; it does not prove that the methods are equivalent."
    )


if __name__ == "__main__":
    main()
