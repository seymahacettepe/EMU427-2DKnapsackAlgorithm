"""Lightweight correctness and reproducibility tests for the 2D-MKP code."""
import random
from main import (
    calculate_profit, calculate_resource_usage, is_feasible,
    greedy_heuristic, propose_add_remove, propose_add_remove_swap,
    simulated_annealing,
)


def tiny_instance():
    return {
        "name": "TINY", "n": 6, "k": 2,
        "profits": [10, 9, 8, 7, 6, 5],
        "capacities": [10, 10],
        "weights": [[6, 4, 5, 3, 2, 1], [2, 5, 4, 3, 6, 2]],
        "optimal": None,
    }


def test_feasible_initial_and_greedy():
    d = tiny_instance()
    x = greedy_heuristic(d)
    assert is_feasible(x, d)
    assert calculate_profit(x, d) >= 0


def test_neighborhoods_preserve_feasibility():
    d = tiny_instance()
    x = greedy_heuristic(d)
    for fn in (propose_add_remove, propose_add_remove_swap):
        for seed in range(100):
            candidate, _ = fn(x, d, random.Random(seed))
            assert is_feasible(candidate, d)
    for seed in range(100):
        candidate, _ = propose_add_remove_swap(
            x, d, random.Random(seed), bottleneck_aware=True, candidate_pool=3
        )
        assert is_feasible(candidate, d)


def test_adaptive_sa_reproducible():
    d = tiny_instance()
    x = greedy_heuristic(d)
    outputs = []
    for _ in range(2):
        result = simulated_annealing(
            d, propose_add_remove_swap, seed=17, initial_solution=x,
            adaptive_temperature=True, target_acceptance=0.8,
            min_temperature_ratio=1e-3, temperature_samples=30,
            iterations_per_temperature=10,
        )
        outputs.append((result[1], result[2], result[3]))
    assert outputs[0] == outputs[1]
    # The B variant is still the full ARS neighborhood with a modified swap rule.
    b_outputs = [
        propose_add_remove_swap(x, d, random.Random(23), bottleneck_aware=True, candidate_pool=3)
        for _ in range(2)
    ]
    assert b_outputs[0] == b_outputs[1]
    assert is_feasible(simulated_annealing(
        d, propose_add_remove_swap, seed=17, initial_solution=x,
        adaptive_temperature=True, min_temperature_ratio=1e-3,
        iterations_per_temperature=10,
    )[0], d)


if __name__ == "__main__":
    test_feasible_initial_and_greedy()
    test_neighborhoods_preserve_feasibility()
    test_adaptive_sa_reproducible()
    print("All tests passed.")
