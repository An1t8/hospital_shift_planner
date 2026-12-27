

def can_work(doctor, shift, schedule):
    for assigned_shift, assigned_doctor in schedule:
        if assigned_shift.day == shift.day:
            if assigned_doctor.doctor_id == doctor.doctor_id:
                return False

    return True


