# EMU427 – 2D Multidimensional 0-1 Knapsack

## Project overview

This project studies the two-dimensional Multidimensional 0-1 Knapsack Problem (2D-MKP) using Simulated Annealing (SA). Each project can either be selected or not selected, and a feasible solution must satisfy both resource-capacity constraints while maximizing total profit.

The repository contains the main SA implementation, benchmark and synthetic instances, experiment outputs, verification records, and supplementary parameter-tuning analysis materials.

## Repository contents

```text
.
├── main.py
├── generate_instances.py
├── tests.py
├── data/
│   └── mknap2.txt
├── generated_instances/
├── results_final/
├── results_P5/
├── results_P10/
├── verification/
│   └── synthetic_optima_verification.csv
└── tuning/
    ├── EMU427_Tuning_Calistirma_Rehberi.txt
    ├── EMU427_Grafik_Dogrulama.ipynb
    ├── figure_data/
    ├── figures/
    ├── raw_results/
    └── source_archives/
```

### Main project files

- `main.py`: Simulated Annealing implementation and six experiment configurations.
- `data/mknap2.txt`: WEING benchmark source file (WEING1–WEING8).
- `generated_instances/`: 12 deterministic synthetic 2D-MKP instances (SMALL_1–4, MEDIUM_1–4, LARGE_1–4), with independently verified optimal objective values.
- `generate_instances.py`: deterministic instance generator using seeds 1001–1012. Verified optimum values are retained when the instances are regenerated.
- `tests.py`: feasibility and reproducibility tests.
- `results_final/`: original 1,200-run experiment (20 instances × 6 configurations × 10 seeds).
- `results_P5/` and `results_P10/`: candidate-pool comparison for Bottleneck Swap, with 200 runs per setting (20 instances × 10 seeds).
- `verification/synthetic_optima_verification.csv`: HiGHS verification records for the 12 synthetic instances.

### Supplementary tuning materials

The `tuning/` directory contains supplementary materials shared for parameter-tuning analysis:

- `figure_data/`: CSV datasets used to produce the tuning figures.
- `figures/`: exported plots for parameter sensitivity, parameter interaction, and search-budget trade-offs.
- `raw_results/`: raw and summarized experiment outputs, including per-run results, convergence records, greedy baselines, and environment metadata for the archived tuning settings.
- `source_archives/`: ZIP archives of individual experiment output folders.
- `EMU427_Tuning_Calistirma_Rehberi.txt`: instructions describing the proposed tuning workflow and commands.
- `EMU427_Grafik_Dogrulama.ipynb`: notebook for checking the supplied figure data and plots.

**Important scope note:** The supplementary ZIP contains the tuning guide, figures, figure-data CSVs, archived raw results, source archives, and the validation notebook. The guide refers to a separate tuning execution package containing `main_updated.py`, `parameter_tuning.py`, and `tuning_settings.json`. Those execution files are not part of the supplementary ZIP unless they are added separately. Do not assume that the tuning stages described in the guide have all been completed merely because the guide and archived materials are present.

## Requirements

- Python 3.10 or later for the main project and tests (standard library only).
- SciPy is required only if you independently rerun the exact-optimum verification; it is not required to run the SA experiments.
- The supplementary tuning execution workflow, if used, is described in `tuning/EMU427_Tuning_Calistirma_Rehberi.txt`. Follow that guide's environment and file requirements.

## Generate synthetic instances

Run from the project root:

```bash
python generate_instances.py
```

This recreates the 12 synthetic instances using fixed seeds and tightness values. The generator also writes the verified optimum objective value for each deterministic instance into its JSON file.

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

The available configuration names are:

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

## Main algorithm parameters

Run the following command for the complete list of command-line options:

```bash
python main.py --help
```

Important parameters include `--runs`, `--seed-start`, `--instances`, `--configs`, `--initial-temperature`, `--target-acceptance`, `--cooling-rate`, `--min-temperature`, `--min-temperature-ratio`, `--iterations-per-temperature`, `--temperature-samples`, `--bottleneck-pool`, and `--output-dir`.

For adaptive configuration A, the initial temperature is estimated from sampled worsening moves at the initial solution:

```text
T0 = -mean(losses) / ln(target_acceptance)
```

The stopping threshold is `Tmin = T0 * min_temperature_ratio`. If no worsening move is found in the calibration sample, the implementation uses a positive fallback temperature of 1.0.

Contribution B retains the complete Add/Remove/Swap (ARS) neighborhood. Add and remove moves remain available; only the incoming-project selection rule changes when the selected move is a swap. The outgoing project is removed conceptually to calculate residual capacities. Feasible incoming projects are ranked by normalized use of those residual capacities, and one project is sampled uniformly from the top `candidate_pool` candidates. B is therefore a swap-selection rule embedded in ARS, not a separate swap-only neighborhood or a multi-item refill operator.

## Parameter-tuning materials and workflow

The supplementary tuning materials organize experiments around parameter sensitivity, parameter interactions, and computational effort. The supplied figure-data files are:

- `tuning/figure_data/sensitivity_data.csv`
- `tuning/figure_data/interaction_data.csv`
- `tuning/figure_data/tradeoff_data.csv`

The accompanying guide describes the following workflow:

1. **Smoke test:** checks whether the tuning execution package reproduces selected reference-run outcomes.
2. **Pilot (optional):** a small preliminary run intended to check execution time and output structure.
3. **Screen:** varies one parameter at a time while holding the other parameters at their baseline values.
4. **Grid:** studies the interaction between cooling rate (`alpha`) and iterations per temperature (`K`), after selecting anchor temperatures based on the screening results.
5. **Confirm:** compares selected candidate settings against baseline settings on new seeds.
6. **Holdout (optional):** evaluates selected settings on instances not used in the proposed tuning subset. The guide explicitly notes that these instances have already appeared in earlier baseline experiments, so this is not a completely unseen independent dataset.

The guide presents this as a recommended experimental workflow, not as a claim that every stage has already been run or that a final parameter setting has been established. Before reporting a tuning stage as completed, check that its corresponding run outputs, settings, and execution records are available.

For the exact commands, instance selections, seeds, and stage-specific instructions, consult:

```text
tuning/EMU427_Tuning_Calistirma_Rehberi.txt
```

The guide's execution commands require the separate tuning execution package (`main_updated.py`, `parameter_tuning.py`, and `tuning_settings.json`). These files must be present in the working directory described by the guide before running those commands. The supplementary archive in this repository does not itself provide those execution scripts.

## Optimality verification and gaps

The 12 synthetic instances were independently solved to proven optimality with SciPy's `milp` interface using the HiGHS solver (optimal termination status and zero reported MIP gap). The objective values are recorded in each JSON instance and in `verification/synthetic_optima_verification.csv`. These values are also included in the `results_final`, `results_P5`, and `results_P10` CSV outputs, and their optimality gaps have been calculated accordingly. The verification CSV is retained as evidence; SciPy is not needed to run the heuristic experiments.

If the instance generator or synthetic data are modified, the stored optimum values must not be reused: the modified instances must be solved and verified again.

## Output files

Each main experiment writes to the directory specified by `--output-dir`:

- `raw_results.csv`: one row per instance/configuration/seed.
- `summary_results.csv`: best, mean, standard deviation, mean optimality gap, and runtime.
- `greedy_baseline_results.csv`: greedy constructive baseline.
- `convergence_results.csv`: per-temperature-level convergence and cumulative acceptance/rejection counts.
- `environment.json`: Python, operating-system, and processor information.

The supplementary tuning guide describes additional files such as `experiment_plan.csv` and `manifest.json` for runs performed with its separate tuning execution package. These should only be expected in the output folders created by that package.

## Reproducibility

All main SA runs use explicit integer seeds. The random initial constructor and SA search use separate local random generators initialized from the same run seed, matching the implementation. The adaptive-temperature calibration uses a separate local generator initialized with `seed + 104729`.

When archiving or sharing an experiment, keep the source code, instance files, exact command line, parameter settings, environment metadata, and raw CSV outputs together. Record parameter changes and distinguish completed experiments from proposed or optional stages.
