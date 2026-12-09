
import unittest
from types import SimpleNamespace

from Airport import AirportSim
import Configuration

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


if __name__ == "__main__":
    unittest.main()
