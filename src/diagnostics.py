"""Check staffing and optionally show the reserve for each shift."""

from datetime import date

from models import Doctor, Shift
from rules import is_available, team_meets_requirements


def diagnose(config: dict, doctors: list[Doctor], shifts: list[Shift], show_report=False) -> list[str]:
    """
    Check staffing before scheduling. A positive reserve does not guarantee a valid team.

    :param config: Validated hospital settings.
    :param doctors: Doctors included in the check.
    :param shifts: Shifts in the planning period.
    :param show_report: Print the staffing reserve for each shift.
    :return: Conflicts that prevent a valid schedule.
    """
    issues = []
    daily_staffing = {}
    weeks_with_shifts = set()

    for shift in shifts:
        weeks_with_shifts.add(shift.week)
        available = [doctor for doctor in doctors if is_available(doctor, shift)]
        required = shift.required_doctors
        reserve = len(available) - required
        label = f"{shift.day} {shift.shift_type}"

        if reserve < 0:
            status = "SHORTAGE"
            issues.append(f"{label}: need {required}, available {len(available)}.")
        elif reserve == 0:
            status = "CRITICAL"
            if not team_meets_requirements(available, shift):
                issues.append(f"{label}: the only available team violates a pairing or skill rule.")
        else:
            status = "OK"

        if show_report:
            print(f"{label} | Required: {required} | Available: {len(available)} | Reserve: {reserve} | {status}")

        # Count each doctor only once across both shifts on the same day.
        daily_count, available_ids = daily_staffing.get(shift.day, (0, set()))
        available_ids.update(doctor.doctor_id for doctor in available)
        daily_staffing[shift.day] = daily_count + required, available_ids

    for day, (required, available_ids) in daily_staffing.items():
        shortage = required - len(available_ids)
        if shortage > 0:
            issues.append(f"{day}: need {required} different doctors, available {len(available_ids)}, short by {shortage}.")

    # The scheduler checks weekly minimums only in weeks that contain shifts.
    start_date = date.fromisoformat(config["start_date"])
    week_count = (start_date.weekday() + config["days"] + 6) // 7
    if len(weeks_with_shifts) < week_count:
        for doctor in doctors:
            if doctor.min_weekly_shifts or doctor.min_weekly_day_shifts or doctor.min_weekly_night_shifts:
                issues.append(f"{doctor.name}: a week has no shifts but requires at least one.")
    return issues
