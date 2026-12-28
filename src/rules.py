

def can_work(doctor, shift, schedule):

    if shift.day.isoformat() in doctor.unavailable_dates:
        return False

    if shift.day.weekday() in doctor.unavailable_weekdays:
        return False

    if shift.shift_type not in doctor.allowed_shifts:
        return False

    for assigned_shift, assigned_group in schedule:
        if assigned_shift.day == shift.day:
            for assigned_doctor in assigned_group:
                if assigned_doctor.doctor_id == doctor.doctor_id:
                    return False

    return True

