#airport flow

import simpy
import numpy as np
import Configuration

from Passenger import (
    Passenger,
    gen_checked_bags,
    gen_provincial_arrival_lead_time,
    gen_checkin_service_time,
    gen_security_service_time
)

class AirportSim:

    def __init__(self, seed=Configuration.RANDOM_SEED):

        # Simulation environment
        self.env = simpy.Environment()

        # Random number generator
        self.rand = np.random.default_rng(seed)

        # Unique passenger IDs
        self.next_passenger_id = 1

        # Check-in resources
        self.business_checkin = simpy.Resource(
            self.env,
            capacity=Configuration.BUSINESS_CHECKIN_COUNTERS
        )

        self.coach_checkin = simpy.Resource(
            self.env,
            capacity=Configuration.COACH_CHECKIN_COUNTERS
        )

        # Security resources
        self.business_security = simpy.Resource(
            self.env,
            capacity=Configuration.BUSINESS_SECURITY_LANES
        )

        self.coach_security = simpy.Resource(
            self.env,
            capacity=Configuration.COACH_SECURITY_LANES
        )

        # Commuter gate waiting pool
        self.commuter_gate_queue = []

        # Performance measures
        self.checkin_waits = {
            "business": [],
            "coach": []
        }
        self.security_waits = {
            "business": [],
            "coach": []
        }
        self.commuter_gate_waits = []

        self.checkin_busy_time = {
            "business": 0,
            "coach": 0
        }

        self.security_busy_time = {
            "business": 0,
            "coach": 0
        }

        self.max_checkin_queue = {
            "business": 0,
            "coach": 0
        }

        self.max_security_queue = {
            "business": 0,
            "coach": 0
        }

        # Financial measures
        self.ticket_revenue = 0
        self.refunds = 0

        self.commuter_operating_cost = 0
        self.provincial_operating_cost = 0

        # Passenger outcomes
        self.provincial_boarded = 0
        self.provincial_missed = 0

        self.commuter_boarded = 0
        self.commuter_left_behind = 0

        # Queue length monitoring
        self.current_checkin_queue = {
            "business": 0,
            "coach": 0
        }

        self.current_security_queue = {
            "business": 0,
            "coach": 0
        }

        self.queue_areas = {
            "checkin": {"business": 0, "coach": 0},
            "security": {"business": 0, "coach": 0}
        }

        self.last_queue_update = {
            "checkin": {"business": 0, "coach": 0},
            "security": {"business": 0, "coach": 0}
        }

        self.mean_queue_lengths = {
            "checkin": {"business": 0, "coach": 0},
            "security": {"business": 0, "coach": 0}
        }

        #track where prov passengers go
        self.provincial_generated = 0
        self.provincial_arrived = 0
        self.provincial_completed = 0
        # Track provincial passengers by their scheduled flight
        self.provincial_passengers_by_flight = {}

    def new_passenger_id(self):

        passenger_id = self.next_passenger_id
        self.next_passenger_id += 1

        return passenger_id

    def update_queue(self, station, passenger_class):

        current_time = self.env.now

        old_time = self.last_queue_update[station][passenger_class]

        elapsed = current_time - old_time

        old_length = self.current_checkin_queue[passenger_class] \
            if station == "checkin" \
            else self.current_security_queue[passenger_class]

        self.queue_areas[station][passenger_class] += (
                old_length * elapsed
        )

        self.last_queue_update[station][passenger_class] = current_time

    def change_queue(self, station, passenger_class, change):

        self.update_queue(station, passenger_class)

        if station == "checkin":
            self.current_checkin_queue[passenger_class] += change
            length = self.current_checkin_queue[passenger_class]
            self.max_checkin_queue[passenger_class] = max(
                self.max_checkin_queue[passenger_class], length
            )

        else:
            self.current_security_queue[passenger_class] += change
            length = self.current_security_queue[passenger_class]
            self.max_security_queue[passenger_class] = max(
                self.max_security_queue[passenger_class], length
            )

    def process_passenger(self, passenger):

        passenger_class = passenger.ticket_class

        # ----------------------------------------------
        #station 1: check-in

        if passenger_class == "business":
            resource = self.business_checkin
        else:
            resource = self.coach_checkin

        checkin_request = resource.request()

        if not checkin_request.triggered:
            self.change_queue("checkin", passenger_class, 1)

        checkin_queue_start = self.env.now

        yield checkin_request

        if self.env.now > checkin_queue_start:
            self.change_queue("checkin", passenger_class, -1)

        passenger.checkin_start = self.env.now

        self.checkin_waits[passenger_class].append(
            passenger.checkin_start - passenger.arrival_time
        )

        checkin_duration = gen_checkin_service_time(
            self.rand,
            passenger.num_bags
        )

        yield self.env.timeout(checkin_duration)

        passenger.checkin_end = self.env.now

        self.checkin_busy_time[passenger_class] += checkin_duration

        resource.release(checkin_request)

        # -----------------------------------------------------------------
        #station 2: security

        if passenger_class == "business":
            resource = self.business_security
        else:
            resource = self.coach_security

        security_request = resource.request()

        if not security_request.triggered:
            self.change_queue("security", passenger_class, 1)

        security_queue_start = self.env.now

        yield security_request

        if self.env.now > security_queue_start:
            self.change_queue("security", passenger_class, -1)

        passenger.security_start = self.env.now

        self.security_waits[passenger_class].append(
            passenger.security_start - passenger.checkin_end
        )

        security_duration = gen_security_service_time(self.rand)

        yield self.env.timeout(security_duration)

        passenger.security_end = self.env.now

        self.security_busy_time[passenger_class] += security_duration

        resource.release(security_request)

        # ----------------------------------------------------------------------
        #station 3: gate

        if passenger.passenger_type == "provincial":
            # Passenger has finished check-in and security. Their boarding outcome was already determined at departure.
            self.provincial_completed += 1

        else:
            passenger.gate_arrival = self.env.now
            self.commuter_gate_queue.append(passenger)

    # -------------------------------------------------------------
    #commuter arrivals

    def commuter_arrivals(self):

        while self.env.now < Configuration.SIMULATION_TIME:

            interarrival_time = self.rand.exponential(
                scale=Configuration.COMMUTER_MEAN_INTERARRIVAL
            )

            yield self.env.timeout(interarrival_time)

            if self.env.now >= Configuration.SIMULATION_TIME:
                break

            passenger = Passenger(
                passenger_id=self.new_passenger_id(),
                passenger_type="commuter",
                ticket_class="coach",
                arrival_time=self.env.now,
                ticket_price=Configuration.COMMUTER_TICKET_PRICE,
                num_bags=gen_checked_bags(
                    self.rand, "commuter"
                )
            )

            self.ticket_revenue += passenger.ticket_price

            self.env.process(self.process_passenger(passenger))


    # ------------------------------------------------------------------------------
    # provincial passengers

    def create_provincial_passenger(
            self, ticket_class, departure_time, ticket_price, lead_time
    ):

        arrival_time = departure_time - lead_time

        if arrival_time < 0:
            return

        yield self.env.timeout(
            arrival_time - self.env.now
        )

        passenger = Passenger(
            passenger_id=self.new_passenger_id(),
            passenger_type="provincial",
            ticket_class=ticket_class,
            arrival_time=self.env.now,
            ticket_price=ticket_price,
            num_bags=gen_checked_bags(
                self.rand, "provincial"
            ),
            flight_departure=departure_time,
            lead_time=lead_time
        )
        #trackign passengers
        self.provincial_generated += 1
        self.provincial_arrived += 1

        # Registering passenger with their scheduled flight
        if departure_time not in self.provincial_passengers_by_flight:
            self.provincial_passengers_by_flight[departure_time] = []

        self.provincial_passengers_by_flight[departure_time].append(passenger)

        self.ticket_revenue += passenger.ticket_price
        self.env.process(self.process_passenger(passenger))

    def gen_provincial_flight(self, departure_time):

        business_passengers = self.rand.binomial(
            Configuration.PROVINCIAL_BUSINESS_SEATS,
            Configuration.BUSINESS_OCCUPANCY
        )

        coach_passengers = self.rand.binomial(
            Configuration.PROVINCIAL_COACH_SEATS,
            Configuration.COACH_OCCUPANCY
        )

        passenger_groups = [
            ("business", business_passengers,
             Configuration.BUSINESS_TICKET_PRICE),

            ("coach", coach_passengers,
             Configuration.PROVINCIAL_COACH_TICKET_PRICE)
        ]

        for ticket_class, count, ticket_price in passenger_groups:

            for _ in range(count):

                lead_time = gen_provincial_arrival_lead_time(
                    self.rand
                )

                self.env.process(
                    self.create_provincial_passenger(
                        ticket_class,
                        departure_time,
                        ticket_price,
                        lead_time
                    )
                )

    def schedule_provincial_flights(self):

        departure_time = 0

        while departure_time < Configuration.SIMULATION_TIME:

            self.provincial_operating_cost += (
                Configuration.PROVINCIAL_FLIGHT_COST
            )

            self.gen_provincial_flight(departure_time)
            self.env.process(self.provincial_flight_departure(departure_time))

            departure_time += Configuration.PROVINCIAL_FLIGHT_INTERVAL

    # ----------------------------------------------------------------------
    #commuter flight departures

    def commuter_flight_schedule(self):

        yield self.env.timeout(Configuration.COMMUTER_FIRST_DEPARTURE)

        while self.env.now < Configuration.SIMULATION_TIME:

            # Small delay to allow passengers completing security
            # at this exact timestamp to enter the gate queue.
            yield self.env.timeout(0.000001)

            self.commuter_operating_cost += (
                Configuration.COMMUTER_FLIGHT_COST
            )

            # Board passengers in FIFO order
            self.commuter_gate_queue.sort(
                key=lambda p: p.gate_arrival
            )

            boarded = self.commuter_gate_queue[
                :Configuration.COMMUTER_SEATS
            ]

            remaining = self.commuter_gate_queue[
                Configuration.COMMUTER_SEATS:
            ]

            for passenger in boarded:

                passenger.boarded = True
                self.commuter_boarded += 1

                self.commuter_gate_waits.append(
                    self.env.now - passenger.gate_arrival
                )

            self.commuter_left_behind += len(remaining)

            self.commuter_gate_queue = remaining

            yield self.env.timeout(
                Configuration.COMMUTER_FLIGHT_INTERVAL
                - 0.000001
            )

    # ------------------------------------------------------------------------
    #running simulation \/

    def run(self):

        self.env.process(self.commuter_arrivals())
        self.schedule_provincial_flights()
        self.env.process(self.commuter_flight_schedule())

        self.env.run(until=Configuration.SIMULATION_TIME)

        # Finalize time-weighted queue length calculations
        for station in ["checkin", "security"]:

            for passenger_class in ["business", "coach"]:

                self.update_queue(station, passenger_class)

                self.mean_queue_lengths[station][passenger_class] = (
                        self.queue_areas[station][passenger_class]
                        / Configuration.SIMULATION_TIME
                )

        return self.get_results()

    # -------------------------------------------------------------------
    #results

    def get_results(self):

        horizon = Configuration.SIMULATION_TIME

        checkin_capacity = {
            "business": Configuration.BUSINESS_CHECKIN_COUNTERS,
            "coach": Configuration.COACH_CHECKIN_COUNTERS
        }

        security_capacity = {
            "business": Configuration.BUSINESS_SECURITY_LANES,
            "coach": Configuration.COACH_SECURITY_LANES
        }

        checkin_utilization = {}

        security_utilization = {}

        for passenger_class in ["business", "coach"]:

            checkin_utilization[passenger_class] = (
                    self.checkin_busy_time[passenger_class]
                    / (checkin_capacity[passenger_class] * horizon)
            )

            security_utilization[passenger_class] = (
                    self.security_busy_time[passenger_class]
                    / (security_capacity[passenger_class] * horizon)
            )

        staffing_cost = (
                Configuration.CHECKIN_AGENT_WAGE
                * horizon / 60
                * (
                        Configuration.BUSINESS_CHECKIN_COUNTERS
                        + Configuration.COACH_CHECKIN_COUNTERS
                )
        )

        flight_cost = (
                self.commuter_operating_cost
                + self.provincial_operating_cost
        )

        net_profit = (
                self.ticket_revenue
                - self.refunds
                - flight_cost
                - staffing_cost
        )

        return {

            "revenue": self.ticket_revenue,
            "refunds": self.refunds,
            "staffing_cost": staffing_cost,
            "flight_cost": flight_cost,
            "net_profit": net_profit,

            "checkin_waits": self.checkin_waits,
            "security_waits": self.security_waits,
            "commuter_gate_waits": self.commuter_gate_waits,

            "checkin_utilization": checkin_utilization,
            "security_utilization": security_utilization,

            "mean_queue_lengths": self.mean_queue_lengths,
            "max_checkin_queue": self.max_checkin_queue,
            "max_security_queue": self.max_security_queue,

            "provincial_boarded": self.provincial_boarded,
            "provincial_missed": self.provincial_missed,

            "commuter_boarded": self.commuter_boarded,
            "commuter_left_behind": self.commuter_left_behind,

            #tests
            "provincial_generated": self.provincial_generated,
            "provincial_arrived": self.provincial_arrived,
            "provincial_completed": self.provincial_completed,


        }

    #bording decision based on passenger security completion time
    def finalize_provincial_flight(self, departure_time):
        passengers = self.provincial_passengers_by_flight.get(
            departure_time, []
        )

        for passenger in passengers:

            # Prevent passengers from being counted more than once
            if passenger.boarded or passenger.missed_flight:
                continue

            # Passengers who completed security by departure can board
            if (
                    passenger.security_end is not None
                    and passenger.security_end <= departure_time
            ):

                passenger.boarded = True
                self.provincial_boarded += 1

            else:

                passenger.missed_flight = True
                self.provincial_missed += 1

                # Apply refund rule
                if passenger.lead_time >= Configuration.REFUND_LEAD_TIME:

                    passenger.refund = passenger.ticket_price
                    self.refunds += passenger.refund

    #
    def provincial_flight_departure(self, departure_time):
        # Small delay allows security completions at the exact departure timestamp to be recorded first.
        yield self.env.timeout(departure_time - self.env.now + 0.000001)
        self.finalize_provincial_flight(departure_time)


