import argparse
import csv
import json
import math
import random
import re
import statistics
import time
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================
DEFAULT_INITIAL_TEMPERATURE = 1000
DEFAULT_COOLING_RATE = 0.95
DEFAULT_MIN_TEMPERATURE = 0.01
DEFAULT_ITERATIONS_PER_TEMPERATURE = 100
DEFAULT_RUNS = 10


# ============================================================
# INSTANCE LOADING
# ============================================================
def validate_instance(data):
    required = ["name", "n", "k", "profits", "capacities", "weights"]
    for key in required:
        if key not in data:
            raise ValueError(f"{data.get('name', 'Unknown')}: missing field '{key}'.")

    n = int(data["n"])
    k = int(data["k"])
    if n <= 0 or k <= 0:
        raise ValueError(f"{data['name']}: n and k must be positive.")
    if len(data["profits"]) != n:
        raise ValueError(f"{data['name']}: profit count does not match n.")
    if len(data["capacities"]) != k:
        raise ValueError(f"{data['name']}: capacity count does not match k.")
    if len(data["weights"]) != k or any(len(row) != n for row in data["weights"]):
        raise ValueError(f"{data['name']}: weight matrix dimensions are inconsistent.")

    data["n"] = n
    data["k"] = k
    data["profits"] = [int(x) for x in data["profits"]]
    data["capacities"] = [int(x) for x in data["capacities"]]
    data["weights"] = [[int(x) for x in row] for row in data["weights"]]
    data["optimal"] = (
        None if data.get("optimal") in (None, "", "None") else int(data["optimal"])
    )
    return data


def read_weing_instance(file_path, instance_name):
    text = Path(file_path).read_text(encoding="utf-8", errors="ignore")
    pattern = rf"problem\s+{re.escape(instance_name)}\.DAT"
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        raise ValueError(f"{instance_name} not found in {file_path}.")

    start = match.end()
    next_problem = re.search(r"problem\s+\w+\.DAT", text[start:], flags=re.IGNORECASE)
    end = start + next_problem.start() if next_problem else len(text)
    block = text[start:end]

    numbers = []
    for line in block.splitlines():
        line = line.strip()
        if re.fullmatch(r"[-+]?\d+(\s+[-+]?\d+)*", line):
            numbers.extend(map(int, line.split()))

    if len(numbers) < 3:
        raise ValueError(f"Could not parse {instance_name}.")

    k, n = numbers[0], numbers[1]
    expected_count = 2 + n + k + (k * n) + 1
    if len(numbers) != expected_count:
        raise ValueError(
            f"{instance_name}: expected {expected_count} numbers, read {len(numbers)}."
        )

    index = 2
    profits = numbers[index:index + n]
    index += n
    capacities = numbers[index:index + k]
    index += k
    coefficients = numbers[index:index + k * n]
    index += k * n
    weights = [coefficients[i * n:(i + 1) * n] for i in range(k)]
    optimal = numbers[index]

    return validate_instance({
        "name": instance_name,
        "category": "WEING benchmark",
        "n": n,
        "k": k,
        "profits": profits,
        "capacities": capacities,
        "weights": weights,
        "optimal": optimal,
    })


def load_all_instances(data_dir=Path("data"), generated_dir=Path("generated_instances")):
    instances = {}
    weing_file = Path(data_dir) / "mknap2.txt"
    if weing_file.exists():
        for i in range(1, 9):
            name = f"WEING{i}"
            instances[name] = read_weing_instance(weing_file, name)
    else:
        print(f"WARNING: {weing_file} not found; WEING instances will be skipped.")

    if Path(generated_dir).exists():
        for json_file in sorted(Path(generated_dir).glob("*.json")):
            with json_file.open("r", encoding="utf-8") as f:
                data = validate_instance(json.load(f))
            instances[data["name"]] = data
    else:
        print(f"WARNING: {generated_dir} not found; synthetic instances will be skipped.")

    if not instances:
        raise FileNotFoundError(
            "No instances loaded. Put mknap2.txt in ./data and synthetic JSON files "
            "in ./generated_instances."
        )
    return instances


# ============================================================
# OBJECTIVE AND FEASIBILITY
# ============================================================
def calculate_profit(solution, data):
    return sum(solution[j] * data["profits"][j] for j in range(data["n"]))


def calculate_resource_usage(solution, data):
    return [
        sum(solution[j] * data["weights"][r][j] for j in range(data["n"]))
        for r in range(data["k"])
    ]


def is_feasible(solution, data):
    usage = calculate_resource_usage(solution, data)
    return all(usage[r] <= data["capacities"][r] for r in range(data["k"]))


# ============================================================
# INITIAL SOLUTIONS
# ============================================================
def generate_initial_solution(data, seed=42):
    """Randomized feasible initial solution; uses a local RNG for reproducibility."""
    rng = random.Random(seed)
    n = data["n"]
    solution = [0] * n
    project_order = list(range(n))
    rng.shuffle(project_order)

    for j in project_order:
        solution[j] = 1
        if not is_feasible(solution, data):
            solution[j] = 0
    return solution


def greedy_heuristic(data):
    """Greedy construction using profit / normalized total resource consumption."""
    scores = []
    for j in range(data["n"]):
        normalized_consumption = sum(
            data["weights"][r][j] / data["capacities"][r]
            for r in range(data["k"])
        )
        score = data["profits"][j] / normalized_consumption
        scores.append((j, score))

    scores.sort(key=lambda x: x[1], reverse=True)
    solution = [0] * data["n"]
    used = [0] * data["k"]

    for j, _ in scores:
        if all(
            used[r] + data["weights"][r][j] <= data["capacities"][r]
            for r in range(data["k"])
        ):
            solution[j] = 1
            for r in range(data["k"]):
                used[r] += data["weights"][r][j]
    return solution


# ============================================================
# NEIGHBORHOOD GENERATION
# ============================================================
def propose_add_remove(solution, data, rng):
    neighbor = solution.copy()
    j = rng.randrange(data["n"])
    neighbor[j] = 1 - neighbor[j]
    if is_feasible(neighbor, data):
        return neighbor, False
    return solution.copy(), True


def propose_add_remove_swap(solution, data, rng, bottleneck_aware=False, candidate_pool=5):
    neighbor = solution.copy()
    selected = [j for j in range(data["n"]) if solution[j] == 1]
    not_selected = [j for j in range(data["n"]) if solution[j] == 0]

    moves = []
    if not_selected:
        moves.append("add")
    if selected:
        moves.append("remove")
    if selected and not_selected:
        moves.append("swap")
    if not moves:
        return solution.copy(), False

    move = rng.choice(moves)
    if move == "add":
        neighbor[rng.choice(not_selected)] = 1
    elif move == "remove":
        neighbor[rng.choice(selected)] = 0
    else:
        remove_j = rng.choice(selected)
        if bottleneck_aware:
            # B changes only the swap candidate-selection rule; add/remove moves
            # remain available exactly as in the standard ARS neighborhood.
            current_usage = calculate_resource_usage(solution, data)
            residual = [
                data["capacities"][r] - current_usage[r] + data["weights"][r][remove_j]
                for r in range(data["k"])
            ]
            feasible_candidates = [
                j for j in not_selected
                if all(data["weights"][r][j] <= residual[r] for r in range(data["k"]))
            ]
            if not feasible_candidates:
                return solution.copy(), True
            scored = []
            for j in feasible_candidates:
                fit = sum(
                    data["weights"][r][j] / max(residual[r], 1e-12)
                    for r in range(data["k"])
                )
                scored.append((fit, j))
            scored.sort(key=lambda item: item[0], reverse=True)
            pool = scored[:max(1, candidate_pool)]
            add_j = rng.choice([j for _, j in pool])
        else:
            add_j = rng.choice(not_selected)
        neighbor[remove_j] = 0
        neighbor[add_j] = 1

    if is_feasible(neighbor, data):
        return neighbor, False
    return solution.copy(), True


# ============================================================
# ADAPTIVE TEMPERATURE CALIBRATION
# ============================================================

def estimate_adaptive_temperature(data, initial_solution, neighbor_function, seed,
                                  target_acceptance=0.80, samples=50):
    """Estimate T0 from sampled worsening moves at the initial solution."""
    if not 0.0 < target_acceptance < 1.0:
        raise ValueError("target_acceptance must be between 0 and 1.")
    rng = random.Random(seed + 104729)
    base_profit = calculate_profit(initial_solution, data)
    losses = []
    for _ in range(samples):
        candidate, infeasible = neighbor_function(initial_solution, data, rng)
        if not infeasible:
            delta = calculate_profit(candidate, data) - base_profit
            if delta < 0:
                losses.append(-delta)
    if not losses:
        # No sampled worsening moves: retain a small positive scale so SA runs.
        return 1.0, 0, None
    mean_loss = statistics.mean(losses)
    temperature = -mean_loss / math.log(target_acceptance)
    return max(temperature, 1e-12), len(losses), mean_loss


# ============================================================
# SIMULATED ANNEALING
# ============================================================
def simulated_annealing(
    data,
    neighbor_function,
    seed=42,
    initial_temperature=DEFAULT_INITIAL_TEMPERATURE,
    cooling_rate=DEFAULT_COOLING_RATE,
    min_temperature=DEFAULT_MIN_TEMPERATURE,
    iterations_per_temperature=DEFAULT_ITERATIONS_PER_TEMPERATURE,
    initial_solution=None,
    log_convergence=False,
    adaptive_temperature=False,
    target_acceptance=0.80,
    min_temperature_ratio=1e-5,
    temperature_samples=50,
):
    rng = random.Random(seed)

    if initial_solution is None:
        current_solution = generate_initial_solution(data, seed)
    else:
        current_solution = initial_solution.copy()
        if not is_feasible(current_solution, data):
            raise ValueError("Initial solution is infeasible.")

    current_profit = calculate_profit(current_solution, data)
    initial_profit = current_profit
    best_solution = current_solution.copy()
    best_profit = current_profit

    stats = {
        "total_moves": 0,
        "infeasible_moves": 0,
        "accepted_moves": 0,
        "rejected_moves": 0,
        "neutral_moves": 0,
    }
    convergence = []
    adaptive_samples = 0
    mean_sampled_loss = None
    if adaptive_temperature:
        temperature, adaptive_samples, mean_sampled_loss = estimate_adaptive_temperature(
            data, current_solution, neighbor_function, seed,
            target_acceptance=target_acceptance, samples=temperature_samples
        )
        effective_min_temperature = temperature * min_temperature_ratio
    else:
        temperature = initial_temperature
        effective_min_temperature = min_temperature
    initial_temperature_used = temperature
    temperature_level = 0

    while temperature > effective_min_temperature:
        for _ in range(iterations_per_temperature):
            neighbor, infeasible = neighbor_function(current_solution, data, rng)
            stats["total_moves"] += 1

            if infeasible:
                stats["infeasible_moves"] += 1
                stats["rejected_moves"] += 1
                continue

            neighbor_profit = calculate_profit(neighbor, data)
            delta = neighbor_profit - current_profit

            if delta > 0:
                current_solution = neighbor
                current_profit = neighbor_profit
                stats["accepted_moves"] += 1
            elif delta < 0:
                probability = math.exp(delta / temperature)
                if rng.random() < probability:
                    current_solution = neighbor
                    current_profit = neighbor_profit
                    stats["accepted_moves"] += 1
                else:
                    stats["rejected_moves"] += 1
            else:
                # Preserve the original algorithm's behavior: equal-profit moves
                # are not accepted and do not change the current solution.
                stats["neutral_moves"] += 1
                stats["rejected_moves"] += 1

            if current_profit > best_profit:
                best_solution = current_solution.copy()
                best_profit = current_profit

        if log_convergence:
            convergence.append({
                "temperature_level": temperature_level,
                "temperature": temperature,
                "current_profit": current_profit,
                "best_profit": best_profit,
                "accepted_moves_cumulative": stats["accepted_moves"],
                "rejected_moves_cumulative": stats["rejected_moves"],
                "infeasible_moves_cumulative": stats["infeasible_moves"],
                "adaptive_temperature": adaptive_temperature,
                "target_acceptance": target_acceptance if adaptive_temperature else None,
            })

        temperature *= cooling_rate
        temperature_level += 1

    stats["initial_temperature_used"] = initial_temperature_used
    stats["adaptive_temperature_samples"] = adaptive_samples
    stats["mean_sampled_loss"] = mean_sampled_loss
    return best_solution, best_profit, initial_profit, stats, convergence


# ============================================================
# EXPERIMENTS AND OUTPUT
# ============================================================
def gap_percent(optimal, profit):
    if optimal is None or optimal == 0:
        return None
    return (optimal - profit) / optimal * 100


def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_experiments(instances, runs=DEFAULT_RUNS, selected_names=None, output_dir=Path("results"),
                    configs=None, initial_temperature=DEFAULT_INITIAL_TEMPERATURE,
                    cooling_rate=DEFAULT_COOLING_RATE, min_temperature=DEFAULT_MIN_TEMPERATURE,
                    iterations_per_temperature=DEFAULT_ITERATIONS_PER_TEMPERATURE,
                    target_acceptance=0.80, min_temperature_ratio=1e-5,
                    temperature_samples=50, seed_start=0, bottleneck_pool=5):
    methods = {
        "Random + Add/Remove": {"initial": "random", "neighbor": "ar", "adaptive": False, "bottleneck": False},
        "Random + Add/Remove/Swap": {"initial": "random", "neighbor": "ars", "adaptive": False, "bottleneck": False},
        "Greedy + Add/Remove": {"initial": "greedy", "neighbor": "ar", "adaptive": False, "bottleneck": False},
        "Greedy + Add/Remove/Swap": {"initial": "greedy", "neighbor": "ars", "adaptive": False, "bottleneck": False},
        "Greedy + ARS + Adaptive Temperature (A)": {"initial": "greedy", "neighbor": "ars", "adaptive": True, "bottleneck": False},
        "Greedy + ARS + A + Bottleneck Swap (B)": {"initial": "greedy", "neighbor": "ars", "adaptive": True, "bottleneck": True},
    }
    if configs:
        unknown = sorted(set(configs) - set(methods))
        if unknown:
            raise ValueError(f"Unknown configuration(s): {unknown}. Available: {list(methods)}")
        methods = {name: methods[name] for name in configs}


    if selected_names:
        missing = sorted(set(selected_names) - set(instances))
        if missing:
            raise ValueError(f"Unknown instance name(s): {', '.join(missing)}")
        instances = {name: instances[name] for name in selected_names}

    raw_results = []
    convergence_results = []
    greedy_results = []

    for instance_name, data in instances.items():
        print(f"\n{instance_name}: n={data['n']}, k={data['k']}")
        greedy_solution = greedy_heuristic(data)
        greedy_profit = calculate_profit(greedy_solution, data)
        greedy_results.append({
            "instance": instance_name,
            "category": data.get("category", ""),
            "n": data["n"],
            "greedy_profit": greedy_profit,
            "optimal": data["optimal"],
            "gap_percent": gap_percent(data["optimal"], greedy_profit),
            "feasible": is_feasible(greedy_solution, data),
            "resource_usage": json.dumps(calculate_resource_usage(greedy_solution, data)),
        })

        for method_name, config in methods.items():
            print(f"  {method_name}")
            for run_index in range(runs):
                seed = seed_start + run_index
                initial_solution = greedy_solution.copy() if config["initial"] == "greedy" else None
                if config["neighbor"] == "ar":
                    neighbor_function = propose_add_remove
                elif config["neighbor"] == "ars":
                    if config["bottleneck"]:
                        neighbor_function = lambda sol, d, r: propose_add_remove_swap(
                            sol, d, r, bottleneck_aware=True, candidate_pool=bottleneck_pool
                        )
                    else:
                        neighbor_function = propose_add_remove_swap
                else:
                    raise ValueError(f"Unsupported neighborhood: {config['neighbor']}")

                start_time = time.perf_counter()
                best_solution, best_profit, initial_profit, stats, convergence = simulated_annealing(
                    data=data,
                    neighbor_function=neighbor_function,
                    seed=seed,
                    initial_solution=initial_solution,
                    initial_temperature=initial_temperature,
                    cooling_rate=cooling_rate,
                    min_temperature=min_temperature,
                    iterations_per_temperature=iterations_per_temperature,
                    log_convergence=True,
                    adaptive_temperature=config["adaptive"],
                    target_acceptance=target_acceptance,
                    min_temperature_ratio=min_temperature_ratio,
                    temperature_samples=temperature_samples,
                )
                runtime = time.perf_counter() - start_time
                feasible = is_feasible(best_solution, data)

                raw_results.append({
                    "instance": instance_name,
                    "category": data.get("category", ""),
                    "n": data["n"],
                    "method": method_name,
                    "seed": seed,
                    "initial_temperature_used": stats.get("initial_temperature_used"),
                    "adaptive_temperature": config["adaptive"],
                    "target_acceptance": target_acceptance if config["adaptive"] else None,
                    "adaptive_temperature_samples": stats.get("adaptive_temperature_samples"),
                    "mean_sampled_loss": stats.get("mean_sampled_loss"),
                    "initial_profit": initial_profit,
                    "best_profit": best_profit,
                    "optimal": data["optimal"],
                    "gap_percent": gap_percent(data["optimal"], best_profit),
                    "runtime_seconds": runtime,
                    "feasible": feasible,
                    **stats,
                    "rejection_rate_percent": (
                        stats["rejected_moves"] / stats["total_moves"] * 100
                        if stats["total_moves"] else 0.0
                    ),
                    "resource_usage": json.dumps(calculate_resource_usage(best_solution, data)),
                })

                for point in convergence:
                    convergence_results.append({
                        "instance": instance_name,
                        "method": method_name,
                        "seed": seed,
                        **point,
                    })

    # Summaries: one row per instance and configuration.
    summary_results = []
    for instance_name in instances:
        for method_name in methods:
            selected = [
                row for row in raw_results
                if row["instance"] == instance_name and row["method"] == method_name
            ]
            profits = [row["best_profit"] for row in selected]
            runtimes = [row["runtime_seconds"] for row in selected]
            gaps = [row["gap_percent"] for row in selected if row["gap_percent"] is not None]
            summary_results.append({
                "instance": instance_name,
                "n": instances[instance_name]["n"],
                "method": method_name,
                "runs": len(selected),
                "best_profit": max(profits),
                "mean_profit": statistics.mean(profits),
                "std_profit": statistics.stdev(profits) if len(profits) > 1 else 0.0,
                "mean_gap_percent": statistics.mean(gaps) if gaps else None,
                "mean_runtime_seconds": statistics.mean(runtimes),
                "all_runs_feasible": all(row["feasible"] for row in selected),
            })

    output_dir = Path(output_dir)
    write_csv(output_dir / "raw_results.csv", raw_results)
    write_csv(output_dir / "summary_results.csv", summary_results)
    write_csv(output_dir / "greedy_baseline_results.csv", greedy_results)
    write_csv(output_dir / "convergence_results.csv", convergence_results)
    import platform
    import sys
    environment = {
        "python_version": sys.version,
        "operating_system": platform.platform(),
        "processor": platform.processor(),
        "machine": platform.machine(),
    }
    (output_dir / "environment.json").write_text(
        json.dumps(environment, indent=2), encoding="utf-8"
    )

    print("\nEXPERIMENTS COMPLETED")
    print(f"Instances: {len(instances)}")
    print(f"Configurations: {len(methods)}")
    print(f"Runs per configuration: {runs}")
    print(f"Total SA runs: {len(raw_results)}")
    print(f"Output folder: {output_dir.resolve()}")
    return raw_results, summary_results


def main():
    parser = argparse.ArgumentParser(description="2D-MKP Simulated Annealing experiments")
    parser.add_argument("--runs", type=int, default=DEFAULT_RUNS)
    parser.add_argument("--seed-start", type=int, default=0)
    parser.add_argument("--instances", nargs="*", default=None)
    parser.add_argument("--configs", nargs="*", default=None,
                        help="Optional exact configuration names; quote names containing spaces.")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--generated-dir", default="generated_instances")
    parser.add_argument("--output-dir", default="results_test")
    parser.add_argument("--initial-temperature", type=float, default=DEFAULT_INITIAL_TEMPERATURE)
    parser.add_argument("--target-acceptance", type=float, default=0.80)
    parser.add_argument("--cooling-rate", type=float, default=DEFAULT_COOLING_RATE)
    parser.add_argument("--min-temperature", type=float, default=DEFAULT_MIN_TEMPERATURE)
    parser.add_argument("--min-temperature-ratio", type=float, default=1e-5)
    parser.add_argument("--iterations-per-temperature", type=int, default=DEFAULT_ITERATIONS_PER_TEMPERATURE)
    parser.add_argument("--temperature-samples", type=int, default=50)
    parser.add_argument("--bottleneck-pool", type=int, default=5)
    args = parser.parse_args()

    if args.runs < 1 or args.iterations_per_temperature < 1 or args.temperature_samples < 1:
        parser.error("runs, iterations-per-temperature, and temperature-samples must be positive.")
    if not 0 < args.cooling_rate < 1:
        parser.error("--cooling-rate must be between 0 and 1.")
    if args.initial_temperature <= 0 or args.min_temperature <= 0 or args.min_temperature_ratio <= 0:
        parser.error("Temperature values must be positive.")
    if not 0 < args.target_acceptance < 1:
        parser.error("--target-acceptance must be between 0 and 1.")

    instances = load_all_instances(Path(args.data_dir), Path(args.generated_dir))
    print(f"Loaded {len(instances)} instances: {', '.join(instances.keys())}")
    run_experiments(
        instances, runs=args.runs, selected_names=args.instances,
        output_dir=Path(args.output_dir), configs=args.configs,
        initial_temperature=args.initial_temperature, cooling_rate=args.cooling_rate,
        min_temperature=args.min_temperature,
        iterations_per_temperature=args.iterations_per_temperature,
        target_acceptance=args.target_acceptance,
        min_temperature_ratio=args.min_temperature_ratio,
        temperature_samples=args.temperature_samples,
        seed_start=args.seed_start, bottleneck_pool=args.bottleneck_pool,
    )


if __name__ == "__main__":
    main()
