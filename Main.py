#running the sim

from Airport import AirportSim

import numpy as np
import Configuration


def main():

    sim = AirportSim(seed=Configuration.RANDOM_SEED)

    results = sim.run()

    print("\n========== AIRPORT SIMULATION RESULTS ==========\n")

    print("Financial Results")
    print(f"Ticket Revenue: ${results['revenue']:,.2f}")
    print(f"Refunds: ${results['refunds']:,.2f}")
    print(f"Flight Costs: ${results['flight_cost']:,.2f}")
    print(f"Staffing Costs: ${results['staffing_cost']:,.2f}")
    print(f"Net Profit: ${results['net_profit']:,.2f}")

    print("\nProvincial Passenger Results")  #---------------------------------------------------------------------
    print(f"Passengers Boarded: {results['provincial_boarded']}")
    print(f"Passengers Missed: {results['provincial_missed']}")

    print("\nCommuter Passenger Results")  #---------------------------------------------------------------------
    print(f"Passengers Boarded: {results['commuter_boarded']}")
    print(f"Passengers Left Behind: {results['commuter_left_behind']}")


    print("\nWaiting Times")  #---------------------------------------------------------------------
    print("Business Check-in:", np.mean(results["checkin_waits"]["business"]))
    print("Coach Check-in:", np.mean(results["checkin_waits"]["coach"]))
    print("Business Security:", np.mean(results["security_waits"]["business"]))
    print("Coach Security:", np.mean(results["security_waits"]["coach"]))
    print("Commuter Gate:", np.mean(results["commuter_gate_waits"]))

    print("\nResource Utilization") #---------------------------------------------------------------------
    print("Check-in:", results['checkin_utilization'])
    print("Security:", results['security_utilization'])

    print("\nAverage Queue Lengths")   #---------------------------------------------------------------------

    print(results['mean_queue_lengths'])

    print("\nMaximum Queue Lengths")  #---------------------------------------------------------------------

    print("Check-in:", results['max_checkin_queue'])
    print("Security:", results['max_security_queue'])


    print("\nPROVINCIAL PASSENGER VERIFICATION")  #---------------------------------
    print("Generated:", results["provincial_generated"])
    print("Arrived:", results["provincial_arrived"])
    print("Completed processing:", results["provincial_completed"])


if __name__ == "__main__":
    main()
