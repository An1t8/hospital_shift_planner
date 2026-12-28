from itertools import combinations
from rules import (
    can_work,
    has_min_shifts,
    has_required_qualifications,
    has_valid_relationships
)
import time

def get_available_doctors(doctors, shift, schedule):
    available_doctors = []
    for doctor in doctors:
        if can_work(doctor, shift, schedule):
            available_doctors.append(doctor)
    return available_doctors



def should_stop(results, config, start_time):
    mode = config.get("mode", "ALL")

    if mode == "LIMIT":
        if len(results) >= config["limit"]:
            return True

    if mode == "TIMEOUT":
        elapsed_time = time.monotonic() - start_time

        if elapsed_time >= config["timeout"]:
            return True

    return False


def generate_schedule(doctors, shifts, schedule, results,
                      config, start_time, lock):

    if should_stop(results, config, start_time):
        return

    if len(schedule) == len(shifts):
        if has_min_shifts(doctors, schedule):

            with lock:
                if not should_stop(results, config, start_time):
                    results.append(schedule.copy())

        return

    current_shift = shifts[len(schedule)]

    available_doctors = get_available_doctors(
        doctors, current_shift, schedule
    )

    doctor_groups = get_available_combinations(
        available_doctors, current_shift
    )

    for group in doctor_groups:

        if should_stop(results, config, start_time):
            return

        if not has_required_qualifications(group, current_shift):
            continue

        if not has_valid_relationships(group):
            continue

        schedule.append((current_shift, group))

        generate_schedule(
            doctors, shifts, schedule, results,
            config, start_time, lock
        )

        schedule.pop()


def get_available_combinations(available_doctors, shift):
    count = shift.required_doctors
    return combinations(available_doctors, count)

