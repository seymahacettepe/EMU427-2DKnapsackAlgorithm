
import re
from pathlib import Path

import csv
import statistics
import time


def read_weing_instance(file_path, instance_name):
    text = Path(file_path).read_text(encoding="utf-8", errors="ignore")

    # İlgili WEING veri setinin başlangıcını bul
    pattern = rf"problem\s+{instance_name}\.DAT"
    match = re.search(pattern, text, flags=re.IGNORECASE)

    if not match:
        raise ValueError(f"{instance_name} dosyada bulunamadı.")

    start = match.end()

    # Bir sonraki problem başlığına kadar olan bölümü al
    next_problem = re.search(
        r"problem\s+\w+\.DAT",
        text[start:],
        flags=re.IGNORECASE
    )

    end = start + next_problem.start() if next_problem else len(text)
    block = text[start:end]

    # Yalnızca sayılardan oluşan satırları oku
    numbers = []

    for line in block.splitlines():
        line = line.strip()

        if re.fullmatch(r"[-+]?\d+(\s+[-+]?\d+)*", line):
            numbers.extend(map(int, line.split()))

    # İlk iki sayı: kısıt sayısı ve proje sayısı
    k = numbers[0]
    n = numbers[1]

    index = 2

    # Proje kârları
    profits = numbers[index:index + n]
    index += n

    # Kısıt kapasiteleri
    capacities = numbers[index:index + k]
    index += k

    # Kaynak tüketim matrisi
    coefficients = numbers[index:index + (k * n)]
    index += k * n

    weights = [
        coefficients[i * n:(i + 1) * n]
        for i in range(k)
    ]

    # Bilinen optimal değer
    optimal = numbers[index]

    # Veri bütünlüğü kontrolü
    expected_count = 2 + n + k + (k * n) + 1

    if len(numbers) != expected_count:
        raise ValueError(
            f"{instance_name}: Beklenen {expected_count}, "
            f"okunan {len(numbers)} sayı."
        )

    return {
        "name": instance_name,
        "n": n,
        "k": k,
        "profits": profits,
        "capacities": capacities,
        "weights": weights,
        "optimal": optimal
    }


# WEING1 - WEING8 veri setlerini oku
file_path = Path("data") / "mknap2.txt"

instances = {}

for i in range(1, 9):
    name = f"WEING{i}"
    instances[name] = read_weing_instance(file_path, name)


# Sonuçları kontrol et
for name, data in instances.items():
    print(f"\n{name}")
    print("-" * 30)
    print("Proje sayısı:", data["n"])
    print("Kısıt sayısı:", data["k"])
    print("Kapasiteler:", data["capacities"])
    print("Optimal değer:", data["optimal"])
    print("İlk 3 profit:", data["profits"][:3])
    print("İlk 3 proje için kaynak tüketimleri:")
    for row in data["weights"]:
        print(row[:3])



# WEING1 verisini örnek olarak incele
data = instances["WEING1"]

print("\nWEING1 DETAYLI KONTROL")
print("Profit sayısı:", len(data["profits"]))
print("1. kısıttaki katsayı sayısı:", len(data["weights"][0]))
print("2. kısıttaki katsayı sayısı:", len(data["weights"][1]))

# Örnek olarak ilk projenin bilgileri
print("\nİlk projenin bilgileri:")
print("Profit:", data["profits"][0])
print("1. kaynak tüketimi:", data["weights"][0][0])
print("2. kaynak tüketimi:", data["weights"][1][0])



def calculate_profit(solution, data):
    """Seçilen projelerin toplam profit değerini hesaplar."""
    return sum(
        solution[j] * data["profits"][j]
        for j in range(data["n"])
    )


def calculate_resource_usage(solution, data):
    """Her kısıt için toplam kaynak tüketimini hesaplar."""
    return [
        sum(
            solution[j] * data["weights"][i][j]
            for j in range(data["n"])
        )
        for i in range(data["k"])
    ]


def is_feasible(solution, data):
    """Çözümün bütün kapasite kısıtlarını sağlayıp sağlamadığını kontrol eder."""
    usage = calculate_resource_usage(solution, data)

    return all(
        usage[i] <= data["capacities"][i]
        for i in range(data["k"])
    )


# Fonksiyonları test et
data = instances["WEING1"]

test_solution = [0] * data["n"]
test_solution[0] = 1

print("\nÇÖZÜM GÖSTERİMİ TESTİ")
print("Seçilen proje:", test_solution)
print("Toplam profit:", calculate_profit(test_solution, data))
print("Kaynak tüketimleri:", calculate_resource_usage(test_solution, data))
print("Uygun çözüm mü?:", is_feasible(test_solution, data))



import random


def generate_initial_solution(data, seed=42):
    random.seed(seed)

    n = data["n"]
    solution = [0] * n

    # Projeleri rastgele sıraya koy
    project_order = list(range(n))
    random.shuffle(project_order)

    # Projeleri sırayla ekle; kapasite aşılırsa ekleme
    for j in project_order:
        solution[j] = 1

        if not is_feasible(solution, data):
            solution[j] = 0

    return solution


# Başlangıç çözümünü test et
data = instances["WEING1"]

initial_solution = generate_initial_solution(data)

print("\nBAŞLANGIÇ ÇÖZÜMÜ TESTİ")
print("Başlangıç çözümü:", initial_solution)
print("Toplam profit:", calculate_profit(initial_solution, data))
print("Kaynak tüketimleri:", calculate_resource_usage(initial_solution, data))
print("Uygun mu?:", is_feasible(initial_solution, data))

import random

def generate_neighbor_add_remove(solution, data, rng):
    """
    Rastgele bir projeyi ekler veya çıkarır.
    """
    neighbor = solution.copy()

    # Rastgele proje seç
    j = rng.randrange(data["n"])

    # Projenin durumunu tersine çevir
    neighbor[j] = 1 - neighbor[j]

    # Kapasite kontrolü
    if is_feasible(neighbor, data):
        return neighbor

    return solution.copy()


def generate_neighbor_add_remove_swap(solution, data, rng):
    """
    Add, Remove veya Swap hareketlerinden birini uygular.
    """
    neighbor = solution.copy()

    selected = [j for j in range(data["n"]) if solution[j] == 1]
    not_selected = [j for j in range(data["n"]) if solution[j] == 0]

    # Olası hareketleri belirle
    moves = []

    if not_selected:
        moves.append("add")

    if selected:
        moves.append("remove")

    if selected and not_selected:
        moves.append("swap")

    # Rastgele hareket seç
    move = rng.choice(moves)

    if move == "add":
        j = rng.choice(not_selected)
        neighbor[j] = 1

    elif move == "remove":
        j = rng.choice(selected)
        neighbor[j] = 0

    elif move == "swap":
        remove_j = rng.choice(selected)
        add_j = rng.choice(not_selected)

        neighbor[remove_j] = 0
        neighbor[add_j] = 1

    # Kapasite kontrolü
    if is_feasible(neighbor, data):
        return neighbor

    return solution.copy()

# Komşuluk fonksiyonlarını test et
data = instances["WEING1"]

initial_solution = generate_initial_solution(data, seed=42)

rng1 = random.Random(10)
rng2 = random.Random(10)

neighbor1 = generate_neighbor_add_remove(
    initial_solution, data, rng1
)

neighbor2 = generate_neighbor_add_remove_swap(
    initial_solution, data, rng2
)

print("\n--- ADD/REMOVE TEST ---")
print("Initial profit:", calculate_profit(initial_solution, data))
print("Neighbor profit:", calculate_profit(neighbor1, data))
print("Feasible:", is_feasible(neighbor1, data))

print("\n--- ADD/REMOVE/SWAP TEST ---")
print("Initial profit:", calculate_profit(initial_solution, data))
print("Neighbor profit:", calculate_profit(neighbor2, data))
print("Feasible:", is_feasible(neighbor2, data))

import math


def simulated_annealing(
    data,
    neighbor_function,
    seed=42,
    initial_temperature=1000,
    cooling_rate=0.95,
    min_temperature=0.01,
    iterations_per_temperature=100,
    initial_solution=None
):
    rng = random.Random(seed)
    # Başlangıç çözümü
    # Başlangıç çözümünü belirle

    if initial_solution is None:
        current_solution = generate_initial_solution(data, seed)
    else:
        current_solution = initial_solution.copy()

        if not is_feasible(current_solution, data):
            raise ValueError("Initial solution is not feasible.")

    current_profit = calculate_profit(current_solution, data)

    # Şimdiye kadarki en iyi çözüm
    best_solution = current_solution.copy()
    best_profit = current_profit

    temperature = initial_temperature

    while temperature > min_temperature:

        for _ in range(iterations_per_temperature):

            # Komşu çözüm üret
            neighbor = neighbor_function(
                current_solution, data, rng
            )

            neighbor_profit = calculate_profit(neighbor, data)

            # Profit farkı
            delta = neighbor_profit - current_profit

            # Daha iyi çözümse kabul et
            if delta > 0:
                current_solution = neighbor
                current_profit = neighbor_profit

            # Daha kötü çözümse belirli olasılıkla kabul et
            elif delta < 0:
                probability = math.exp(delta / temperature)

                if rng.random() < probability:
                    current_solution = neighbor
                    current_profit = neighbor_profit

            # En iyi çözümü güncelle
            if current_profit > best_profit:
                best_solution = current_solution.copy()
                best_profit = current_profit

        # Sıcaklığı düşür
        temperature *= cooling_rate

    return best_solution, best_profit

# SIMULATED ANNEALING TEST
data = instances["WEING1"]

best_solution, best_profit = simulated_annealing(
    data=data,
    neighbor_function=generate_neighbor_add_remove,
    seed=42
)

print("\n--- SIMULATED ANNEALING RESULT ---")
print("Best profit:", best_profit)
print("Optimal profit:", data["optimal"])
print(
    "Gap (%):",
    (data["optimal"] - best_profit) / data["optimal"] * 100
)
print("Resource usage:", calculate_resource_usage(best_solution, data))
print("Feasible:", is_feasible(best_solution, data))

# ADD/REMOVE/SWAP TEST
best_solution_swap, best_profit_swap = simulated_annealing(
    data=data,
    neighbor_function=generate_neighbor_add_remove_swap,
    seed=42
)

print("\n--- SA ADD/REMOVE/SWAP RESULT ---")
print("Best profit:", best_profit_swap)
print("Optimal profit:", data["optimal"])

print(
    "Gap (%):",
    (data["optimal"] - best_profit_swap)
    / data["optimal"] * 100
)

print(
    "Resource usage:",
    calculate_resource_usage(best_solution_swap, data)
)

print("Feasible:", is_feasible(best_solution_swap, data))
def run_experiments(instances):

    methods = {
        "Add_Remove": generate_neighbor_add_remove,
        "Add_Remove_Swap": generate_neighbor_add_remove_swap
    }

    seeds = range(10)

    raw_results = []

    for instance_name, data in instances.items():

        print(f"\n{instance_name} deneyleri başlıyor...")

        for method_name, neighbor_function in methods.items():

            for seed in seeds:

                start_time = time.perf_counter()

                best_solution, best_profit = simulated_annealing(
                    data=data,
                    neighbor_function=neighbor_function,
                    seed=seed
                )

                end_time = time.perf_counter()

                runtime = end_time - start_time

                gap = (
                    (data["optimal"] - best_profit)
                    / data["optimal"]
                ) * 100

                raw_results.append({
                    "instance": instance_name,
                    "method": method_name,
                    "seed": seed,
                    "best_profit": best_profit,
                    "optimal": data["optimal"],
                    "gap_percent": gap,
                    "runtime_seconds": runtime
                })

            print(f"{method_name} tamamlandı.")

    # Ham sonuçları kaydet
    results_folder = Path("results")
    results_folder.mkdir(exist_ok=True)

    raw_file = results_folder / "raw_results.csv"

    with open(raw_file, "w", newline="", encoding="utf-8") as file:

        writer = csv.DictWriter(
            file,
            fieldnames=raw_results[0].keys()
        )

        writer.writeheader()
        writer.writerows(raw_results)

    # Özet sonuçları hesapla
    summary_results = []

    for instance_name in instances:

        for method_name in methods:

            selected_results = [
                result for result in raw_results
                if result["instance"] == instance_name
                and result["method"] == method_name
            ]

            profits = [
                result["best_profit"]
                for result in selected_results
            ]

            gaps = [
                result["gap_percent"]
                for result in selected_results
            ]

            runtimes = [
                result["runtime_seconds"]
                for result in selected_results
            ]

            summary_results.append({
                "instance": instance_name,
                "method": method_name,
                "best_profit": max(profits),
                "mean_profit": statistics.mean(profits),
                "std_profit": statistics.stdev(profits),
                "mean_gap_percent": statistics.mean(gaps),
                "mean_runtime_seconds": statistics.mean(runtimes)
            })

    # Özet sonuçları kaydet
    summary_file = results_folder / "summary_results.csv"

    with open(summary_file, "w", newline="", encoding="utf-8") as file:

        writer = csv.DictWriter(
            file,
            fieldnames=summary_results[0].keys()
        )

        writer.writeheader()
        writer.writerows(summary_results)

    print("\nTÜM DENEYLER TAMAMLANDI!")
    print("Toplam çalıştırma:", len(raw_results))
    print("Ham sonuçlar:", raw_file)
    print("Özet sonuçlar:", summary_file)

    return raw_results, summary_results

raw_results, summary_results = run_experiments(instances)

def greedy_heuristic(data):

    n = data["n"]
    profits = data["profits"]
    weights = data["weights"]
    capacities = data["capacities"]

    B = capacities[0]
    L = capacities[1]

    # Her proje için skor hesapla
    scores = []

    for j in range(n):

        score = profits[j] / (
            weights[0][j] / B +
            weights[1][j] / L
        )

        scores.append((j, score))

    # Skora göre büyükten küçüğe sırala
    scores.sort(key=lambda x: x[1], reverse=True)

    # Başlangıçta hiçbir proje seçili değil
    solution = [0] * n

    # Mevcut kaynak kullanımları
    used_budget = 0
    used_labor = 0

    # Projeleri sırayla değerlendir
    for j, score in scores:

        new_budget = used_budget + weights[0][j]
        new_labor = used_labor + weights[1][j]

        if new_budget <= B and new_labor <= L:

            solution[j] = 1

            used_budget = new_budget
            used_labor = new_labor

    return solution


# GREEDY BASELINE TEST - WEING1 to WEING8

greedy_results = []

for instance_name, data in instances.items():

    greedy_solution = greedy_heuristic(data)

    greedy_profit = calculate_profit(greedy_solution, data)

    greedy_resources = calculate_resource_usage(
        greedy_solution, data
    )

    greedy_gap = (
        (data["optimal"] - greedy_profit)
        / data["optimal"]
    ) * 100

    feasible = is_feasible(greedy_solution, data)

    greedy_results.append({
        "instance": instance_name,
        "n": data["n"],
        "greedy_profit": greedy_profit,
        "optimal": data["optimal"],
        "gap_percent": greedy_gap,
        "resource_usage": greedy_resources,
        "feasible": feasible
    })

    print(f"\n--- {instance_name} GREEDY RESULT ---")
    print("Number of projects:", data["n"])
    print("Greedy profit:", greedy_profit)
    print("Optimal profit:", data["optimal"])
    print("Gap (%):", round(greedy_gap, 4))
    print("Resource usage:", greedy_resources)
    print("Feasible:", feasible)


# Greedy sonuçlarını CSV dosyasına kaydet

results_folder = Path("results")
results_folder.mkdir(exist_ok=True)

greedy_file = results_folder / "greedy_results.csv"

with open(greedy_file, "w", newline="", encoding="utf-8") as file:

    writer = csv.DictWriter(
        file,
        fieldnames=greedy_results[0].keys()
    )

    writer.writeheader()
    writer.writerows(greedy_results)

print("\nGREEDY EXPERIMENTS COMPLETED!")
print("Total instances:", len(greedy_results))
print("Results saved to:", greedy_file)



def run_greedy_initial_sa_experiments(instances):

    methods = {
        "Add_Remove": generate_neighbor_add_remove,
        "Add_Remove_Swap": generate_neighbor_add_remove_swap
    }

    seeds = range(10)
    raw_results = []

    for instance_name, data in instances.items():

        print(f"\n{instance_name} Greedy Initial SA deneyleri başlıyor...")

        # Greedy başlangıç çözümünü oluştur
        greedy_solution = greedy_heuristic(data)

        for method_name, neighbor_function in methods.items():

            for seed in seeds:

                start_time = time.perf_counter()

                best_solution, best_profit = simulated_annealing(
                    data=data,
                    neighbor_function=neighbor_function,
                    seed=seed,
                    initial_solution=greedy_solution
                )

                end_time = time.perf_counter()

                runtime = end_time - start_time

                gap = (
                    (data["optimal"] - best_profit)
                    / data["optimal"]
                ) * 100

                raw_results.append({
                    "instance": instance_name,
                    "method": method_name,
                    "seed": seed,
                    "initial_profit": calculate_profit(
                        greedy_solution, data
                    ),
                    "best_profit": best_profit,
                    "optimal": data["optimal"],
                    "gap_percent": gap,
                    "runtime_seconds": runtime,
                    "feasible": is_feasible(best_solution, data)
                })

            print(f"{method_name} tamamlandı.")

    # Sonuçları kaydet
    results_folder = Path("results")
    results_folder.mkdir(exist_ok=True)

    raw_file = results_folder / "greedy_initial_sa_raw_results.csv"

    with open(raw_file, "w", newline="", encoding="utf-8") as file:

        writer = csv.DictWriter(
            file,
            fieldnames=raw_results[0].keys()
        )

        writer.writeheader()
        writer.writerows(raw_results)

    # Özet sonuçları hesapla
    summary_results = []

    for instance_name in instances:

        for method_name in methods:

            selected_results = [
                result for result in raw_results
                if result["instance"] == instance_name
                and result["method"] == method_name
            ]

            profits = [
                result["best_profit"]
                for result in selected_results
            ]

            gaps = [
                result["gap_percent"]
                for result in selected_results
            ]

            runtimes = [
                result["runtime_seconds"]
                for result in selected_results
            ]

            summary_results.append({
                "instance": instance_name,
                "method": method_name,
                "best_profit": max(profits),
                "mean_profit": statistics.mean(profits),
                "std_profit": statistics.stdev(profits),
                "mean_gap_percent": statistics.mean(gaps),
                "mean_runtime_seconds": statistics.mean(runtimes)
            })

    summary_file = (
        results_folder / "greedy_initial_sa_summary_results.csv"
    )

    with open(summary_file, "w", newline="", encoding="utf-8") as file:

        writer = csv.DictWriter(
            file,
            fieldnames=summary_results[0].keys()
        )

        writer.writeheader()
        writer.writerows(summary_results)

    print("\nGREEDY INITIAL SA EXPERIMENTS COMPLETED!")
    print("Total runs:", len(raw_results))
    print("Raw results:", raw_file)
    print("Summary results:", summary_file)

    return raw_results, summary_results


# GREEDY INITIAL SOLUTION + SA EXPERIMENTS

greedy_initial_raw, greedy_initial_summary = (
    run_greedy_initial_sa_experiments(instances)
)
