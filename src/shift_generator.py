from datetime import date, timedelta
from models import Doctor, Shift


def create_doctors(doctors_data: list) -> list:
    doctors = []

    for doctor_data in doctors_data:
        doctor = Doctor(
            doctor_data["id"],
            doctor_data["name"],
            doctor_data.get("unavailable_dates"),
            doctor_data.get("unavailable_weekdays"),
            doctor_data.get("allowed_shifts"),
            doctor_data.get("max_shifts"),
            doctor_data.get("min_shifts", 0),
            doctor_data.get("rest_after_night", False),
            doctor_data.get("consecutive_nights_allowed", True),
            doctor_data.get("max_consecutive_days"),
            doctor_data.get("qualifications"),
            doctor_data.get("must_work_with"),
            doctor_data.get("cannot_work_with"),
            doctor_data.get("min_weekly_shifts", 0),
            doctor_data.get("max_weekly_shifts")
        )

        doctors.append(doctor)

    return doctors


def generate_shifts(config: dict) -> list:
    shifts = []
    start = date.fromisoformat(config["start_date"])
    requirements = config.get("required_qualifications", {})
    overrides = config.get("shift_overrides", {})
    weekend_pairs = config.get("weekend_only_pairs", [])

    for offset in range(config["days"]):

        day = start + timedelta(days=offset)
        key = day.isoformat()
        counts = config["shifts"].copy()

        if day.weekday() >= 5:
            counts.update(config.get("weekend_shifts", {}))
            forbidden_pairs = []
        else:
            forbidden_pairs = weekend_pairs

        counts.update(overrides.get(key, {}))

        for kind in ["day", "night"]:

            if counts[kind] == 0:
                continue

            blocked = get_blocked_ids(config["doctors"], key, kind)
            shift = Shift(
                day,
                kind,
                counts[kind],
                requirements.get(kind, []),
                blocked,
                forbidden_pairs
            )

            shifts.append(shift)

    return shifts


def get_blocked_ids(doctors, day, shift_type):
    blocked = set()

    for doctor in doctors:
        for period in doctor.get("availability_periods", []):
            if period["start"] <= day <= period["end"]:
                if shift_type not in period["allowed_shifts"]:
                    blocked.add(doctor["id"])

    return blocked
