import csv
from datetime import datetime
import json
import math
from pathlib import Path
import statistics
from time import perf_counter

import matplotlib.pyplot as plt
import numpy as np

import Configuration
from Airport import AirportSim


SIMULATION_RUNS = 50
RANDOM_SEED = Configuration.RANDOM_SEED

CHECKIN_AGENT_TOTAL_RANGE = (2, 6)
BUSINESS_CHECKIN_SHARE_RANGE = (0.2, 0.8)

SECURITY_LANE_TOTAL_RANGE = (2, 6)
BUSINESS_SECURITY_SHARE_RANGE = (0.2, 0.8)

COMMUTER_FLIGHT_INTERVAL_RANGE = (30, 90)

OUTPUT_ROOT = Path(__file__).resolve().parent / "policy_experiment_results"


def validate_settings():
    if SIMULATION_RUNS < 1:
        raise ValueError("SIMULATION_RUNS must be at least 1.")

    for name, bounds in [
        ("CHECKIN_AGENT_TOTAL_RANGE", CHECKIN_AGENT_TOTAL_RANGE),
        ("SECURITY_LANE_TOTAL_RANGE", SECURITY_LANE_TOTAL_RANGE),
        ("COMMUTER_FLIGHT_INTERVAL_RANGE", COMMUTER_FLIGHT_INTERVAL_RANGE)
    ]:
        minimum, maximum = bounds
        if minimum > maximum or minimum < 1:
            raise ValueError(f"{name} must be a positive, ascending range.")

    for name, bounds in [
        ("BUSINESS_CHECKIN_SHARE_RANGE", BUSINESS_CHECKIN_SHARE_RANGE),
        ("BUSINESS_SECURITY_SHARE_RANGE", BUSINESS_SECURITY_SHARE_RANGE)
    ]:
        minimum, maximum = bounds
        if minimum < 0 or maximum > 1 or minimum > maximum:
            raise ValueError(f"{name} must be an ascending range from 0 to 1.")

    for total_range, share_range, name in [
        (
            CHECKIN_AGENT_TOTAL_RANGE,
            BUSINESS_CHECKIN_SHARE_RANGE,
            "check-in agents"
        ),
        (
            SECURITY_LANE_TOTAL_RANGE,
            BUSINESS_SECURITY_SHARE_RANGE,
            "security lanes"
        )
    ]:
        if total_range[0] < 2:
            raise ValueError(f"At least two {name} are needed for both classes.")
        for total in range(total_range[0], total_range[1] + 1):
            minimum_business = max(1, math.ceil(total * share_range[0]))
            maximum_business = min(
                total - 1,
                math.floor(total * share_range[1])
            )
            if minimum_business > maximum_business:
                raise ValueError(
                    f"The business allocation range cannot be applied to "
                    f"{total} {name}."
                )


def sample_allocation(total, business_share_range, randomizer):
    minimum_business = max(
        1,
        math.ceil(total * business_share_range[0])
    )
    maximum_business = min(
        total - 1,
        math.floor(total * business_share_range[1])
    )
    business_count = int(
        randomizer.integers(minimum_business, maximum_business + 1)
    )
    return business_count, total - business_count


def average(values):
    return statistics.fmean(values) if values else 0.0


def average_wait_time(results):
    waits = []
    for passenger_class in ["business", "coach"]:
        waits.extend(results["checkin_waits"][passenger_class])
        waits.extend(results["security_waits"][passenger_class])
    waits.extend(results["commuter_gate_waits"])
    return average(waits)


def json_default(value):
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"Cannot serialize {type(value).__name__} to JSON.")


def create_summary_row(run_number, seed, scenario, results):
    return {
        "run": run_number,
        "seed": seed,
        **scenario,
        "ticket_revenue": results["revenue"],
        "refunds": results["refunds"],
        "staffing_cost": results["staffing_cost"],
        "flight_cost": results["flight_cost"],
        "net_profit": results["net_profit"],
        "average_business_checkin_wait": average(
            results["checkin_waits"]["business"]
        ),
        "average_commuter_checkin_wait": average(
            results["checkin_waits"]["coach"]
        ),
        "average_business_security_wait": average(
            results["security_waits"]["business"]
        ),
        "average_commuter_security_wait": average(
            results["security_waits"]["coach"]
        ),
        "average_commuter_gate_wait": average(
            results["commuter_gate_waits"]
        ),
        "average_wait_time": average_wait_time(results),
        "business_checkin_utilization":
            results["checkin_utilization"]["business"],
        "commuter_checkin_utilization":
            results["checkin_utilization"]["coach"],
        "business_security_utilization":
            results["security_utilization"]["business"],
        "commuter_security_utilization":
            results["security_utilization"]["coach"],
        "average_business_checkin_queue":
            results["mean_queue_lengths"]["checkin"]["business"],
        "average_commuter_checkin_queue":
            results["mean_queue_lengths"]["checkin"]["coach"],
        "average_business_security_queue":
            results["mean_queue_lengths"]["security"]["business"],
        "average_commuter_security_queue":
            results["mean_queue_lengths"]["security"]["coach"],
        "max_business_checkin_queue":
            results["max_checkin_queue"]["business"],
        "max_commuter_checkin_queue":
            results["max_checkin_queue"]["coach"],
        "max_business_security_queue":
            results["max_security_queue"]["business"],
        "max_commuter_security_queue":
            results["max_security_queue"]["coach"],
        "provincial_boarded": results["provincial_boarded"],
        "provincial_missed": results["provincial_missed"],
        "commuter_boarded": results["commuter_boarded"],
        "commuter_left_behind": results["commuter_left_behind"],
        "provincial_generated": results["provincial_generated"],
        "provincial_arrived": results["provincial_arrived"],
        "provincial_completed": results["provincial_completed"]
    }


def changed_policy_settings(scenario):
    baseline_checkin_total = (
        Configuration.BUSINESS_CHECKIN_COUNTERS
        + Configuration.COACH_CHECKIN_COUNTERS
    )
    baseline_security_total = (
        Configuration.BUSINESS_SECURITY_LANES
        + Configuration.COACH_SECURITY_LANES
    )
    baseline = {
        "Total check-in agents": (
            baseline_checkin_total,
            scenario["checkin_agent_total"]
        ),
        "Check-in allocation (business/commuter)": (
            (
                Configuration.BUSINESS_CHECKIN_COUNTERS,
                Configuration.COACH_CHECKIN_COUNTERS
            ),
            (
                scenario["business_checkin_agents"],
                scenario["commuter_checkin_agents"]
            )
        ),
        "Total security lanes": (
            baseline_security_total,
            scenario["security_lane_total"]
        ),
        "Security allocation (business/commuter)": (
            (
                Configuration.BUSINESS_SECURITY_LANES,
                Configuration.COACH_SECURITY_LANES
            ),
            (
                scenario["business_security_lanes"],
                scenario["commuter_security_lanes"]
            )
        ),
        "Commuter flight interval (minutes)": (
            Configuration.COMMUTER_FLIGHT_INTERVAL,
            scenario["commuter_flight_interval_minutes"]
        )
    }

    return [
        f"{name}: {before} -> {after}"
        for name, (before, after) in baseline.items()
        if before != after
    ]


def print_policy_settings(scenario, indent="  "):
    print(
        f"{indent}Check-in agents: {scenario['checkin_agent_total']} total "
        f"(business {scenario['business_checkin_agents']}, "
        f"commuter {scenario['commuter_checkin_agents']})"
    )
    print(
        f"{indent}Security lanes: {scenario['security_lane_total']} total "
        f"(business {scenario['business_security_lanes']}, "
        f"commuter {scenario['commuter_security_lanes']})"
    )
    print(
        f"{indent}Commuter flight interval: "
        f"{scenario['commuter_flight_interval_minutes']} minutes "
        f"({scenario['commuter_flights_per_hour']:.2f} flights/hour)"
    )


def plot_results(summary_rows, output_path, metric, metric_label, title):
    plots = [
        (
            "checkin_agent_total",
            "Total active check-in agents"
        ),
        (
            "business_checkin_share_percent",
            "Business share of check-in agents (%)"
        ),
        (
            "security_lane_total",
            "Total security lanes"
        ),
        (
            "business_security_share_percent",
            "Business share of security lanes (%)"
        ),
        (
            "commuter_flight_interval_minutes",
            "Minutes between commuter flights"
        )
    ]

    figure, axes = plt.subplots(2, 3, figsize=(15, 9))
    for axis, (key, label) in zip(axes.flat, plots):
        axis.scatter(
            [row[key] for row in summary_rows],
            [row[metric] for row in summary_rows]
        )
        axis.set_xlabel(label)
        axis.set_ylabel(metric_label)
        axis.grid(True, alpha=0.3)

    axes.flat[-1].set_visible(False)
    figure.suptitle(title)
    figure.tight_layout()
    figure.savefig(output_path, dpi=150)
    plt.close(figure)


def run_experiment():
    validate_settings()

    experiment_started = perf_counter()
    randomizer = np.random.default_rng(RANDOM_SEED)
    run_directory = OUTPUT_ROOT / datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )
    run_directory.mkdir(parents=True)

    detailed_results = []
    summary_rows = []

    for run_number in range(1, SIMULATION_RUNS + 1):
        seed = int(randomizer.integers(0, 2**32 - 1))

        checkin_total = int(randomizer.integers(
            CHECKIN_AGENT_TOTAL_RANGE[0],
            CHECKIN_AGENT_TOTAL_RANGE[1] + 1
        ))
        business_checkin, commuter_checkin = sample_allocation(
            checkin_total,
            BUSINESS_CHECKIN_SHARE_RANGE,
            randomizer
        )

        security_total = int(randomizer.integers(
            SECURITY_LANE_TOTAL_RANGE[0],
            SECURITY_LANE_TOTAL_RANGE[1] + 1
        ))
        business_security, commuter_security = sample_allocation(
            security_total,
            BUSINESS_SECURITY_SHARE_RANGE,
            randomizer
        )

        commuter_flight_interval = int(randomizer.integers(
            COMMUTER_FLIGHT_INTERVAL_RANGE[0],
            COMMUTER_FLIGHT_INTERVAL_RANGE[1] + 1
        ))

        scenario = {
            "checkin_agent_total": checkin_total,
            "business_checkin_agents": business_checkin,
            "commuter_checkin_agents": commuter_checkin,
            "business_checkin_share_percent":
                100 * business_checkin / checkin_total,
            "security_lane_total": security_total,
            "business_security_lanes": business_security,
            "commuter_security_lanes": commuter_security,
            "business_security_share_percent":
                100 * business_security / security_total,
            "commuter_flight_interval_minutes": commuter_flight_interval,
            "commuter_flights_per_hour": 60 / commuter_flight_interval
        }

        simulation = AirportSim(
            seed=seed,
            business_checkin_counters=business_checkin,
            commuter_checkin_counters=commuter_checkin,
            business_security_lanes=business_security,
            coach_security_lanes=commuter_security,
            commuter_flight_interval=commuter_flight_interval
        )
        run_started = perf_counter()
        results = simulation.run()
        runtime_seconds = perf_counter() - run_started
        detailed_result = {
            "run": run_number,
            "seed": seed,
            "runtime_seconds": runtime_seconds,
            "average_wait_time": average_wait_time(results),
            "policy_settings": scenario,
            "results": results
        }
        detailed_results.append(detailed_result)

        detail_path = run_directory / f"run_{run_number:03}.json"
        with detail_path.open("w", encoding="utf-8") as result_file:
            json.dump(
                detailed_result,
                result_file,
                indent=2,
                default=json_default
            )

        summary_rows.append(
            {
                **create_summary_row(
                    run_number,
                    seed,
                    scenario,
                    results
                ),
                "runtime_seconds": runtime_seconds
            }
        )
        print(
            f"Run {run_number}/{SIMULATION_RUNS}: "
            f"net profit=${results['net_profit']:,.2f}, "
            f"average wait={average_wait_time(results):,.2f} minutes, "
            f"run time={runtime_seconds:.3f} seconds"
        )
        changes = changed_policy_settings(scenario)
        if changes:
            print("  Changed from baseline: " + "; ".join(changes))
        else:
            print("  Changed from baseline: none")
        print_policy_settings(scenario)

    summary_path = run_directory / "summary.csv"
    with summary_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=summary_rows[0].keys())
        writer.writeheader()
        writer.writerows(summary_rows)

    profit_graph_path = run_directory / "policy_comparison.png"
    plot_results(
        summary_rows,
        profit_graph_path,
        "net_profit",
        "Net profit ($)",
        "Simulation net profit by policy setting"
    )

    wait_graph_path = run_directory / "policy_wait_time_comparison.png"
    plot_results(
        summary_rows,
        wait_graph_path,
        "average_wait_time",
        "Average wait time (minutes)",
        "Simulation wait time by policy setting"
    )

    best_run = max(detailed_results, key=lambda run: run["results"]["net_profit"])
    print(
        f"\nMost profitable: Run {best_run['run']} "
        f"with net profit "
        f"${best_run['results']['net_profit']:,.2f}"
    )
    print("Winning policy settings:")
    print_policy_settings(best_run["policy_settings"])
    winning_changes = changed_policy_settings(best_run["policy_settings"])
    print(
        "  Changed from baseline: "
        + ("; ".join(winning_changes) if winning_changes else "none")
    )

    best_wait_run = min(
        detailed_results,
        key=lambda run: run["average_wait_time"]
    )
    print(
        f"\nLowest average wait time: Run {best_wait_run['run']} "
        f"with {best_wait_run['average_wait_time']:,.2f} minutes"
    )
    print("Lowest-wait policy settings:")
    print_policy_settings(best_wait_run["policy_settings"])
    best_wait_changes = changed_policy_settings(
        best_wait_run["policy_settings"]
    )
    print(
        "  Changed from baseline: "
        + ("; ".join(best_wait_changes) if best_wait_changes else "none")
    )

    total_runtime_seconds = perf_counter() - experiment_started
    print(
        f"\nTotal experiment run time: "
        f"{total_runtime_seconds:.3f} seconds"
    )
    print(f"\nDetailed results and summary: {run_directory}")
    print(f"Profit comparison graph: {profit_graph_path}")
    print(f"Wait-time comparison graph: {wait_graph_path}")
    return detailed_results


if __name__ == "__main__":
    run_experiment()
