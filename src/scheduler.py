from itertools import combinations
import time
import logging

from rules import (
    can_work,
    has_min_shifts,
    has_required_qualifications,
    has_valid_relationships
)


def get_available_doctors(doctors, shift, schedule):
    available_doctors = []

    for doctor in doctors:
        if can_work(doctor, shift, schedule):
            available_doctors.append(doctor)
    return available_doctors

def get_available_combinations(available_doctors, shift):
    count = shift.required_doctors

    for group in combinations(available_doctors, count):
        group_ids = set()
        for doctor in group:
            group_ids.add(doctor.doctor_id)
        valid = True

        for first_id, second_id in shift.forbidden_pairs:

            if first_id in group_ids and second_id in group_ids:
                valid = False
                break
        if valid:
            yield group

def should_stop(config, start_time, stop_event, pause_event):
    while True:
        if stop_event.is_set():
            return True

        if config.get("mode") == "TIMEOUT":
            elapsed_time = time.monotonic() - start_time

            if elapsed_time >= config["timeout"]:
                stop_event.set()
                return True
        if not pause_event.is_set():
            return False
        stop_event.wait(0.1)


def generate_schedule(doctors, shifts, schedule, results,
                      config, start_time, lock, stop_event,
                      pause_event, worker_id, counts):

    if should_stop(config, start_time, stop_event, pause_event):
        return
    if len(schedule) == len(shifts):

        if has_min_shifts(doctors, schedule):

            with lock:
                if stop_event.is_set():
                    return

                if config.get("mode") == "TIMEOUT":
                    if time.monotonic() - start_time >= config["timeout"]:
                        stop_event.set()
                        return
                if config.get("mode") == "LIMIT":
                    if len(results) >= config["limit"]:
                        stop_event.set()
                        return
                results.append(schedule.copy())
                counts[worker_id] += 1
                if counts[worker_id] % 1000 == 0:
                    logging.info(
                        f"Progress: {counts[worker_id]} schedules found."
                    )

                if config.get("mode") == "LIMIT":
                    if len(results) >= config["limit"]:
                        stop_event.set()
        return

    current_shift = shifts[len(schedule)]
    available_doctors = get_available_doctors(
        doctors, current_shift, schedule)

    doctor_groups = get_available_combinations(
        available_doctors, current_shift)
    for group in doctor_groups:

        if should_stop(config, start_time, stop_event, pause_event):
            return
        if not has_required_qualifications(group, current_shift):
            continue

        if not has_valid_relationships(group):
            continue
        schedule.append((current_shift, group))

        generate_schedule(
            doctors, shifts, schedule, results,
            config, start_time, lock, stop_event,
            pause_event, worker_id, counts
        )
        schedule.pop()