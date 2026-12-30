"""Check individual availability, rest periods, team composition and weekly minimums."""


def is_available(doctor, shift):
    """Check restrictions that do not depend on previous assignments."""
    shift_date = shift.day.isoformat()
    if shift_date in doctor.unavailable_dates or shift.shift_type not in doctor.allowed_shifts:
        return False

    weekday_blocked = shift.day.weekday() in doctor.unavailable_weekdays
    if weekday_blocked and shift_date not in doctor.available_dates:
        return False

    for period in doctor.availability_periods:
        if period["start"] <= shift_date <= period["end"]:
            if shift.shift_type not in period["allowed_shifts"]:
                return False
    return doctor.max_shifts != 0 and doctor.max_weekly_shifts != 0


def can_work(doctor, shift, assigned_shifts):
    """Check the doctor's previous shifts in chronological order."""
    if doctor.max_shifts is not None and len(assigned_shifts) >= doctor.max_shifts:
        return False
    if doctor.max_weekly_shifts is not None:
        weekly_count = sum(previous.week == shift.week for previous in assigned_shifts)
        if weekly_count >= doctor.max_weekly_shifts:
            return False
    if not assigned_shifts:
        return True

    last_shift = assigned_shifts[-1]
    days_since_last_shift = (shift.day - last_shift.day).days
    if days_since_last_shift == 0:
        return False
    if days_since_last_shift == 1 and last_shift.shift_type == "night":
        if shift.shift_type == "day" and doctor.rest_after_night:
            return False
        if shift.shift_type == "night" and not doctor.consecutive_nights_allowed:
            return False

    max_days = doctor.max_consecutive_days
    if max_days and len(assigned_shifts) >= max_days:
        # With one shift per day, consecutive dates leave no room for a day off.
        first_day_in_streak = assigned_shifts[-max_days].day
        if (shift.day - first_day_in_streak).days == max_days:
            return False
    return True


def team_meets_requirements(team, shift):
    team_ids = {team_member.doctor_id for team_member in team}
    for first_id, second_id in shift.forbidden_pairs:
        if first_id in team_ids and second_id in team_ids:
            return False

    team_qualifications = set()
    for doctor in team:
        if team_ids.intersection(doctor.cannot_work_with):
            return False
        if doctor.must_work_with and team_ids.isdisjoint(doctor.must_work_with):
            return False
        team_qualifications.update(doctor.qualifications)
    return team_qualifications.issuperset(shift.required_qualifications)


def weekly_minimums_met(doctors, shifts_by_doctor, week):
    for doctor in doctors:
        weekly_shifts = [shift for shift in shifts_by_doctor[doctor.doctor_id] if shift.week == week]
        day_count = sum(shift.shift_type == "day" for shift in weekly_shifts)
        night_count = len(weekly_shifts) - day_count
        if len(weekly_shifts) < doctor.min_weekly_shifts:
            return False
        if day_count < doctor.min_weekly_day_shifts or night_count < doctor.min_weekly_night_shifts:
            return False
    return True
