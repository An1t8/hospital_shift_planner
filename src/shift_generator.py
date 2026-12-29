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
    start_date = date.fromisoformat(config["start_date"])
    requirements = config.get("required_qualifications", {})

    for day_offset in range(config["days"]):
        current_date = start_date + timedelta(days=day_offset)

        for shift_type in ["day", "night"]:
            required_doctors = config["shifts"][shift_type]
            qualifications = requirements.get(shift_type, [])

            if required_doctors > 0:
                shift = Shift(
                    current_date,
                    shift_type,
                    required_doctors,
                    qualifications
                )
                shifts.append(shift)

    return shifts



