import csv
from datetime import datetime
import json
import math
from pathlib import Path
import statistics

import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import t as student_t

import Configuration
from Airport import AirportSim


PILOT_REPLICATIONS = 10
MINIMUM_FINAL_REPLICATIONS = 30
MAXIMUM_FINAL_REPLICATIONS = 100
TARGET_RELATIVE_HALF_WIDTH = 0.05
RANDOM_SEED = Configuration.RANDOM_SEED
OUTPUT_ROOT = Path(__file__).resolve().parent / "phase3_phase4_results"

POLICIES = {
    "Baseline": {
        "business_checkin_counters": 1,
        "commuter_checkin_counters": 3,
        "business_security_lanes": 1,
        "coach_security_lanes": 2,
        "commuter_flight_interval": 60
    },
    "Add one coach check-in agent": {
        "business_checkin_counters": 1,
        "commuter_checkin_counters": 4,
        "business_security_lanes": 1,
        "coach_security_lanes": 2,
        "commuter_flight_interval": 60
    },
    "Reallocate check-in agents 2/2": {
        "business_checkin_counters": 2,
        "commuter_checkin_counters": 2,
        "business_security_lanes": 1,
        "coach_security_lanes": 2,
        "commuter_flight_interval": 60
    },
    "Six check-in agents 2/4": {
        "business_checkin_counters": 2,
        "commuter_checkin_counters": 4,
        "business_security_lanes": 1,
        "coach_security_lanes": 2,
        "commuter_flight_interval": 60
    }
}

DEMAND_LEVELS = {
    "Low": 30,
    "Baseline": 40,
    "High": 50
}

KPI_NAMES = [
    "commuter_checkin_wait_minutes",
    "provincial_miss_percent",
    "checkin_utilization_percent",
    "net_profit"
]


def average(values):
    return statistics.fmean(values) if values else 0.0


def extract_replication_row(
        phase,
        scenario,
        demand_level,
        commuter_arrival_rate,
        replication,
        seed,
        policy,
        results
):
    commuter_checkin_wait = average(
        results["checkin_waits"]["coach"]
    )
    provincial_total = (
        results["provincial_boarded"]
        + results["provincial_missed"]
    )
    provincial_miss_percent = (
        100 * results["provincial_missed"] / provincial_total
        if provincial_total else 0.0
    )
    checkin_utilization_percent = 100 * average([
        results["checkin_utilization"]["business"],
        results["checkin_utilization"]["coach"]
    ])

    return {
        "phase": phase,
        "scenario": scenario,
        "demand_level": demand_level,
        "commuter_arrival_rate": commuter_arrival_rate,
        "replication": replication,
        "seed": seed,
        "business_checkin_counters":
            policy["business_checkin_counters"],
        "commuter_checkin_counters":
            policy["commuter_checkin_counters"],
        "business_security_lanes":
            policy["business_security_lanes"],
        "coach_security_lanes":
            policy["coach_security_lanes"],
        "commuter_flight_interval":
            policy["commuter_flight_interval"],
        "commuter_checkin_wait_minutes": commuter_checkin_wait,
        "provincial_miss_percent": provincial_miss_percent,
        "checkin_utilization_percent": checkin_utilization_percent,
        "net_profit": results["net_profit"],
        "ticket_revenue": results["revenue"],
        "refunds": results["refunds"],
        "staffing_cost": results["staffing_cost"],
        "flight_cost": results["flight_cost"],
        "average_business_checkin_wait": average(
            results["checkin_waits"]["business"]
        ),
        "average_commuter_security_wait": average(
            results["security_waits"]["coach"]
        ),
        "average_commuter_gate_wait": average(
            results["commuter_gate_waits"]
        ),
        "business_checkin_utilization": 100 * (
            results["checkin_utilization"]["business"]
        ),
        "commuter_checkin_utilization": 100 * (
            results["checkin_utilization"]["coach"]
        ),
        "business_security_utilization": 100 * (
            results["security_utilization"]["business"]
        ),
        "commuter_security_utilization": 100 * (
            results["security_utilization"]["coach"]
        ),
        "provincial_boarded": results["provincial_boarded"],
        "provincial_missed": results["provincial_missed"],
        "commuter_boarded": results["commuter_boarded"],
        "commuter_left_behind": results["commuter_left_behind"]
    }


def run_replication(
        phase,
        scenario,
        demand_level,
        commuter_arrival_rate,
        replication,
        seed,
        policy
):
    simulation = AirportSim(
        seed=seed,
        business_checkin_counters=policy["business_checkin_counters"],
        commuter_checkin_counters=policy["commuter_checkin_counters"],
        business_security_lanes=policy["business_security_lanes"],
        coach_security_lanes=policy["coach_security_lanes"],
        commuter_flight_interval=policy["commuter_flight_interval"],
        commuter_arrival_rate=commuter_arrival_rate
    )
    results = simulation.run()
    return extract_replication_row(
        phase,
        scenario,
        demand_level,
        commuter_arrival_rate,
        replication,
        seed,
        policy,
        results
    )


def confidence_interval(values):
    count = len(values)
    if count < 2:
        raise ValueError("At least two replications are required.")
    mean = average(values)
    standard_deviation = statistics.stdev(values)
    critical_value = student_t.ppf(0.975, count - 1)
    half_width = critical_value * standard_deviation / math.sqrt(count)
    return {
        "mean": mean,
        "standard_deviation": standard_deviation,
        "ci_low": mean - half_width,
        "ci_high": mean + half_width,
        "half_width": half_width
    }


def summarize_rows(rows, scenario, demand_level):
    summaries = []
    for kpi in KPI_NAMES:
        values = [
            row[kpi]
            for row in rows
            if row["scenario"] == scenario
            and row["demand_level"] == demand_level
        ]
        statistics_result = confidence_interval(values)
        summaries.append({
            "scenario": scenario,
            "demand_level": demand_level,
            "kpi": kpi,
            "replications": len(values),
            **statistics_result
        })
    return summaries


def select_final_replication_count(pilot_rows):
    required_counts = []
    for scenario in POLICIES:
        for kpi in KPI_NAMES:
            values = [
                row[kpi]
                for row in pilot_rows
                if row["scenario"] == scenario
            ]
            result = confidence_interval(values)
            target = max(
                TARGET_RELATIVE_HALF_WIDTH * abs(result["mean"]),
                0.01
            )
            required = math.ceil(
                (result["standard_deviation"] * student_t.ppf(
                    0.975,
                    len(values) - 1
                ) / target) ** 2
            )
            required_counts.append(required)

    required_count = max(required_counts)
    return min(
        MAXIMUM_FINAL_REPLICATIONS,
        max(MINIMUM_FINAL_REPLICATIONS, required_count)
    )


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def plot_policy_kpis(summary_rows, output_path):
    labels = {
        "commuter_checkin_wait_minutes":
            "Average commuter check-in wait (minutes)",
        "provincial_miss_percent":
            "Provincial passengers missed (%)",
        "checkin_utilization_percent":
            "Check-in utilization (%)",
        "net_profit":
            "Net profit ($)"
    }
    figure, axes = plt.subplots(2, 2, figsize=(14, 10))
    for axis, kpi in zip(axes.flat, KPI_NAMES):
        selected = [
            row for row in summary_rows
            if row["demand_level"] == "Baseline"
            and row["kpi"] == kpi
        ]
        axis.errorbar(
            [row["scenario"] for row in selected],
            [row["mean"] for row in selected],
            yerr=[row["half_width"] for row in selected],
            fmt="o",
            capsize=5
        )
        axis.set_ylabel(labels[kpi])
        axis.tick_params(axis="x", rotation=25)
        axis.grid(True, alpha=0.3)
    figure.suptitle("Baseline and alternative policy comparison")
    figure.tight_layout()
    figure.savefig(output_path, dpi=150)
    plt.close(figure)


def plot_sensitivity(summary_rows, output_path, scenarios):
    selected = [
        row for row in summary_rows
        if row["kpi"] == "net_profit"
    ]
    figure, axis = plt.subplots(figsize=(10, 6))
    for scenario in scenarios:
        scenario_rows = [
            row for row in selected
            if row["scenario"] == scenario
        ]
        ordered = sorted(
            scenario_rows,
            key=lambda row: DEMAND_LEVELS[row["demand_level"]]
        )
        axis.errorbar(
            [DEMAND_LEVELS[row["demand_level"]] for row in ordered],
            [row["mean"] for row in ordered],
            yerr=[row["half_width"] for row in ordered],
            label=scenario,
            marker="o",
            capsize=5
        )
    axis.set_xlabel("Commuter arrival rate (passengers/hour)")
    axis.set_ylabel("Net profit ($)")
    axis.grid(True, alpha=0.3)
    axis.legend()
    figure.tight_layout()
    figure.savefig(output_path, dpi=150)
    plt.close(figure)


def create_report(
        output_directory,
        summary_rows,
        sensitivity_summary_rows,
        final_replications,
        recommended_policy
):
    baseline_rows = [
        row for row in summary_rows
        if row["scenario"] == "Baseline"
        and row["demand_level"] == "Baseline"
    ]
    alternative_rows = [
        row for row in summary_rows
        if row["scenario"] != "Baseline"
        and row["demand_level"] == "Baseline"
    ]
    sensitivity_rows = sensitivity_summary_rows

    def table(rows):
        output = [
            "| Scenario | KPI | Mean | 95% CI |",
            "|---|---|---:|---:|"
        ]
        for row in rows:
            output.append(
                f"| {row['scenario']} | {row['kpi']} | "
                f"{row['mean']:,.3f} | "
                f"[{row['ci_low']:,.3f}, {row['ci_high']:,.3f}] |"
            )
        return "\n".join(output)

    report = [
        "# Phase 3 and Phase 4 Report",
        "",
        "## Phase 3: Verification and Baseline Analysis",
        "",
        "### Verification evidence",
        "",
        "- Automated tests cover provincial boarding at departure, late completion, "
        "refund eligibility, duplicate-flight finalization, custom resource "
        "capacities, configurable demand, and overall wait-time calculation.",
        "- Passenger-conservation checks verify that generated provincial "
        "passengers arrive and are assigned a boarded or missed outcome.",
        "- Resource-state checks verify that resource usage never exceeds the "
        "configured capacity.",
        "- The model uses a consistent FIFO queue discipline and a small "
        "departure-time delay to record simultaneous security completions.",
        "",
        "### Replication design",
        "",
        f"- Pilot replications: {PILOT_REPLICATIONS}.",
        f"- Final replications: {final_replications}.",
        "- Independent random-number seeds were generated from a controlled "
        "master seed.",
        "- The final replication count was selected from pilot variability using "
        "a 5% relative 95% confidence-interval half-width target.",
        "- All policies used the same replication count and seven-day horizon.",
        "",
        "### Baseline KPI estimates",
        "",
        table(baseline_rows),
        "",
        "## Phase 4: Experimentation and Decision Making",
        "",
        "### Alternative policies",
        "",
        "The alternatives change only check-in staffing and allocation:",
        "",
        "- Add one coach check-in agent.",
        "- Reallocate the four baseline agents to two business and two coach.",
        "- Use six agents, allocated two business and four coach.",
        "",
        "### Alternative results",
        "",
        table(alternative_rows),
        "",
        "### Focused sensitivity analysis",
        "",
        "Commuter demand was varied from 30 to 50 passengers/hour for the "
        "baseline and recommended policy.",
        "",
        table(sensitivity_rows),
        "",
        "### Recommendation",
        "",
        f"The recommended policy is **{recommended_policy}** based on the "
        "principal KPI evidence. The comparison should be interpreted together "
        "with waiting time, provincial missed-flight percentage, utilization, "
        "and net profit rather than using an arbitrary weighted score.",
        "",
        "### Limitations",
        "",
        "- No real airport data were provided for empirical validation.",
        "- The model records ticket revenue when a passenger arrives, even if "
        "the passenger later misses or is left behind.",
        "- Security staffing costs are not included in the current net-profit "
        "calculation.",
        "- The current model uses a fixed commuter seat capacity of 40.",
        "",
        "### Reproducibility",
        "",
        "- Run `py -3.12 Phase3Phase4.py`.",
        "- Replication-level output is in `replications.csv`.",
        "- Summary statistics are in `summary.csv`.",
        "- The random seed and all policy inputs are recorded in the output.",
        ""
    ]

    (output_directory / "report.md").write_text(
        "\n".join(report),
        encoding="utf-8"
    )


def run_analysis():
    randomizer = np.random.default_rng(RANDOM_SEED)
    output_directory = OUTPUT_ROOT / datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )
    output_directory.mkdir(parents=True)

    pilot_rows = []
    for scenario, policy in POLICIES.items():
        for replication in range(1, PILOT_REPLICATIONS + 1):
            seed = int(randomizer.integers(0, 2**32 - 1))
            pilot_rows.append(run_replication(
                "pilot",
                scenario,
                "Baseline",
                DEMAND_LEVELS["Baseline"],
                replication,
                seed,
                policy
            ))

    final_replications = select_final_replication_count(pilot_rows)

    final_rows = []
    for scenario, policy in POLICIES.items():
        for replication in range(1, final_replications + 1):
            seed = int(randomizer.integers(0, 2**32 - 1))
            final_rows.append(run_replication(
                "final",
                scenario,
                "Baseline",
                DEMAND_LEVELS["Baseline"],
                replication,
                seed,
                policy
            ))

    policy_summary_rows = []
    for scenario in POLICIES:
        policy_summary_rows.extend(summarize_rows(
            final_rows,
            scenario,
            "Baseline"
        ))

    policy_profit = {
        row["scenario"]: row["mean"]
        for row in policy_summary_rows
        if row["kpi"] == "net_profit"
    }
    recommended_policy = max(policy_profit, key=policy_profit.get)

    sensitivity_scenarios = ["Baseline"]
    if recommended_policy != "Baseline":
        sensitivity_scenarios.append(recommended_policy)

    sensitivity_rows = []
    for scenario in sensitivity_scenarios:
        policy = POLICIES[scenario]
        for demand_level, arrival_rate in DEMAND_LEVELS.items():
            for replication in range(1, final_replications + 1):
                seed = int(randomizer.integers(0, 2**32 - 1))
                sensitivity_rows.append(run_replication(
                    "sensitivity",
                    scenario,
                    demand_level,
                    arrival_rate,
                    replication,
                    seed,
                    policy
                ))

    sensitivity_summary_rows = []
    for scenario in sensitivity_scenarios:
        for demand_level in DEMAND_LEVELS:
            sensitivity_summary_rows.extend(summarize_rows(
                sensitivity_rows,
                scenario,
                demand_level
            ))
    summary_rows = policy_summary_rows + sensitivity_summary_rows

    all_rows = pilot_rows + final_rows + sensitivity_rows
    write_csv(output_directory / "replications.csv", all_rows)
    write_csv(output_directory / "summary.csv", summary_rows)
    write_csv(
        output_directory / "sensitivity_summary.csv",
        sensitivity_summary_rows
    )

    plot_policy_kpis(
        policy_summary_rows,
        output_directory / "policy_kpis.png"
    )
    plot_sensitivity(
        sensitivity_summary_rows,
        output_directory / "demand_sensitivity.png",
        sensitivity_scenarios
    )

    create_report(
        output_directory,
        policy_summary_rows,
        sensitivity_summary_rows,
        final_replications,
        recommended_policy
    )

    metadata = {
        "random_seed": RANDOM_SEED,
        "pilot_replications": PILOT_REPLICATIONS,
        "final_replications": final_replications,
        "target_relative_half_width": TARGET_RELATIVE_HALF_WIDTH,
        "recommended_policy": recommended_policy,
        "policies": POLICIES,
        "demand_levels": DEMAND_LEVELS
    }
    (output_directory / "metadata.json").write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8"
    )

    print(f"Phase 3 and Phase 4 results: {output_directory}")
    print(f"Final replications per scenario: {final_replications}")
    print(f"Recommended policy: {recommended_policy}")
    return output_directory


if __name__ == "__main__":
    run_analysis()
