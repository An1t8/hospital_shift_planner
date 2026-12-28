import multiprocessing as mp
import time

from scheduler import (
    get_available_doctors,
    get_available_combinations,
    generate_schedule
)
from rules import has_required_qualifications, has_valid_relationships

def create_tasks(doctors, shifts):
    tasks = []

    if not shifts:
        return [[]]

    first_shift = shifts[0]

    available_doctors = get_available_doctors(
        doctors, first_shift, []
    )

    doctor_groups = get_available_combinations(
        available_doctors, first_shift
    )

    for group in doctor_groups:

        if not has_required_qualifications(group, first_shift):
            continue

        if not has_valid_relationships(group):
            continue

        schedule = [(first_shift, group)]
        tasks.append(schedule)

    return tasks

def run_parallel(doctors, shifts, config):
    start_time = time.monotonic()

    tasks = create_tasks(doctors, shifts)

    if not tasks:
        return []

    workers = min(config.get("processes", 2), len(tasks))

    ctx = mp.get_context("spawn")

    with ctx.Manager() as manager:
        results = manager.list()
        lock = manager.Lock()
        jobs = []

        for task in tasks:
            jobs.append((
                doctors, shifts, task, results,
                config, start_time, lock
            ))

        with ctx.Pool(workers) as pool:
            pending = pool.starmap_async(
                generate_schedule, jobs, chunksize=1
            )

            if config.get("mode") == "TIMEOUT":
                remaining = config["timeout"] - (time.monotonic() - start_time)

                pending.wait(max(0, remaining))

                if pending.ready():
                    pending.get()
            else:
                pending.get()

        return results[:]