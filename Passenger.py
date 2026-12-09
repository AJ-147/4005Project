import numpy as np
import Configuration

class Passenger:

    def __init__(
            self,
            passenger_id,
            passenger_type,
            ticket_class,
            arrival_time,
            ticket_price,
            num_bags,
            flight_departure=None,
            lead_time=None
    ):

        self.passenger_id = passenger_id

        # passenger info
        self.passenger_type = passenger_type
        self.ticket_class = ticket_class

        # arrival and flight info
        self.arrival_time = arrival_time
        self.flight_departure = flight_departure
        self.lead_time = lead_time

        # baggage and ticket info
        self.ticket_price = ticket_price
        self.num_bags = num_bags

        # station timestamps
        self.checkin_start = None
        self.checkin_end = None

        self.security_start = None
        self.security_end = None

        self.gate_arrival = None

        # final passenger outcome
        self.boarded = False
        self.missed_flight = False
        self.refund = 0

#gen num of checked bags
def gen_checked_bags(rand, passenger_type):
    u = rand.random()

    if passenger_type == "commuter":

        if u < 0.70:
            return 0
        elif u < 0.95:
            return 1
        else:
            return 2

    elif passenger_type == "provincial":

        if u < 0.30:
            return 0
        elif u < 0.80:
            return 1
        else:
            return 2

    else:
        raise ValueError("Unknown passenger type")

#generate provincial arrival times
def gen_provincial_arrival_lead_time(rand):
    mean = Configuration.PROVINCIAL_ARRIVAL_MEAN

    standard_deviation = np.sqrt(
        Configuration.PROVINCIAL_ARRIVAL_VARIANCE
    )

    lower = Configuration.PROVINCIAL_ARRIVAL_MIN
    upper = Configuration.PROVINCIAL_ARRIVAL_MAX

    while True:

        value = rand.normal(
            loc=mean,
            scale=standard_deviation
        )

        if lower <= value <= upper:
            return value

#gen total checkin service time
def gen_checkin_service_time(rand, num_bags):
    boarding_pass_time = rand.exponential(scale=2.0)

    bag_processing_time = sum(
        rand.exponential(scale=1.0)
        for _ in range(num_bags)
    )

    other_delay_time = rand.exponential(scale=3.0)

    return (
            boarding_pass_time
            + bag_processing_time
            + other_delay_time
    )

#gen time in security line
def gen_security_service_time(rand):
    return rand.exponential(scale=3.0)
