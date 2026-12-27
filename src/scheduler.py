from rules import can_work
from itertools import combinations

def get_available_doctors(doctors, shift, schedule):
    available_doctors = []
    for doctor in doctors:
        if can_work(doctor, shift, schedule):
            available_doctors.append(doctor)
    return available_doctors



def generate_schedule(doctors, shifts, schedule, results):
    if len(schedule) == len(shifts):
        results.append(schedule.copy())
        return

    current_shift = shifts[len(schedule)]

    available_doctors = get_available_doctors(doctors, current_shift, schedule)
    doctor_groups = get_available_combinations(available_doctors, current_shift)

    for group in doctor_groups:
        schedule.append((current_shift, group))
        generate_schedule(doctors, shifts, schedule, results)
        schedule.pop()



def get_available_combinations(available_doctors, shift):
    count = shift.required_doctors
    return combinations(available_doctors, count)

