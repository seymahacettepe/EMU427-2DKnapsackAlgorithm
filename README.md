# EMU427 – 2D Multidimensional 0-1 Knapsack

## Project overview

This project studies the two-dimensional Multidimensional 0-1 Knapsack Problem (2D-MKP) using Simulated Annealing (SA). Each project is either selected or not selected. The objective is to maximize total profit while satisfying both resource-capacity constraints.

The repository includes the main experiment implementation, benchmark and synthetic instances, experiment outputs, verification and tuning materials, an earlier standalone heuristic implementation, and a reproducible statistical comparison script for the P=5 and P=10 candidate-pool settings.

## Repository structure

```text
.
├── data/
│   └── mknap2.txt
├── generated_instances/
├── results_final/
├── results_P5/
├── results_P10/
├── tuning/
├── verification/
├── EMU427_Heuristic_Implementation_3.py
├── generate_instances.py
├── interaction_data.xlsx
├── main.py
├── analysis_kisi3.py
├── README.md
├── sensitivity_data.xlsx
├── tests.py
├── UPDATE_NOTES.txt
└── wilcoxon_analysis.py
```

### Main files and folders

- `main.py`: Main Simulated Annealing implementation used for the six experiment configurations and the final experiment workflow.
- `EMU427_Heuristic_Implementation_3.py`: A separate, earlier standalone implementation shared by a team member. It contains WEING data-reading, solution feasibility and objective calculations, randomized initial-solution construction, Add/Remove and Add/Remove/Swap neighborhoods, a basic Simulated Annealing implementation, and preliminary experiment/greedy routines. It is retained as a supplementary implementation reference; use `main.py` for the project's main experiments and reported configurations.
- `data/mknap2.txt`: Source file for the WEING benchmark instances (WEING1–WEING8).
- `generated_instances/`: Twelve deterministic synthetic 2D-MKP instances: SMALL_1–4, MEDIUM_1–4, and LARGE_1–4.
- `generate_instances.py`: Generates the synthetic instances using fixed seeds 1001–1012 and the project's defined tightness settings.
- `tests.py`: Feasibility and reproducibility tests for the main implementation.
- `results_final/`: Results of the original experiment (20 instances × 6 configurations × 10 seeds; 1,200 SA runs).
- `results_P5/` and `results_P10/`: Results for the Bottleneck Swap candidate-pool comparison (20 instances × 10 seeds; 200 runs per setting).
- `verification/`: Records supporting independent verification of the synthetic-instance optimal objective values.
- `tuning/`: Supplementary parameter-tuning materials, including the tuning guide, plots, figure data, archived raw results, source archives, and validation notebook.
- `sensitivity_data.xlsx` and `interaction_data.xlsx`: Spreadsheet data files for parameter sensitivity and interaction analyses.
- `UPDATE_NOTES.txt`: Project update notes.
- `wilcoxon_analysis.py`: Reproducible paired Wilcoxon signed-rank analysis comparing the P=5 and P=10 raw experiment results.
- `analysis_kisi3.py`: Reproduces the Section 5.3 tables, statistical tests, and figures from the original `results_final/` experiment outputs. It does not rerun Simulated Annealing.

## Requirements

- Python 3.10 or later for the main project and tests.
- The main SA implementation and `tests.py` use the Python standard library.
- `pandas` and `scipy` are required for `wilcoxon_analysis.py`.
- `numpy`, `pandas`, `matplotlib`, `scipy`, and `statsmodels` are required for `analysis_kisi3.py`.
- SciPy is also required if the synthetic optimality verification is independently rerun.

Install the packages needed for both analysis scripts:

```bash
python -m pip install numpy pandas matplotlib scipy statsmodels
```

## Generate synthetic instances

Run from the project root:

```bash
python generate_instances.py
```

This recreates the twelve synthetic instances using the fixed generation seeds and tightness values. The generator stores the corresponding instance data in `generated_instances/`.

## Run tests

```bash
python tests.py
```

## Run a quick smoke test

```bash
python main.py --runs 1 --instances WEING1 SMALL_1 --iterations-per-temperature 10 --output-dir results_test
```

## Run all six main experiment configurations

```bash
python main.py --runs 10 --seed-start 0 --output-dir results_new
```

## Run selected configurations

The six configuration names are:

- `Random + Add/Remove`
- `Random + Add/Remove/Swap`
- `Greedy + Add/Remove`
- `Greedy + Add/Remove/Swap`
- `Greedy + ARS + Adaptive Temperature (A)`
- `Greedy + ARS + A + Bottleneck Swap (B)`

Example:

```bash
python main.py --runs 10 --configs "Greedy + ARS + Adaptive Temperature (A)" "Greedy + ARS + A + Bottleneck Swap (B)" --output-dir results_contributions
```

For the complete list of command-line options:

```bash
python main.py --help
```

Important options include `--runs`, `--seed-start`, `--instances`, `--configs`, `--initial-temperature`, `--target-acceptance`, `--cooling-rate`, `--min-temperature`, `--min-temperature-ratio`, `--iterations-per-temperature`, `--temperature-samples`, `--bottleneck-pool`, and `--output-dir`.

## Main algorithm contributions

### Adaptive initial temperature (A)

For adaptive configuration A, the initial temperature is estimated from sampled feasible worsening moves at the initial solution:

```text
T0 = -mean(losses) / ln(target_acceptance)
```

The stopping threshold is set as:

```text
Tmin = T0 * min_temperature_ratio
```

If no worsening move is found in the calibration sample, the implementation uses a positive fallback temperature of 1.0.

### Bottleneck-aware swap selection (B)

Contribution B retains the complete Add/Remove/Swap (ARS) neighborhood. Add and remove moves remain available. Only the incoming-project selection rule changes when the selected move is a swap.

After selecting the outgoing project, the method evaluates the residual resource capacities, identifies feasible incoming projects, ranks candidates according to their normalized use of the residual capacities, and samples uniformly from the top `candidate_pool` candidates. Thus, B is a swap-candidate selection rule embedded in ARS; it is not a separate swap-only neighborhood or a multi-item refill operator.

## P=5 versus P=10: Wilcoxon analysis

The script `wilcoxon_analysis.py` performs a paired, two-sided Wilcoxon signed-rank test using the `gap_percent` column from the two raw-results CSV files.

Run it from the project root:

```bash
python wilcoxon_analysis.py --p5 results_P5/raw_results.csv --p10 results_P10/raw_results.csv
```

If the experiment outputs are stored in different folders, provide their corresponding paths:

```bash
python wilcoxon_analysis.py --p5 results_P5_clean/raw_results.csv --p10 results_P10_clean/raw_results.csv
```

The script matches observations by `instance` and `seed` and checks that the two files contain the same unique pairs before running the tests. It reports:

1. **Primary analysis:** the paired test on the mean gap for each instance (one observation per instance).
2. **Supplementary analysis:** the paired test on all matched instance-seed runs.

The instance-level analysis should be treated as the primary inferential comparison because the ten runs within an instance are repeated runs on the same benchmark instance. The run-level analysis is supplementary. A p-value below 0.05 indicates a statistically significant difference at the 5% level; a p-value at or above 0.05 means that the test did not detect a statistically significant difference. It does not establish that the two settings are equivalent.

The script requires `pandas` and `scipy`. It does not modify the original experiment CSV files.

## Reproduce Section 5.3 analysis

The script `analysis_kisi3.py` regenerates the tables, paired statistical tests, and figures used in Section 5.3 and the corresponding appendix. It analyses the existing experiment results only; **it does not rerun Simulated Annealing**.

Run the script from the repository root:

```bash
python analysis_kisi3.py
```

The script requires the following files in their standard locations:

- `results_final/raw_results.csv`
- `results_final/summary_results.csv`
- `results_final/greedy_baseline_results.csv`
- `results_final/convergence_results.csv`
- The twelve JSON instance files in `generated_instances/` (used to calculate tightness ratios for the tightness analysis).

The script expects the original experiment structure: six configurations across 20 instances and 10 seeds (1,200 runs). It checks that all six configurations are present and issues a warning if the number of instances or runs differs from the expected values.

All generated files are saved automatically in `analysis_outputs/`:

- `Table_12_Group_Gaps.csv`: mean optimality gaps by instance group.
- `Table_13_Overall_Performance.csv`: overall performance metrics for the six configurations and greedy baseline.
- `Table_14_Wilcoxon_Holm.csv`: paired Wilcoxon signed-rank tests with Holm-adjusted p-values.
- `Appendix_A1_Per_Instance.csv`: per-instance results for each configuration and the greedy baseline.
- `Figure_5_Instance_Gaps.png`: mean gaps by instance.
- `Figure_6_Selected_Convergence.png`: convergence curves for selected instances.
- `Figure_7_Tightness_Gap.png`: tightness ratio versus mean gap for generated instances.
- `Figure_A1_All_Instance_Convergence.png`: convergence curves for all 20 instances.
- `Tightness_Spearman_Correlations.csv`: Spearman correlation results for tightness and optimality gap.

The script also prints the main tables and statistical results to the console. It does not modify the original files in `results_final/` or `generated_instances/`.

## Optimality verification and optimality gaps

The synthetic instances have independently verified optimal objective values. Verification records are retained in the `verification/` directory and the verified values are stored with the generated instance data and experiment outputs.

If the synthetic instance generator or the instance data are modified, the existing optimum values must not automatically be reused. The modified instances must be solved and verified again.

## Experiment output files

The main experiment writes output files to the directory specified by `--output-dir`. These include:

- `raw_results.csv`: one row per instance, configuration, and seed.
- `summary_results.csv`: best and mean objective values, standard deviation, mean optimality gap, and runtime.
- `greedy_baseline_results.csv`: results for the greedy constructive baseline.
- `convergence_results.csv`: convergence information by temperature level.
- `environment.json`: Python, operating-system, and processor information.

The exact files present depend on the experiment command and the output directory used. Keep raw results, source code, instance files, command-line arguments, parameter settings, and environment information together when archiving an experiment.

## Reproducibility

All main SA runs use explicit integer seeds. For a reproducible comparison, use the same set of instance names and seed values for P=5 and P=10, and retain the raw CSV files produced by both runs.

The Wilcoxon script verifies the instance-seed matching before calculating the paired tests. Record the exact commands and output paths used so that the statistical comparison can be repeated.
