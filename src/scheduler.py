from rules import can_work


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

    for doctor in available_doctors:
        schedule.append((current_shift, doctor))
        generate_schedule(doctors, shifts, schedule, results)

        schedule.pop()


