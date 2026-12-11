
import unittest
from types import SimpleNamespace

from Airport import AirportSim
import Configuration
from PolicyExperiment import average_wait_time

class TestProvincialFlightOutcomes(unittest.TestCase):

    def setUp(self):
        self.sim = AirportSim(seed=42)
        self.departure_time = 100

    def create_passenger(
            self,
            security_end,
            lead_time=60,
            ticket_price=500
    ):
        return SimpleNamespace(
            security_end=security_end,
            flight_departure=self.departure_time,
            boarded=False,
            missed_flight=False,
            lead_time=lead_time,
            ticket_price=ticket_price,
            refund=0
        )

    def test_passenger_boards_if_security_completed_before_departure(self):

        passenger = self.create_passenger(security_end=95)

        self.sim.provincial_passengers_by_flight[self.departure_time] = [
            passenger
        ]

        self.sim.finalize_provincial_flight(self.departure_time)

        self.assertTrue(passenger.boarded)
        self.assertFalse(passenger.missed_flight)
        self.assertEqual(self.sim.provincial_boarded, 1)
        self.assertEqual(self.sim.provincial_missed, 0)

    def test_passenger_boards_if_security_completed_exactly_at_departure(self):

        passenger = self.create_passenger(security_end=100)

        self.sim.provincial_passengers_by_flight[self.departure_time] = [
            passenger
        ]

        self.sim.finalize_provincial_flight(self.departure_time)

        self.assertTrue(passenger.boarded)
        self.assertEqual(self.sim.provincial_boarded, 1)

    def test_passenger_misses_if_security_completed_after_departure(self):

        passenger = self.create_passenger(security_end=105)

        self.sim.provincial_passengers_by_flight[self.departure_time] = [
            passenger
        ]

        self.sim.finalize_provincial_flight(self.departure_time)

        self.assertTrue(passenger.missed_flight)
        self.assertFalse(passenger.boarded)
        self.assertEqual(self.sim.provincial_missed, 1)

    def test_passenger_still_processing_at_departure_misses_flight(self):

        passenger = self.create_passenger(security_end=None)

        self.sim.provincial_passengers_by_flight[self.departure_time] = [
            passenger
        ]

        self.sim.finalize_provincial_flight(self.departure_time)

        self.assertTrue(passenger.missed_flight)
        self.assertEqual(self.sim.provincial_missed, 1)

    def test_refund_given_when_lead_time_is_at_least_90_minutes(self):

        passenger = self.create_passenger(
            security_end=105,
            lead_time=100,
            ticket_price=500
        )

        self.sim.provincial_passengers_by_flight[self.departure_time] = [
            passenger
        ]

        self.sim.finalize_provincial_flight(self.departure_time)

        self.assertTrue(passenger.missed_flight)
        self.assertEqual(passenger.refund, 500)
        self.assertEqual(self.sim.refunds, 500)

    def test_no_refund_when_lead_time_is_below_90_minutes(self):

        passenger = self.create_passenger(
            security_end=105,
            lead_time=60,
            ticket_price=500
        )

        self.sim.provincial_passengers_by_flight[self.departure_time] = [
            passenger
        ]

        self.sim.finalize_provincial_flight(self.departure_time)

        self.assertTrue(passenger.missed_flight)
        self.assertEqual(passenger.refund, 0)
        self.assertEqual(self.sim.refunds, 0)

    def test_passenger_is_not_counted_twice(self):

        passenger = self.create_passenger(security_end=95)

        self.sim.provincial_passengers_by_flight[self.departure_time] = [
            passenger
        ]

        self.sim.finalize_provincial_flight(self.departure_time)
        self.sim.finalize_provincial_flight(self.departure_time)

        self.assertEqual(self.sim.provincial_boarded, 1)
        self.assertEqual(self.sim.provincial_missed, 0)


class TestCheckinCounterConfiguration(unittest.TestCase):

    def test_custom_counter_counts_set_resources_and_staffing_cost(self):
        sim = AirportSim(
            seed=42,
            business_checkin_counters=2,
            commuter_checkin_counters=4
        )

        results = sim.get_results()

        self.assertEqual(sim.business_checkin.capacity, 2)
        self.assertEqual(sim.coach_checkin.capacity, 4)
        self.assertEqual(
            results["staffing_cost"],
            Configuration.CHECKIN_AGENT_WAGE
            * Configuration.SIMULATION_TIME / 60 * 6
        )


class TestPolicyConfiguration(unittest.TestCase):

    def test_security_and_commuter_frequency_are_configurable(self):
        sim = AirportSim(
            seed=42,
            business_security_lanes=2,
            coach_security_lanes=3,
            commuter_flight_interval=45
        )

        self.assertEqual(sim.business_security.capacity, 2)
        self.assertEqual(sim.coach_security.capacity, 3)
        self.assertEqual(sim.commuter_flight_interval, 45)

        results = sim.get_results()
        self.assertEqual(results["security_utilization"]["business"], 0)
        self.assertEqual(results["security_utilization"]["coach"], 0)


class TestDemandConfiguration(unittest.TestCase):

    def test_commuter_arrival_rate_is_configurable(self):
        sim = AirportSim(
            seed=42,
            commuter_arrival_rate=50
        )

        self.assertEqual(sim.commuter_arrival_rate, 50)
        self.assertEqual(sim.commuter_mean_interarrival, 60 / 50)


class TestExperimentWaitMetric(unittest.TestCase):

    def test_average_wait_time_combines_all_wait_observations(self):
        results = {
            "checkin_waits": {
                "business": [1, 3],
                "coach": [5]
            },
            "security_waits": {
                "business": [7],
                "coach": [9]
            },
            "commuter_gate_waits": [11]
        }

        self.assertEqual(average_wait_time(results), 6)


class TestVerificationEvidence(unittest.TestCase):

    def test_passenger_conservation(self):
        sim = AirportSim(seed=42)
        results = sim.run()

        self.assertEqual(
            results["provincial_generated"],
            results["provincial_arrived"]
        )
        self.assertEqual(
            results["provincial_boarded"]
            + results["provincial_missed"],
            results["provincial_arrived"]
        )

    def test_resource_state_consistency(self):
        sim = AirportSim(seed=42)
        sim.run()

        self.assertLessEqual(
            sim.business_checkin.count,
            sim.business_checkin.capacity
        )
        self.assertLessEqual(
            sim.coach_checkin.count,
            sim.coach_checkin.capacity
        )
        self.assertLessEqual(
            sim.business_security.count,
            sim.business_security.capacity
        )
        self.assertLessEqual(
            sim.coach_security.count,
            sim.coach_security.capacity
        )

    def test_higher_checkin_capacity_reduces_wait(self):
        low_capacity = AirportSim(
            seed=42,
            commuter_checkin_counters=1
        ).run()
        high_capacity = AirportSim(
            seed=42,
            commuter_checkin_counters=5
        ).run()

        low_capacity_wait = average_wait_time(low_capacity)
        high_capacity_wait = average_wait_time(high_capacity)

        self.assertGreater(
            low_capacity_wait,
            high_capacity_wait
        )


if __name__ == "__main__":
    unittest.main()
