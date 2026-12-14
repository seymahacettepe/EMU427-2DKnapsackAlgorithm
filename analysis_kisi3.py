#!/usr/bin/env python3
"""Reproduce Section 5.3 tables, paired statistical tests and figures.

Expected project structure:
EMU427_adaptive_project/
    results_final/{raw_results.csv, summary_results.csv,
                   greedy_baseline_results.csv, convergence_results.csv}
    generated_instances/*.json

Run from the project root:
    python analysis_kisi3.py

All outputs are written to analysis_outputs/. The script does NOT rerun SA.
It analyses the existing results_final files only.
"""
from pathlib import Path
import json
import warnings

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon, spearmanr
from statsmodels.stats.multitest import multipletests

# -------------------- Paths and configuration --------------------
ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results_final"
GENERATED = ROOT / "generated_instances"
OUT = ROOT / "analysis_outputs"
OUT.mkdir(exist_ok=True)

RAW_FILE = RESULTS / "raw_results.csv"
SUMMARY_FILE = RESULTS / "summary_results.csv"
GREEDY_FILE = RESULTS / "greedy_baseline_results.csv"
CONV_FILE = RESULTS / "convergence_results.csv"

METHODS = [
    "Random + Add/Remove",
    "Random + Add/Remove/Swap",
    "Greedy + Add/Remove",
    "Greedy + Add/Remove/Swap",
    "Greedy + ARS + Adaptive Temperature (A)",
    "Greedy + ARS + A + Bottleneck Swap (B)",
]
SHORT = ["1 Random + A/R", "2 Random + ARS", "3 Greedy + A/R",
         "4 Greedy + ARS", "5 Adaptive T (A)", "6 Bottleneck (B)"]
INSTANCES = ([f"WEING{i}" for i in range(1, 9)]
             + [f"SMALL_{i}" for i in range(1, 5)]
             + [f"MEDIUM_{i}" for i in range(1, 5)]
             + [f"LARGE_{i}" for i in range(1, 5)])
GROUPS = {
    "WEING1-6 (n=28)": [f"WEING{i}" for i in range(1, 7)],
    "SMALL (n=50)": [f"SMALL_{i}" for i in range(1, 5)],
    "WEING7-8 (n=105)": ["WEING7", "WEING8"],
    "MEDIUM (n=250)": [f"MEDIUM_{i}" for i in range(1, 5)],
    "LARGE (n=500)": [f"LARGE_{i}" for i in range(1, 5)],
    "All 20 instances": INSTANCES,
}

# -------------------- Load and validate source data --------------------
for path in (RAW_FILE, SUMMARY_FILE, GREEDY_FILE, CONV_FILE):
    if not path.exists():
        raise FileNotFoundError(
            f"Missing {path}. Extract the project ZIP and place this script "
            "in the EMU427_adaptive_project folder."
        )

raw = pd.read_csv(RAW_FILE)
summary = pd.read_csv(SUMMARY_FILE)
greedy = pd.read_csv(GREEDY_FILE)
conv = pd.read_csv(CONV_FILE)

required_raw = {"instance", "method", "seed", "best_profit", "optimal",
                "gap_percent", "runtime_seconds", "total_moves",
                "infeasible_moves", "accepted_moves", "rejected_moves"}
missing = required_raw - set(raw.columns)
if missing:
    raise ValueError(f"raw_results.csv is missing columns: {sorted(missing)}")

found_methods = set(raw["method"].dropna().unique())
missing_methods = set(METHODS) - found_methods
if missing_methods:
    raise ValueError(f"Expected configurations not found in raw_results.csv: {sorted(missing_methods)}")

if raw["instance"].nunique() != 20:
    warnings.warn(f"Expected 20 instances; found {raw['instance'].nunique()}.")
if len(raw) != 1200:
    warnings.warn(f"Expected 1,200 runs; found {len(raw)}.")
if not raw["feasible"].all() if "feasible" in raw.columns else False:
    raise ValueError("At least one run is marked infeasible.")

# Instance-level metrics: average over the ten seeds for each instance/config.
instance_metrics = (
    raw.groupby(["instance", "method"], as_index=False)
       .agg(best_profit=("best_profit", "max"),
            mean_profit=("best_profit", "mean"),
            std_profit=("best_profit", "std"),
            mean_gap_percent=("gap_percent", "mean"),
            mean_runtime_seconds=("runtime_seconds", "mean"),
            optimum_hits=("best_profit", lambda x: 0))
)
# Count optimum hits from run-level rows, not from the maximum profit.
hits = (raw.assign(optimum_hit=raw["best_profit"] == raw["optimal"])
          .groupby(["instance", "method"], as_index=False)
          .agg(optimum_hits=("optimum_hit", "sum")))
instance_metrics = instance_metrics.drop(columns="optimum_hits").merge(
    hits, on=["instance", "method"], how="left")

# -------------------- Table 12: mean gap by instance group --------------------
wide_gaps = instance_metrics.pivot(index="instance", columns="method",
                                    values="mean_gap_percent")
greedy_gap = greedy.set_index("instance")["gap_percent"]
rows = []
for group_name, group_instances in GROUPS.items():
    row = {"Instance group": group_name, "No. of instances": len(group_instances),
           "Greedy": greedy_gap.reindex(group_instances).mean()}
    for i, method in enumerate(METHODS, start=1):
        row[f"Configuration {i}"] = wide_gaps[method].reindex(group_instances).mean()
    rows.append(row)
table12 = pd.DataFrame(rows)
table12.to_csv(OUT / "Table_12_Group_Gaps.csv", index=False, float_format="%.6f")

# -------------------- Table 13: overall run-level performance --------------------
rows = []
for i, method in enumerate(METHODS, start=1):
    d = raw.loc[raw.method == method].copy()
    total_moves = d["total_moves"].sum()
    rows.append({
        "Configuration": i,
        "Method": method,
        "Mean gap (%)": d["gap_percent"].mean(),
        "Mean runtime (s)": d["runtime_seconds"].mean(),
        "Optimum hits (of 200)": int((d["best_profit"] == d["optimal"]).sum()),
        "Rejection rate (%)": d["rejected_moves"].sum() / total_moves * 100,
        "Infeasible moves (%)": d["infeasible_moves"].sum() / total_moves * 100,
        "Accepted moves (%)": d["accepted_moves"].sum() / total_moves * 100,
    })
# Deterministic greedy baseline is reported separately and has no SA move/time metrics.
g = greedy.copy()
rows.append({
    "Configuration": "G", "Method": "Greedy baseline",
    "Mean gap (%)": g["gap_percent"].mean(),
    "Mean runtime (s)": np.nan,
    "Optimum hits (of 200)": np.nan,
    "Rejection rate (%)": np.nan,
    "Infeasible moves (%)": np.nan,
    "Accepted moves (%)": np.nan,
})
table13 = pd.DataFrame(rows)
table13.to_csv(OUT / "Table_13_Overall_Performance.csv", index=False,
               float_format="%.6f")

# -------------------- Table 14: paired Wilcoxon tests + Holm --------------------
comparisons = [
    (2, 1, "Config. 2 vs 1: swap move, random start"),
    (4, 3, "Config. 4 vs 3: swap move, greedy start"),
    (3, 1, "Config. 3 vs 1: greedy vs random start, A/R"),
    (4, 2, "Config. 4 vs 2: greedy vs random start, ARS"),
    (5, 4, "Config. 5 vs 4: adaptive temperature (A)"),
    (6, 5, "Config. 6 vs 5: Bottleneck Swap (B)"),
]
# Compare first configuration minus second configuration.
p_values, test_rows = [], []
for first_no, second_no, label in comparisons:
    first, second = METHODS[first_no - 1], METHODS[second_no - 1]
    a = instance_metrics.loc[instance_metrics.method == first].set_index("instance")["mean_gap_percent"]
    b = instance_metrics.loc[instance_metrics.method == second].set_index("instance")["mean_gap_percent"]
    diff = (a - b).reindex(INSTANCES).dropna()
    nonzero = diff[diff != 0]
    if len(nonzero) == 0:
        statistic, p = 0.0, 1.0
    else:
        result = wilcoxon(diff, alternative="two-sided", zero_method="wilcox",
                          correction=False, method="exact")
        statistic, p = float(result.statistic), float(result.pvalue)
    p_values.append(p)
    test_rows.append({
        "Comparison": label,
        "Mean gap difference (pp)": diff.mean(),
        "Better / worse / equal": f"{int((diff < 0).sum())} / {int((diff > 0).sum())} / {int((diff == 0).sum())}",
        "Wilcoxon statistic": statistic,
        "p-value": p,
        "Non-zero pairs": int((diff != 0).sum()),
    })
_, holm_p, _, _ = multipletests(p_values, alpha=0.05, method="holm")
for row, adjusted in zip(test_rows, holm_p):
    row["Holm-adjusted p-value"] = float(adjusted)
table14 = pd.DataFrame(test_rows)
table14.to_csv(OUT / "Table_14_Wilcoxon_Holm.csv", index=False,
               float_format="%.10g")

# -------------------- Appendix A1: per-instance/configuration results --------------------
appendix = instance_metrics.copy()
appendix["Configuration"] = appendix["method"].map({m: i for i, m in enumerate(METHODS, start=1)})
appendix = appendix.rename(columns={
    "instance": "Instance", "best_profit": "Best profit",
    "mean_profit": "Mean profit", "std_profit": "Std. dev.",
    "mean_gap_percent": "Gap (%)", "mean_runtime_seconds": "Time (s)",
    "optimum_hits": "Optimum hits (of 10)",
})
appendix = appendix[["Instance", "Configuration", "Best profit", "Mean profit",
                     "Std. dev.", "Gap (%)", "Time (s)", "Optimum hits (of 10)"]]
# Add the deterministic greedy row for each instance.
greedy_rows = pd.DataFrame({
    "Instance": greedy["instance"], "Configuration": "G",
    "Best profit": greedy["greedy_profit"], "Mean profit": greedy["greedy_profit"],
    "Std. dev.": 0.0, "Gap (%)": greedy["gap_percent"], "Time (s)": np.nan,
    "Optimum hits (of 10)": np.nan,
})
appendix = pd.concat([appendix, greedy_rows], ignore_index=True)
appendix.to_csv(OUT / "Appendix_A1_Per_Instance.csv", index=False,
                float_format="%.6f")

# -------------------- Figures for current report numbering --------------------
# Figure 5: greedy baseline and Configurations 4-6 by instance.
bar_methods = METHODS[3:6]
bar_labels = ["Greedy baseline", "4 Greedy + ARS", "5 Adaptive T (A)", "6 Bottleneck (B)"]
bar_values = []
for inst in INSTANCES:
    gg = greedy.loc[greedy.instance == inst, "gap_percent"]
    vals = [float(gg.iloc[0])]
    for method in bar_methods:
        vals.append(float(raw.loc[(raw.instance == inst) & (raw.method == method), "gap_percent"].mean()))
    bar_values.append(vals)
bar_values = np.asarray(bar_values)
x = np.arange(len(INSTANCES))
w = 0.19
fig, ax = plt.subplots(figsize=(13.5, 5.4), constrained_layout=True)
for j, label in enumerate(bar_labels):
    ax.bar(x + (j - 1.5) * w, bar_values[:, j], width=w, label=label)
ax.set_xticks(x)
ax.set_xticklabels([s.replace("WEING", "W").replace("SMALL", "S").replace("MEDIUM", "M").replace("LARGE", "L") for s in INSTANCES], fontsize=8)
ax.set_ylabel("Mean gap (%)")
ax.set_xlabel("Instance")
ax.set_title("Mean gap of the greedy baseline and Configurations 4–6")
ax.grid(axis="y", alpha=0.35)
ax.legend(ncol=4, fontsize=8)
fig.savefig(OUT / "Figure_5_Instance_Gaps.png", dpi=300, bbox_inches="tight")
plt.close(fig)

# Mean best-so-far gap by instance/method/temperature level.
optimum = raw.groupby("instance")["optimal"].first().to_dict()
conv["gap_percent"] = conv.apply(
    lambda r: max(0.0, (optimum[r.instance] - r.best_profit) / optimum[r.instance] * 100.0), axis=1)
mean_curves = (conv.groupby(["instance", "method", "temperature_level"], as_index=False)
                   .agg(gap_percent=("gap_percent", "mean")))
mean_curves["evaluations_thousands"] = (mean_curves["temperature_level"] + 1) * 100 / 1000.0
mean_curves["plot_gap"] = mean_curves["gap_percent"].clip(lower=0.005)

# Figure 6: selected convergence curves.
selected = ["WEING2", "SMALL_1", "MEDIUM_2", "LARGE_1"]
fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.0))
for idx, (ax, inst) in enumerate(zip(axes.flat, selected)):
    for j, method in enumerate(METHODS):
        d = mean_curves[(mean_curves.instance == inst) & (mean_curves.method == method)]
        if not d.empty:
            ax.plot(d.evaluations_thousands, d.plot_gap, label=SHORT[j], linewidth=1.25)
    gr = greedy.loc[greedy.instance == inst, "gap_percent"]
    if not gr.empty:
        ax.axhline(max(float(gr.iloc[0]), 0.005), color="black", linestyle=":", linewidth=1, label="Greedy baseline")
    ax.set_title(inst)
    ax.set_yscale("log")
    ax.set_xlim(left=0, right=22.5)
    ax.set_ylim(0.003, 200)
    ax.grid(True, which="major", alpha=0.35)
    if idx % 2 == 0:
        ax.set_ylabel("Mean best-so-far gap (%)")
    if idx // 2 == 1:
        ax.set_xlabel("Evaluations (thousands)")
handles, labels = axes.flat[0].get_legend_handles_labels()
fig.legend(handles, labels, loc="lower center", ncol=4, fontsize=8, bbox_to_anchor=(0.5, -0.01))
fig.suptitle("Convergence of the six configurations", y=1.01)
fig.tight_layout(rect=[0, 0.08, 1, 0.98])
fig.savefig(OUT / "Figure_6_Selected_Convergence.png", dpi=300, bbox_inches="tight")
plt.close(fig)

# Figure 7: capacity tightness versus mean gap, split into the three size panels
# used in the report (SMALL, MEDIUM and LARGE).
generated_instances = [f"{size}_{i}" for size in ("SMALL", "MEDIUM", "LARGE") for i in range(1, 5)]
tightness = {}
for inst in generated_instances:
    path = GENERATED / f"{inst}.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing generated instance file: {path}")
    obj = json.loads(path.read_text(encoding="utf-8"))
    weights = obj.get("weights", obj.get("resources"))
    capacities = obj.get("capacities", obj.get("capacity"))
    if weights is None or capacities is None:
        weights = obj.get("resource_consumption", obj.get("a"))
        capacities = obj.get("capacity", obj.get("b"))
    weights = np.asarray(weights, dtype=float)
    capacities = np.asarray(capacities, dtype=float)
    if weights.ndim != 2:
        raise ValueError(f"Unexpected weights shape in {path}: {weights.shape}")
    totals = weights.sum(axis=1) if weights.shape[0] == 2 else weights.sum(axis=0)
    tightness[inst] = float(np.mean(capacities / totals))

plot_specs = [
    ("Greedy baseline", None, "Greedy baseline"),
    ("Configuration 4", METHODS[3], "Config. 4"),
    ("Configuration 5 (A)", METHODS[4], "Config. 5 (A)"),
    ("Configuration 6 (B)", METHODS[5], "Config. 6 (B)"),
]
size_groups = [("SMALL", 50), ("MEDIUM", 250), ("LARGE", 500)]
fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.4), sharey=True)
for ax, (size, n_items) in zip(axes, size_groups):
    group_instances = [f"{size}_{i}" for i in range(1, 5)]
    for label, method, legend_label in plot_specs:
        xs, ys = [], []
        for inst in group_instances:
            xs.append(tightness[inst])
            if method is None:
                value = float(greedy.loc[greedy.instance == inst, "gap_percent"].iloc[0])
            else:
                value = float(raw.loc[(raw.instance == inst) & (raw.method == method), "gap_percent"].mean())
            ys.append(value)
        ax.plot(xs, ys, marker="o", linewidth=1.25, markersize=4, label=legend_label)
    ax.set_title(f"{size} (n = {n_items})")
    ax.set_xlabel("Tightness ratio")
    ax.set_xticks([0.3, 0.5, 0.7, 0.8])
    ax.grid(True, alpha=0.3)
axes[0].set_ylabel("Mean gap (%)")
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False,
           bbox_to_anchor=(0.5, 1.02), fontsize=8)
fig.tight_layout(rect=[0, 0, 1, 0.90])
fig.savefig(OUT / "Figure_7_Tightness_Gap.png", dpi=300, bbox_inches="tight")
plt.close(fig)

# Spearman correlations reported in Section 5.3.4, calculated across all 12
# generated instances (four tightness levels for each of three sizes).
correlation_rows = []
all_tightness = [tightness[inst] for inst in generated_instances]
for label, method in [("Greedy baseline", None), ("Configuration 4", METHODS[3]),
                      ("Configuration 5 (A)", METHODS[4]),
                      ("Configuration 6 (B)", METHODS[5])]:
    if method is None:
        values = [float(greedy.loc[greedy.instance == inst, "gap_percent"].iloc[0])
                  for inst in generated_instances]
    else:
        values = [float(raw.loc[(raw.instance == inst) & (raw.method == method), "gap_percent"].mean())
                  for inst in generated_instances]
    rho, p_value = spearmanr(all_tightness, values)
    correlation_rows.append({"Series": label, "Spearman rho": rho, "p-value": p_value,
                             "Number of generated instances": len(generated_instances)})
correlations = pd.DataFrame(correlation_rows)
correlations.to_csv(OUT / "Tightness_Spearman_Correlations.csv", index=False,
                    float_format="%.10g")

# Appendix Figure A1: convergence panels for all 20 instances.
fig, axes = plt.subplots(5, 4, figsize=(14, 17))
for idx, inst in enumerate(INSTANCES):
    ax = axes.flat[idx]
    for j, method in enumerate(METHODS):
        d = mean_curves[(mean_curves.instance == inst) & (mean_curves.method == method)]
        if not d.empty:
            ax.plot(d.evaluations_thousands, d.plot_gap, label=SHORT[j], linewidth=0.9)
    gr = greedy.loc[greedy.instance == inst, "gap_percent"]
    if not gr.empty:
        ax.axhline(max(float(gr.iloc[0]), 0.005), color="black", linestyle=":", linewidth=0.7)
    ax.set_title(inst, fontsize=8)
    ax.set_yscale("log")
    ax.set_xlim(0, 22.5)
    ax.set_ylim(0.003, 200)
    ax.grid(True, which="major", alpha=0.3)
    if idx % 4 == 0:
        ax.set_ylabel("Gap (%)", fontsize=7)
    if idx // 4 == 4:
        ax.set_xlabel("Evaluations (thousands)", fontsize=7)
handles, labels = axes.flat[0].get_legend_handles_labels()
fig.legend(handles, labels, loc="lower center", ncol=4, fontsize=8, bbox_to_anchor=(0.5, 0.005))
fig.suptitle("Convergence curves for all 20 instances", y=0.995)
fig.tight_layout(rect=[0, 0.035, 1, 0.98])
fig.savefig(OUT / "Figure_A1_All_Instance_Convergence.png", dpi=300, bbox_inches="tight")
plt.close(fig)

# -------------------- Console summary and reproducibility checks --------------------
print("\nAnalysis completed. Existing experiment results were analysed; SA was NOT rerun.")
print(f"Runs: {len(raw)} | Instances: {raw.instance.nunique()} | Configurations: {raw.method.nunique()}")
print("\nTable 12 – mean gap by group (%):")
print(table12.round(3).to_string(index=False))
print("\nTable 13 – overall performance:")
print(table13.round(3).to_string(index=False))
print("\nTable 14 – paired Wilcoxon tests with Holm correction:")
print(table14.round(4).to_string(index=False))
print("\nSpearman correlations for Section 5.3.4:")
print(correlations.round(4).to_string(index=False))
print(f"\nAll tables and figures saved in: {OUT}")
print("Files:")
for p in sorted(OUT.iterdir()):
    print(" -", p.name)
