

def can_work(doctor, shift, schedule):
    for assigned_shift, assigned_group in schedule:
        if assigned_shift.day == shift.day:
            for assigned_doctor in assigned_group:
                if assigned_doctor.doctor_id == doctor.doctor_id:
                    return False

    return True

