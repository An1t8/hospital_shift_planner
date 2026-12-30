"""Turn validated configuration data into doctors and chronological shifts."""

from datetime import date, timedelta
from models import Doctor, Shift


def create_doctors(doctors_data):
    doctors = []
    for doctor_data in doctors_data:
        settings = doctor_data.copy()
        doctor_id = settings.pop("id")
        doctors.append(Doctor(doctor_id, **settings))
    return doctors


def generate_shifts(config):
    shifts = []
    start_date = date.fromisoformat(config["start_date"])
    qualifications_by_type = config.get("required_qualifications", {})
    staffing_by_date = config.get("shift_overrides", {})

    for day_offset in range(config["days"]):
        current_date = start_date + timedelta(days=day_offset)
        staffing = config["shifts"].copy()
        forbidden_pairs = config.get("weekend_only_pairs", [])

        # A specific date takes priority over weekend and default staffing.
        if current_date.weekday() >= 5:
            staffing.update(config.get("weekend_shifts", {}))
            forbidden_pairs = []
        staffing.update(staffing_by_date.get(current_date.isoformat(), {}))

        for shift_type in ("day", "night"):
            if staffing[shift_type] == 0:
                continue
            shift = Shift(
                day=current_date,
                shift_type=shift_type,
                required_doctors=staffing[shift_type],
                required_qualifications=qualifications_by_type.get(shift_type, []),
                forbidden_pairs=tuple(forbidden_pairs),
            )
            shifts.append(shift)
    return shifts
