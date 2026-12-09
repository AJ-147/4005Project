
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


if __name__ == "__main__":
    unittest.main()
