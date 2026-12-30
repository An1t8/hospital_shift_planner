from datetime import date
from models import Doctor, Shift

from rules import is_available, team_meets_requirements


def diagnose(config: dict, doctors: list[Doctor], shifts: list[Shift]) -> list[str]:
    issues = []
    daily_staffing = {}
    weeks_with_shifts = set()
    for shift in shifts:
        weeks_with_shifts.add(shift.week)
        available_doctors = [candidate for candidate in doctors if is_available(candidate, shift)]
        required_count = shift.required_doctors
        shift_label = f"{shift.day} {shift.shift_type}"
        if len(available_doctors) < required_count:
            issues.append(f"{shift_label}: need {required_count}, available {len(available_doctors)}.")
        only_one_team = len(available_doctors) == required_count
        if only_one_team and not team_meets_requirements(available_doctors, shift):
            issues.append(f"{shift_label}: the only available team violates a pairing or skill rule.")
        for skill in shift.required_qualifications:
            if not any(skill in candidate.qualifications for candidate in available_doctors):
                issues.append(f"{shift_label}: missing qualification {skill}.")
        daily_count, available_ids = daily_staffing.get(shift.day, (0, set()))
        available_ids.update(candidate.doctor_id for candidate in available_doctors)
        daily_staffing[shift.day] = daily_count + required_count, available_ids

    # A person available for both shifts still fills only one place that day.
    for day, (daily_count, available_ids) in daily_staffing.items():
        if daily_count > len(available_ids):
            issues.append(
                f"{day}: need {daily_count} different doctors, available {len(available_ids)}, "
                f"short by {daily_count - len(available_ids)}."
            )

    start_date = date.fromisoformat(config["start_date"])
    week_count = (start_date.weekday() + config["days"] + 6) // 7
    for doctor in doctors:
        if doctor.min_shifts > len(daily_staffing):
            issues.append(f"{doctor.name}: minimum exceeds days with shifts.")
        minimum_by_type = doctor.min_weekly_day_shifts + doctor.min_weekly_night_shifts
        weekly_minimum = max(doctor.min_weekly_shifts, minimum_by_type)
        if weekly_minimum and len(weeks_with_shifts) < week_count:
            issues.append(f"{doctor.name}: a week has no shifts but requires {weekly_minimum}.")
        required_total = max(weekly_minimum * week_count, doctor.min_shifts)
        if doctor.max_shifts is not None and doctor.max_shifts < required_total:
            issues.append(f"{doctor.name}: total maximum is below the required minimum.")
        weekly_maximum = doctor.max_weekly_shifts
        if weekly_maximum is not None and weekly_minimum > weekly_maximum:
            issues.append(f"{doctor.name}: weekly minimum exceeds weekly maximum.")
    return issues
