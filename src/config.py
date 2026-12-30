"""Load and validate hospital scheduling configuration."""

import json
from dataclasses import fields
from datetime import date

from models import Doctor

SHIFT_TYPES = ("day", "night")


def load_config(path):
    """
    Load and validate a JSON configuration file.

    :param path: Path to the configuration file.
    :return: Validated configuration dictionary.
    :raises OSError: If the file cannot be opened or read.
    :raises ValueError: If the file contains invalid data.
    """

    with path.open(encoding="utf-8-sig") as file:
        config = json.load(file)
    validate_config(config)
    return config


def require(condition, message):
    """
    Check whether a required condition is satisfied.

    :param condition: Condition that must be true.
    :param message: Error message to display.
    :raises ValueError: If the condition is not satisfied.
    """
    if not condition:
        raise ValueError(message)


def validate_integer(value, key, minimum=0):
    """
    Validate an integer and its minimum allowed value.

    :param value: Value to validate.
    :param key: Name of the configuration field.
    :param minimum: Minimum allowed value.
    :raises ValueError: If the value is not a valid integer.
    """
    require(type(value) is int and value >= minimum, f"{key} must be an integer >= {minimum}.")


def validate_date(value):
    """
    Validate a date in YYYY-MM-DD format.

    :param value: Date string to validate.
    :raises ValueError: If the date is invalid or incorrectly formatted.
    """
    try:
        if date.fromisoformat(value).isoformat() != value:
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError(f"Invalid date '{value}'. Use YYYY-MM-DD.")


def validate_text_list(values, key, allowed_values=None):
    """
    Validate a list of non-empty strings.

    :param values: List of strings to validate.
    :param key: Name of the configuration field.
    :param allowed_values: Optional collection of permitted values.
    :raises ValueError: If the list or any of its items is invalid.
    """
    require(isinstance(values, list), f"{key} must be a list.")
    for item in values:
        require(isinstance(item, str) and item.strip(), f"Invalid text in {key}.")
        if allowed_values:
            require(item in allowed_values, f"Unknown {key} value: {item}")


def validate_doctors(doctors):
    """
    Validate doctor information and scheduling restrictions.

    :param doctors: List of doctor dictionaries.
    :return: Set of unique doctor IDs.
    :raises ValueError: If any doctor contains invalid data.
    """
    require(isinstance(doctors, list) and doctors, "Provide at least one doctor.")
    doctor_ids = set()
    allowed_keys = set()
    for field in fields(Doctor):
        allowed_keys.add(field.name)

    for doctor in doctors:
        require(isinstance(doctor, dict), "Each doctor must be an object.")
        unknown_fields = set(doctor) - allowed_keys
        require(not unknown_fields, f"Unknown doctor fields: {sorted(unknown_fields)}")
        doctor_id = doctor.get("doctor_id")
        validate_integer(doctor_id, "Doctor ID", 1)
        require(doctor_id not in doctor_ids, f"Duplicate ID: {doctor_id}")
        doctor_ids.add(doctor_id)
        validate_text_list([doctor.get("name")], "doctor name")

    # All IDs must be known before checking references to colleagues.
    for doctor in doctors:
        validate_availability(doctor)
        validate_work_limits(doctor)
        validate_colleagues(doctor, doctor_ids)
        validate_text_list(doctor.get("qualifications", []), "qualifications")
    return doctor_ids


def validate_availability(doctor):
    """
    Validate a doctor's availability and shift preferences.

    :param doctor: Dictionary containing doctor information.
    :raises ValueError: If availability settings are invalid.
    """
    for key in ("available_dates", "unavailable_dates"):
        dates = doctor.get(key, [])
        validate_text_list(dates, key)
        for day in dates:
            validate_date(day)

    unavailable_weekdays = doctor.get("unavailable_weekdays", [])
    require(isinstance(unavailable_weekdays, list), "unavailable_weekdays must be a list.")
    for weekday in unavailable_weekdays:
        validate_integer(weekday, "Weekday")
        require(weekday <= 6, "Weekdays range from 0 to 6.")

    for key in ("allowed_shifts", "preferred_shifts"):
        shift_types = doctor.get(key, [])
        validate_text_list(shift_types, key, SHIFT_TYPES)

    availability_periods = doctor.get("availability_periods", [])
    require(isinstance(availability_periods, list), "availability_periods must be a list.")
    for period in availability_periods:
        require(isinstance(period, dict), "Each availability period must be an object.")
        validate_date(period.get("start"))
        validate_date(period.get("end"))
        require(period["start"] <= period["end"], "Period start must not be after end.")
        validate_text_list(period.get("allowed_shifts"), "allowed_shifts", SHIFT_TYPES)


def validate_work_limits(doctor):
    """
    Validate a doctor's shift limits and rest restrictions.

    :param doctor: Dictionary containing doctor information.
    :raises ValueError: If shift limits or rest settings are invalid.
    """
    for key in ("min_shifts", "max_shifts", "min_weekly_shifts", "max_weekly_shifts",
                "min_weekly_day_shifts", "min_weekly_night_shifts"):
        if key in doctor:
            validate_integer(doctor[key], key)
    for key in ("shifts", "weekly_shifts"):
        minimum = doctor.get("min_" + key, 0)
        maximum = doctor.get("max_" + key)

        if maximum is not None:
            require(minimum <= maximum, f"Minimum exceeds maximum for {key}.")
    if "max_consecutive_days" in doctor:
        validate_integer(doctor["max_consecutive_days"], "max_consecutive_days", 1)
    for key in ("rest_after_night", "consecutive_nights_allowed"):
        if key in doctor:
            require(type(doctor[key]) is bool, f"{key} must be true or false.")


def validate_colleagues(doctor, doctor_ids):
    """
    Check that each colleague ID refers to another doctor.

    :param doctor: Doctor settings from the configuration.
    :param doctor_ids: All known doctor IDs.
    :raises ValueError: If a colleague list or ID is invalid.
    """
    for key in ("must_work_with", "cannot_work_with"):
        require(isinstance(doctor.get(key, []), list), f"{key} must be a list.")
        for colleague_id in doctor.get(key, []):
            validate_integer(colleague_id, key, 1)
            valid_colleague = colleague_id in doctor_ids and colleague_id != doctor["doctor_id"]
            require(valid_colleague, f"Invalid doctor ID in {key}: {colleague_id}")


def validate_staffing(counts):
    """
    Check the requested number of doctors for each shift type.

    :param counts: Shift types mapped to staffing counts.
    :raises ValueError: If the mapping, shift type or count is invalid.
    """
    require(isinstance(counts, dict), "Staffing must be an object.")
    for shift_type, count in counts.items():
        require(shift_type in SHIFT_TYPES, f"Unknown shift type: {shift_type}")
        validate_integer(count, shift_type)


def validate_config(config):
    """
    Check hospital settings, staffing rules and doctor records.

    :param config: Data loaded from the JSON file.
    :raises ValueError: If a required field is missing or a setting is invalid.
    """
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
