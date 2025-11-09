import simpy
import random

LOG_BATCH_SIZE = 100


def run_simulation(params, log_queue):
    random.seed(params['random_seed'])
    START_TIME_HOUR = params['start_time_hour']
    SIM_TIME = params['sim_duration_hours'] * 60
    NUM_KIOSKS = params['num_kiosks']
    KITCHEN_ASSEMBLY_STATIONS = params['kitchen_assembly_stations']
    KITCHEN_FRY_STATIONS = params['kitchen_fry_stations']
    KITCHEN_GRILL_STATIONS = params['kitchen_grill_stations']
    KITCHEN_DRINK_STATIONS = params['kitchen_drink_stations']
    FRY_TIME_PER_ITEM = params['fry_time_per_item']
    GRILL_TIME_PER_ITEM = params['grill_time_per_item']
    DRINK_TIME_PER_ITEM = params['drink_time_per_item']
    ASSEMBLY_TIME_PER_ITEM = params['assembly_time_per_item']
    KIOSK_SERVICE_TIME_MEAN = params['kiosk_service_time_mean']
    KIOSK_SERVICE_TIME_STD = params['kiosk_service_time_std']
    MAX_QUEUE_TOLERANCE = params['max_queue_tolerance']
    KIOSK_MTTF = params['kiosk_mttf']
    FAILURE_REASONS = params['failure_reasons']
    SCHEDULE = params['schedule']
    stats = {
        "wait_times_kiosk": [], "queue_lengths_over_time": [], "kiosk_utilization": [],
        "customers_served": 0, "food_wait_times": [], "total_times_in_system": [],
        "kitchen_queue_lengths_over_time": [], "customers_lost": 0
    }
    failure_types = [r[0] for r in FAILURE_REASONS]
    failure_repair_times = {r[0]: r[1] for r in FAILURE_REASONS}
    failure_probabilities = [r[2] for r in FAILURE_REASONS]

    def time_to_minutes(time_str):
        h, m = map(int, time_str.split(':'))
        return (h - START_TIME_HOUR) * 60 + m

    SCHEDULE_IN_MINUTES = [(time_to_minutes(s), time_to_minutes(e), c) for s, e, c in SCHEDULE]

    def get_arrival_rate_from_schedule(time):
        for start, end, rate in SCHEDULE_IN_MINUTES:
            if start <= time < end: return rate / 60.0
        return 0.0

    def format_time(minutes):
        h = int((minutes // 60) + START_TIME_HOUR)
        m = int(minutes % 60)
        return f"{h:02d}:{m:02d}"

    class FastFoodRestaurant:
        def __init__(self, env):
            self.env = env
            self.kiosks = simpy.Resource(env, capacity=NUM_KIOSKS)
            self.fry_station = simpy.Resource(env, capacity=KITCHEN_FRY_STATIONS)
            self.grill_station = simpy.Resource(env, capacity=KITCHEN_GRILL_STATIONS)
            self.drink_station = simpy.Resource(env, capacity=KITCHEN_DRINK_STATIONS)
            self.assembly_station = simpy.Resource(env, capacity=KITCHEN_ASSEMBLY_STATIONS)

        def order_at_kiosk(self):
            yield self.env.timeout(max(0.1, random.normalvariate(KIOSK_SERVICE_TIME_MEAN, KIOSK_SERVICE_TIME_STD)))

        def prepare_food(self, order_items):
            tasks = []
            if order_items.get('fries', 0) > 0: tasks.append(
                self.env.process(self._cook_item(self.fry_station, FRY_TIME_PER_ITEM * order_items['fries'])))
            if order_items.get('burgers', 0) > 0: tasks.append(
                self.env.process(self._cook_item(self.grill_station, GRILL_TIME_PER_ITEM * order_items['burgers'])))
            if order_items.get('drinks', 0) > 0: tasks.append(
                self.env.process(self._cook_item(self.drink_station, DRINK_TIME_PER_ITEM * order_items['drinks'])))
            yield simpy.AllOf(self.env, tasks)
            with self.assembly_station.request() as req:
                yield req
                yield self.env.timeout(
                    max(0.1, random.expovariate(1.0 / (ASSEMBLY_TIME_PER_ITEM * sum(order_items.values())))))

        def _cook_item(self, station, time):
            with station.request() as req: yield req; yield self.env.timeout(max(0.1, random.expovariate(1.0 / time)))

    def kiosk_failure_generator(env, restaurant):
        while True:
            yield env.timeout(random.expovariate(1.0 / KIOSK_MTTF))
            with restaurant.kiosks.request() as request:
                yield request
                reason = random.choices(failure_types, weights=failure_probabilities, k=1)[0]
                repair_time = max(1.0, random.expovariate(1.0 / failure_repair_times[reason]))
                log_queue.put(
                    f"[{format_time(env.now)}] !!! УВАГА: Кіоск вийшов з ладу! Причина: '{reason}'. Ремонт: {repair_time:.2f} хв.")
                yield env.timeout(repair_time)
                log_queue.put(f"[{format_time(env.now)}] --- ІНФО: Кіоск відремонтовано. Причина: '{reason}'.")

    def customer_process(env, customer_id, restaurant):
        log_queue.put(f"[{format_time(env.now)}] Клієнт №{customer_id} прибув.")
        if len(restaurant.kiosks.queue) >= MAX_QUEUE_TOLERANCE:
            stats['customers_lost'] += 1
            log_queue.put(
                f"[{format_time(env.now)}] --- Клієнт №{customer_id} пішов геть (черга: {len(restaurant.kiosks.queue)}).")
            return
        arrival_time = env.now
        with restaurant.kiosks.request() as request:
            yield request
            kiosk_enter_time = env.now
            wait_time = kiosk_enter_time - arrival_time
            stats['wait_times_kiosk'].append(wait_time)
            log_queue.put(
                f"[{format_time(kiosk_enter_time)}] Клієнт №{customer_id} біля каси (очікування: {wait_time:.2f} хв).")
            yield env.process(restaurant.order_at_kiosk())
            order_finished_time = env.now
            log_queue.put(f"[{format_time(order_finished_time)}] Клієнт №{customer_id} зробив замовлення.")
            order_items = {k: v for k, v in {'fries': random.choices([0, 1, 2], weights=[0.1, 0.7, 0.2])[0],
                                             'burgers': random.choices([1, 2], weights=[0.8, 0.2])[0],
                                             'drinks': random.choices([1, 2], weights=[0.9, 0.1])[0]}.items() if v > 0}
            yield env.process(restaurant.prepare_food(order_items))
            pickup_time = env.now
            stats['food_wait_times'].append(pickup_time - order_finished_time)
            stats['total_times_in_system'].append(pickup_time - arrival_time)
            stats['customers_served'] += 1
            log_queue.put(
                f"[{format_time(pickup_time)}] Клієнт №{customer_id} отримав замовлення. Загальний час: {(pickup_time - arrival_time):.2f} хв.")

    def monitor_queues(env, restaurant):
        while True:
            stats['queue_lengths_over_time'].append(len(restaurant.kiosks.queue))
            stats['kiosk_utilization'].append((restaurant.kiosks.count / NUM_KIOSKS) * 100)
            stats['kitchen_queue_lengths_over_time'].append(len(restaurant.assembly_station.queue))
            yield env.timeout(1)

    def setup(env):
        restaurant = FastFoodRestaurant(env)
        env.process(monitor_queues(env, restaurant))
        if KIOSK_MTTF > 0: env.process(kiosk_failure_generator(env, restaurant))
        customer_id = 0
        while True:
            rate = get_arrival_rate_from_schedule(env.now)
            if rate > 0:
                yield env.timeout(random.expovariate(rate))
                customer_id += 1
                env.process(customer_process(env, customer_id, restaurant))
            else:
                yield env.timeout(1)

    env = simpy.Environment()
    env.process(setup(env))
    env.run(until=SIM_TIME)
    return stats