import json
from dataclasses import fields
from datetime import date

from models import Doctor

SHIFT_TYPES = ("day", "night")


def load_config(path):
    with path.open(encoding="utf-8-sig") as file:
        config = json.load(file)
    validate_config(config)
    return config


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_integer(value, key, minimum=0):
    require(type(value) is int and value >= minimum, f"{key} must be an integer >= {minimum}.")


def validate_date(value):
    try:
        if date.fromisoformat(value).isoformat() != value:
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError(f"Invalid date {value!r}. Use YYYY-MM-DD.") from None


def validate_text_list(values, key, allowed_values=None):
    require(isinstance(values, list), f"{key} must be a list.")
    for item in values:
        require(isinstance(item, str) and item.strip(), f"Invalid text in {key}.")
        if allowed_values:
            require(item in allowed_values, f"Unknown {key} value: {item}")


def validate_doctors(doctors):
    require(isinstance(doctors, list) and doctors, "Provide at least one doctor.")
    doctor_ids = set()
    allowed_keys = {field.name for field in fields(Doctor)}
    allowed_keys.remove("doctor_id")
    allowed_keys.add("id")
    for doctor in doctors:
        require(isinstance(doctor, dict), "Each doctor must be an object.")
        unknown_fields = set(doctor) - allowed_keys
        require(not unknown_fields, f"Unknown doctor fields: {sorted(unknown_fields)}")
        validate_integer(doctor.get("id"), "Doctor ID", 1)
        require(doctor["id"] not in doctor_ids, f"Duplicate ID: {doctor['id']}")
        doctor_ids.add(doctor["id"])
        validate_text_list([doctor.get("name")], "doctor name")

    # All IDs must be known before checking references to colleagues.
    for doctor in doctors:
        validate_availability(doctor)
        validate_work_limits(doctor)
        validate_colleagues(doctor, doctor_ids)
        validate_text_list(doctor.get("qualifications", []), "qualifications")
    return doctor_ids


def validate_availability(doctor):
    for key in ("available_dates", "unavailable_dates"):
        validate_text_list(doctor.get(key, []), key)
        for day in doctor.get(key, []):
            validate_date(day)
    unavailable_weekdays = doctor.get("unavailable_weekdays", [])
    require(isinstance(unavailable_weekdays, list), "unavailable_weekdays must be a list.")
    for weekday in unavailable_weekdays:
        validate_integer(weekday, "Weekday")
        require(weekday <= 6, "Weekdays range from 0 to 6.")
    for key in ("allowed_shifts", "preferred_shifts"):
        validate_text_list(doctor.get(key, []), key, SHIFT_TYPES)
    availability_periods = doctor.get("availability_periods", [])
    require(isinstance(availability_periods, list), "availability_periods must be a list.")
    for period in availability_periods:
        require(isinstance(period, dict), "Each availability period must be an object.")
        validate_date(period.get("start"))
        validate_date(period.get("end"))
        require(period["start"] <= period["end"], "Period start must not be after end.")
        validate_text_list(period.get("allowed_shifts"), "allowed_shifts", SHIFT_TYPES)


def validate_work_limits(doctor):
    for key in ("min_shifts", "max_shifts", "min_weekly_shifts", "max_weekly_shifts",
                "min_weekly_day_shifts", "min_weekly_night_shifts"):
        if key in doctor:
            validate_integer(doctor[key], key)
    for key in ("shifts", "weekly_shifts"):
        minimum = doctor.get("min_" + key, 0)
        maximum = doctor.get("max_" + key)
        if maximum is not None:
            require(minimum <= maximum, f"Minimum exceeds maximum for {key}.")
    validate_integer(doctor.get("max_consecutive_days", 1), "max_consecutive_days", 1)
    for key in ("rest_after_night", "consecutive_nights_allowed"):
        require(type(doctor.get(key, False)) is bool, f"{key} must be true or false.")


def validate_colleagues(doctor, doctor_ids):
    for key in ("must_work_with", "cannot_work_with"):
        require(isinstance(doctor.get(key, []), list), f"{key} must be a list.")
        for colleague_id in doctor.get(key, []):
            validate_integer(colleague_id, key, 1)
            valid_colleague = colleague_id in doctor_ids and colleague_id != doctor["id"]
            require(valid_colleague, f"Invalid doctor ID in {key}: {colleague_id}")


def validate_staffing(counts):
    require(isinstance(counts, dict), "Staffing must be an object.")
    for shift_type, count in counts.items():
        require(shift_type in SHIFT_TYPES, f"Unknown shift type: {shift_type}")
        validate_integer(count, shift_type)


def validate_config(config):
    require(isinstance(config, dict), "Configuration must be an object.")
    required_fields = {"hospital_name", "start_date", "days", "doctors", "shifts"}
    optional_fields = {
        "processes", "mode", "limit", "timeout", "weekend_only_pairs",
        "weekend_shifts", "required_qualifications", "shift_overrides",
    }
    missing_fields = required_fields - set(config)
    unknown_fields = set(config) - required_fields - optional_fields
    require(not missing_fields, f"Missing fields: {sorted(missing_fields)}")
    require(not unknown_fields, f"Unknown fields: {sorted(unknown_fields)}")
    validate_text_list([config["hospital_name"]], "hospital_name")
    validate_date(config["start_date"])
    validate_integer(config["days"], "days", 1)
    start_date = date.fromisoformat(config["start_date"])
    require(config["days"] <= (date.max - start_date).days + 1, "Planning period exceeds year 9999.")
    validate_integer(config.get("processes", 2), "processes", 1)
    mode = config.get("mode", "ALL")
    require(mode in ("ALL", "LIMIT", "TIMEOUT"), "Use ALL, LIMIT or TIMEOUT.")
    for key in ("limit", "timeout"):
        if key in config or mode == key.upper():
            validate_integer(config.get(key), key, 1)

    validate_staffing(config["shifts"])
    require(set(config["shifts"]) == set(SHIFT_TYPES), "Provide day and night staffing.")
    validate_staffing(config.get("weekend_shifts", {}))
    staffing_by_date = config.get("shift_overrides", {})
    require(isinstance(staffing_by_date, dict), "shift_overrides must be an object.")
    for day, counts in staffing_by_date.items():
        validate_date(day)
        validate_staffing(counts)
    qualifications_by_type = config.get("required_qualifications", {})
    require(isinstance(qualifications_by_type, dict), "required_qualifications must be an object.")
    for shift_type, values in qualifications_by_type.items():
        require(shift_type in SHIFT_TYPES, f"Unknown shift type: {shift_type}")
        validate_text_list(values, shift_type)
    doctor_ids = validate_doctors(config["doctors"])
    weekend_pairs = config.get("weekend_only_pairs", [])
    require(isinstance(weekend_pairs, list), "weekend_only_pairs must be a list.")
    for pair in weekend_pairs:
        require(isinstance(pair, list) and len(pair) == 2, "A pair needs two IDs.")
        for doctor_id in pair:
            validate_integer(doctor_id, "Pair ID", 1)
            require(doctor_id in doctor_ids, f"Unknown doctor ID: {doctor_id}")
        require(pair[0] != pair[1], "A pair needs two different doctors.")
