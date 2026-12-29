from datetime import timedelta


def count_shifts(doctor, schedule):
    count =0

    for assigned_shift, assigned_group in schedule:
        for assigned_doctor in assigned_group:
            if assigned_doctor.doctor_id == doctor.doctor_id:
                count += 1

    return count

def count_weekly_shifts(doctor, schedule, week):
    count = 0

    for assigned_shift, assigned_group in schedule:

        assigned_week = assigned_shift.day.isocalendar()[:2]

        if assigned_week == week:
            for assigned_doctor in assigned_group:
                if assigned_doctor.doctor_id == doctor.doctor_id:
                    count += 1

    return count


def worked_previous_night(doctor, shift, schedule):
    for assigned_shift, assigned_group in schedule:
        if shift.day - assigned_shift.day == timedelta(days=1):
            if assigned_shift.shift_type == "night":
                for assigned_doctor in assigned_group:
                    if assigned_doctor.doctor_id == doctor.doctor_id:
                        return True

    return False

def count_consecutive_days(doctor, shift, schedule):
    worked_days = set()


    for assigned_shift, assigned_group in schedule:
        for assigned_doctor in assigned_group:
            if assigned_doctor.doctor_id == doctor.doctor_id:
                worked_days.add(assigned_shift.day)

    count =0

    while shift.day - timedelta(days= count+1) in worked_days:
        count += 1

    return count


def can_work(doctor, shift, schedule):

    if doctor.doctor_id in shift.blocked_ids:
        return False

    if shift.day.isoformat() in doctor.unavailable_dates:
        return False

    if shift.day.weekday() in doctor.unavailable_weekdays:
        return False

    if shift.shift_type not in doctor.allowed_shifts:
        return False

    if doctor.max_shifts is not None:
        if count_shifts(doctor, schedule) >= doctor.max_shifts:
            return False

    if doctor.max_weekly_shifts is not None:
        week = shift.day.isocalendar()[:2]

        if count_weekly_shifts(doctor, schedule, week) >= doctor.max_weekly_shifts:
            return False

    if doctor.rest_after_night or not doctor.consecutive_nights_allowed:
        if worked_previous_night(doctor, shift, schedule):

            if doctor.rest_after_night and shift.shift_type == "day":
                return False

            if not doctor.consecutive_nights_allowed and shift.shift_type == "night":
                return False

    if doctor.max_consecutive_days is not None:
        if count_consecutive_days(doctor, shift, schedule) >= doctor.max_consecutive_days:
            return False

    for assigned_shift, assigned_group in schedule:

        if assigned_shift.day == shift.day:

            for assigned_doctor in assigned_group:

                if assigned_doctor.doctor_id == doctor.doctor_id:
                    return False

    return True


def has_min_shifts(doctors, schedule):
    weeks = set()

    for shift, group in schedule:
        week = shift.day.isocalendar()[:2]
        weeks.add(week)

    for doctor in doctors:
        if count_shifts(doctor, schedule) < doctor.min_shifts:
            return False

        if doctor.min_weekly_shifts > 0:
            for week in weeks:
                if count_weekly_shifts(doctor, schedule, week) < doctor.min_weekly_shifts:
                    return False

    return True

def has_valid_relationships(group):
    group_ids = []

    for doctor in group:
        group_ids.append(doctor.doctor_id)

    for doctor in group:
        for forbidden_id in doctor.cannot_work_with:
            if forbidden_id in group_ids:
                return False

        if doctor.must_work_with:
            found = False

            for required_id in doctor.must_work_with:
                if required_id in group_ids:
                    found = True
                    break

            if not found:
                return False

    return True

def has_required_qualifications(group, shift):
    for qualification in shift.required_qualifications:
        found = False

        for doctor in group:
            if qualification in doctor.qualifications:
                found = True
                break

        if not found:
            return False

    return True