# EMU427 – 2D Multidimensional 0-1 Knapsack

## Project contents

- `main.py`: Simulated Annealing implementation and six experiment configurations.
- `data/mknap2.txt`: WEING benchmark source file (WEING1–WEING8).
- `generated_instances/`: 12 deterministic synthetic 2D-MKP instances (SMALL_1–4, MEDIUM_1–4, LARGE_1–4), including independently verified optimal objective values.
- `generate_instances.py`: deterministic generator (seeds 1001–1012); the verified optima are retained when the instances are regenerated.
- `tests.py`: feasibility and reproducibility tests.
- `results_final/`: original 1,200-run experiment (20 instances × 6 configurations × 10 seeds).
- `results_P5/`, `results_P10/`: candidate-pool comparison for Bottleneck Swap, 200 runs per setting (20 instances × 10 seeds).
- `verification/synthetic_optima_verification.csv`: HiGHS verification records for the 12 synthetic instances.

## Requirements

- Python 3.10 or later for the main project and tests (standard library only).
- SciPy is required only if you independently rerun the exact-optimum verification; it is not required to run the SA experiments.

## Generate synthetic instances

From the project root:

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

## Run all six configurations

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

## Main parameters

Run `python main.py --help` for the full list. Important parameters include `--runs`, `--seed-start`, `--instances`, `--configs`, `--initial-temperature`, `--target-acceptance`, `--cooling-rate`, `--min-temperature`, `--min-temperature-ratio`, `--iterations-per-temperature`, `--temperature-samples`, `--bottleneck-pool`, and `--output-dir`.

For adaptive configuration A, the initial temperature is estimated from sampled worsening moves at the initial solution:

`T0 = -mean(losses) / ln(target_acceptance)`

The stopping threshold is `Tmin = T0 * min_temperature_ratio`. If no worsening move is found in the calibration sample, the implementation uses a positive fallback temperature of 1.0.

Contribution B retains the complete Add/Remove/Swap (ARS) neighborhood. Add and remove moves remain available; only the incoming-project selection rule changes when the selected move is a swap. The outgoing project is removed conceptually to calculate residual capacities. Feasible incoming projects are ranked by normalized use of those residual capacities, and one project is sampled uniformly from the top `candidate_pool` candidates. B is therefore a swap-selection rule embedded in ARS, not a separate swap-only neighborhood or a multi-item refill operator.

## Optimality verification and gaps

The 12 synthetic instances were independently solved to proven optimality with SciPy's `milp` interface using the HiGHS solver (optimal termination status and zero reported MIP gap). The objective values are recorded in each JSON instance and in `verification/synthetic_optima_verification.csv`. These values are also included in the `results_final`, `results_P5`, and `results_P10` CSV outputs, and their optimality gaps have been calculated accordingly. The verification CSV is retained as evidence; SciPy is not needed to run the heuristic experiments.

If the instance generator or synthetic data are modified, the stored optimum values must not be reused: the modified instances must be solved and verified again.

## Output files

Each experiment writes to the directory specified by `--output-dir`:

- `raw_results.csv`: one row per instance/configuration/seed.
- `summary_results.csv`: best, mean, standard deviation, mean optimality gap and runtime.
- `greedy_baseline_results.csv`: greedy constructive baseline.
- `convergence_results.csv`: per-temperature-level convergence and cumulative acceptance/rejection counts.
- `environment.json`: Python, operating-system and processor information.

## Reproducibility

All SA runs use explicit integer seeds. The random initial constructor and SA search use separate local random generators initialized from the same run seed, matching the implementation. The adaptive-temperature calibration uses a separate local generator initialized with `seed + 104729`. Keep the source code, instance files, command line and raw CSV outputs together when archiving an experiment. Record any parameter changes in the experiment log.
