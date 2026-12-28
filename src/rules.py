
def count_shifts(doctor, schedule):
    count =0

    for assigned_shift, assigned_group in schedule:
        for assigned_doctor in assigned_group:
            if assigned_doctor.doctor_id == doctor.doctor_id:
                count += 1

    return count

def can_work(doctor, shift, schedule):

    if shift.day.isoformat() in doctor.unavailable_dates:
        return False

    if shift.day.weekday() in doctor.unavailable_weekdays:
        return False

    if shift.shift_type not in doctor.allowed_shifts:
        return False

    if doctor.max_shifts is not None:
        if count_shifts(doctor, schedule) >= doctor.max_shifts:
            return False


    for assigned_shift, assigned_group in schedule:
        if assigned_shift.day == shift.day:
            for assigned_doctor in assigned_group:
                if assigned_doctor.doctor_id == doctor.doctor_id:
                    return False

    return True


def has_min_shifts(doctors, schedule):
    for doctor in doctors:
        if count_shifts(doctor, schedule) < doctor.min_shifts:
            return False

    return True