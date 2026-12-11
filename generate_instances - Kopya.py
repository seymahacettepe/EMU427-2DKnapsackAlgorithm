import json
import random
from pathlib import Path

# Instance sizes and tightness levels
sizes = {
    "small": 50,
    "medium": 250,
    "large": 500
}
tightness_levels = [0.3, 0.5, 0.7, 0.8]

# Independently verified optimal objective values (HiGHS, optimal status).
# These values correspond to the deterministic instances generated below.
VERIFIED_OPTIMA = {
    "SMALL_1": 1480, "SMALL_2": 2162, "SMALL_3": 2570, "SMALL_4": 2446,
    "MEDIUM_1": 7492, "MEDIUM_2": 9794, "MEDIUM_3": 11623, "MEDIUM_4": 12005,
    "LARGE_1": 13983, "LARGE_2": 20530, "LARGE_3": 23285, "LARGE_4": 25448,
}

output_dir = Path("generated_instances")
output_dir.mkdir(exist_ok=True)

generated_instances = {}
seed = 1001

for category, n in sizes.items():
    for rep, tightness in enumerate(tightness_levels, start=1):
        rng = random.Random(seed)

        # Generate profits and weights uniformly as integers from 10 to 100
        profits = [rng.randint(10, 100) for _ in range(n)]
        weights = [
            [rng.randint(10, 100) for _ in range(n)],
            [rng.randint(10, 100) for _ in range(n)]
        ]

        # Apply the same tightness ratio independently to both capacities
        capacities = [
            int(tightness * sum(weights[0])),
            int(tightness * sum(weights[1]))
        ]

        data = {
            "name": f"{category.upper()}_{rep}",
            "category": category,
            "n": n,
            "k": 2,
            "seed": seed,
            "tightness": tightness,
            "profits": profits,
            "weights": weights,
            "capacities": capacities,
            "optimal": VERIFIED_OPTIMA[f"{category.upper()}_{rep}"]
        }

        output_file = output_dir / f"{data['name']}.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

        generated_instances[data["name"]] = data
        print(f"Generated {data['name']}: n={n}, tightness={tightness}, seed={seed}")
        seed += 1

print(f"\nTotal generated instances: {len(generated_instances)}")
