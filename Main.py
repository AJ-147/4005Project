from Airport import AirportSim

import matplotlib.pyplot as plt
import numpy as np
import Configuration


def run_counter_experiments():
    counter_values = np.arange(
        Configuration.MIN_CHECKIN_COUNTERS,
        Configuration.MAX_CHECKIN_COUNTERS + 1
    )
    randomizer = np.random.default_rng(Configuration.RANDOM_SEED)
    commuter_counters = np.resize(counter_values, Configuration.SIMULATION_RUNS)
    business_counters = np.resize(counter_values, Configuration.SIMULATION_RUNS)
    randomizer.shuffle(commuter_counters)
    randomizer.shuffle(business_counters)

    experiment_results = []
    for run_index in range(Configuration.SIMULATION_RUNS):
        sim = AirportSim(
            seed=Configuration.RANDOM_SEED + run_index,
            business_checkin_counters=int(business_counters[run_index]),
            commuter_checkin_counters=int(commuter_counters[run_index])
        )
        results = sim.run()
        experiment_results.append({
            "run": run_index + 1,
            "business_counters": sim.business_checkin_counters,
            "commuter_counters": sim.commuter_checkin_counters,
            "revenue": results["revenue"]
        })

    return experiment_results


def plot_results(experiment_results):
    for counter_type, label, filename in [
        ("commuter_counters", "Commuter check-in counters",
         "ticket_revenue_by_commuter_counters.png"),
        ("business_counters", "Business check-in counters",
         "ticket_revenue_by_business_counters.png")
    ]:
        counts = [result[counter_type] for result in experiment_results]
        revenues = [result["revenue"] for result in experiment_results]

        plt.figure()
        plt.scatter(counts, revenues)
        plt.title(f"Ticket Revenue vs. {label}")
        plt.xlabel(label)
        plt.ylabel("Ticket revenue ($)")
        plt.xticks(range(
            Configuration.MIN_CHECKIN_COUNTERS,
            Configuration.MAX_CHECKIN_COUNTERS + 1
        ))
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(filename)

    plt.show()


def main():
    experiment_results = run_counter_experiments()

    print("\n========== AIRPORT COUNTER EXPERIMENTS ==========\n")
    for result in experiment_results:
        print(
            f"Run {result['run']:2}: "
            f"Commuter counters={result['commuter_counters']}, "
            f"Business counters={result['business_counters']}, "
            f"Ticket revenue=${result['revenue']:,.2f}"
        )

    plot_results(experiment_results)


if __name__ == "__main__":
    main()
