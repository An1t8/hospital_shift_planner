import json
from pathlib import Path
from typing import Optional
from datetime import date

def validate_qualifications(qualifications):
    if not isinstance(qualifications, list):
        raise ValueError("Qualifications must be a list.")

    for qualification in qualifications:
        if not isinstance(qualification, str) or not qualification.strip():
            raise ValueError("Qualification must be a non-empty string.")


def validate_doctors(doctors: list) -> None:
    doctor_ids = set()

    for doctor in doctors:
        if not isinstance(doctor, dict):
            raise ValueError("Each doctor must be an object.")

        if "id" not in doctor or "name" not in doctor:
            raise ValueError("Each doctor must have an ID and a name.")

        if type(doctor["id"]) is not int or doctor["id"] <= 0:
            raise ValueError("Doctor ID must be a positive integer.")

        if doctor["id"] in doctor_ids:
            raise ValueError(f"Duplicate doctor ID: {doctor['id']}")

        if not isinstance(doctor["name"], str) or not doctor["name"].strip():
            raise ValueError("Doctor name must be a non-empty string.")

        if "unavailable_dates" in doctor:
            if not isinstance(doctor["unavailable_dates"], list):
                raise ValueError("Unavailable dates must be a list.")

            for unavailable_date in doctor["unavailable_dates"]:
                validate_date(unavailable_date)

        if "unavailable_weekdays" in doctor:
            if not isinstance(doctor["unavailable_weekdays"], list):
                raise ValueError("Unavailable weekdays must be a list.")

            for weekday in doctor["unavailable_weekdays"]:
                if type(weekday) is not int or weekday < 0 or weekday > 6:
                    raise ValueError("Weekday must be an integer from 0 to 6.")

        if "allowed_shifts" in doctor:
            if not isinstance(doctor["allowed_shifts"], list):
                raise ValueError("Allowed shifts must be a list.")

            for shift in doctor["allowed_shifts"]:
                if shift not in ["day", "night"]:
                    raise ValueError("Allowed shifts must be either 'day' or 'night'.")

        if "min_shifts" in doctor:
            if type(doctor["min_shifts"]) is not int or doctor["min_shifts"] < 0:
                raise ValueError("Minimum shifts must be a non-negative integer.")

        if "max_shifts" in doctor:
            if type(doctor["max_shifts"]) is not int or doctor["max_shifts"] < 0:
                raise ValueError("Maximum shifts must be a non-negative integer.")

        if "min_shifts" in doctor and "max_shifts" in doctor:
            if doctor["min_shifts"] > doctor["max_shifts"]:
                raise ValueError("Minimum shifts cannot exceed maximum shifts.")


        if "rest_after_night" in doctor:
            if not isinstance(doctor["rest_after_night"], bool):
                raise ValueError("Rest after night must be a boolean.")

        if "consecutive_nights_allowed" in doctor:
            if not isinstance(doctor["consecutive_nights_allowed"], bool):
                raise ValueError("Consecutive nights allowed must be a boolean.")

        if "max_consecutive_days" in doctor:
            if type(doctor["max_consecutive_days"]) is not int or doctor["max_consecutive_days"] <= 0:
                raise ValueError("Maximum consecutive days must be a positive integer.")


        if "qualifications" in doctor:
            validate_qualifications(doctor["qualifications"])

        for key in ["must_work_with", "cannot_work_with"]:
            if key in doctor:
                if not isinstance(doctor[key], list):
                    raise ValueError(f"{key} must be a list.")

                for doctor_id in doctor[key]:
                    if type(doctor_id) is not int or doctor_id <= 0:
                        raise ValueError("Related doctor ID must be a positive integer.")

                    if doctor_id == doctor["id"]:
                        raise ValueError("A doctor cannot reference themselves.")

    for doctor in doctors:
        for key in ["must_work_with", "cannot_work_with"]:
            for doctor_id in doctor.get(key, []):
                if doctor_id not in doctor_ids:
                    raise ValueError(f"Unknown doctor ID: {doctor_id}")

        doctor_ids.add(doctor["id"])


def validate_shifts(shifts: dict) -> None:
    if not isinstance(shifts, dict):
        raise ValueError("Shifts must be an object.")

    for shift_type in ["day", "night"]:
        if shift_type not in shifts:
            raise ValueError(f"Missing shift type: {shift_type}")

        count = shifts[shift_type]

        if type(count) is not int or count < 0:
            raise ValueError(
                f"Doctor count for {shift_type} shift must be a non-negative integer."
            )


def validate_date(start_date: str) -> None:
    try:
        parsed_date = date.fromisoformat(start_date)
        if parsed_date.isoformat() != start_date:
            raise ValueError

    except (ValueError, TypeError):
        raise ValueError("Date must be valid and in YYYY-MM-DD format.")



def load_config(file_path: Path) -> Optional[dict]:
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return json.load(file)

    except FileNotFoundError:
        print("Configuration file not found.")

    except PermissionError:
        print("Permission denied when reading the configuration file.")

    except json.JSONDecodeError as errorJSON:
        print(f"Invalid JSON at line {errorJSON.lineno}, "
              f"column {errorJSON.colno}.")

    except UnicodeDecodeError:
        print("Configuration file must be encoded in UTF-8.")

    except OSError as errorOS:
        print(f"Error reading configuration file: {errorOS}")


    return None


def validate_mode(config: dict) -> None:
    mode = config.get("mode", "ALL")

    if mode not in ["ALL", "LIMIT", "TIMEOUT"]:
        raise ValueError("Invalid calculation mode.")

    if mode == "LIMIT" or "limit" in config:
        limit = config.get("limit", 0)

        if type(limit) is not int or limit <= 0:
            raise ValueError("Limit must be a positive integer.")

    if mode == "TIMEOUT" or "timeout" in config:
        timeout = config.get("timeout", 0)

        if type(timeout) is not int or timeout <= 0:
            raise ValueError("Timeout must be a positive integer.")


def validate_config(config: dict) -> None:
    required_keys = [
        "hospital_name",
        "start_date",
        "days",
        "doctors",
        "shifts"
    ]

    processes = config.get("processes", 2)

    if type(processes) is not int or processes <= 0:
        raise ValueError("Number of processes must be a positive integer.")

    for key in required_keys:
        if key not in config:
            raise ValueError(f"Required key {key} is missing")

    if type(config["days"]) is not int or config["days"] <= 0:
        raise ValueError("Days must be an integer greater than 0.")

    if not isinstance(config["doctors"], list) or not config["doctors"]:
        raise ValueError("Doctors must be a non-empty list.")

    if not isinstance(config["hospital_name"], str) or not config["hospital_name"].strip():
        raise ValueError("Hospital name must be a non-empty string.")

    if "required_qualifications" in config:
        requirements = config["required_qualifications"]

        if not isinstance(requirements, dict):
            raise ValueError("Required qualifications must be an object.")

        for shift_type in requirements:

            if shift_type not in ["day", "night"]:
                raise ValueError("Invalid shift type in required qualifications.")

            validate_qualifications(requirements[shift_type])

    validate_doctors(config["doctors"])
    validate_weekly_limits(config["doctors"])
    validate_shifts(config["shifts"])
    validate_date(config["start_date"])
    validate_mode(config)
    validate_calendar(config)


def validate_weekly_limits(doctors):
    for doctor in doctors:

        if "min_weekly_shifts" in doctor:
            minimum = doctor["min_weekly_shifts"]

            if type(minimum) is not int or minimum < 0:
                raise ValueError(
                    "Minimum weekly shifts must be a non-negative integer."
                )

        if "max_weekly_shifts" in doctor:
            maximum = doctor["max_weekly_shifts"]

            if type(maximum) is not int or maximum < 0:
                raise ValueError(
                    "Maximum weekly shifts must be a non-negative integer."
                )

        if "min_weekly_shifts" in doctor and "max_weekly_shifts" in doctor:
            if doctor["min_weekly_shifts"] > doctor["max_weekly_shifts"]:
                raise ValueError(
                    "Minimum weekly shifts cannot exceed maximum weekly shifts."
                )


def validate_override(values):
    if not isinstance(values, dict):
        raise ValueError("Configuration values must be a dictionary.")

    for key, count in values.items():
        if key not in ["day", "night"]:
            raise ValueError(f"Unknown shift type: {key}.")

        if type(count) is not int or count < 0:
            raise ValueError("Shift count must be a non-negative integer.")


def validate_calendar(config):
    validate_override(config.get("weekend_shifts", {}))

    overrides = config.get("shift_overrides", {})

    if not isinstance(overrides, dict):
        raise ValueError("Shift overrides must be an object.")

    for day, values in overrides.items():
        validate_date(day)
        validate_override(values)

    for doctor in config["doctors"]:
        periods = doctor.get("availability_periods", [])

        if not isinstance(periods, list):
            raise ValueError("Availability periods must be a list.")

        for period in periods:

            if not isinstance(period, dict):
                raise ValueError("Each period must be an object.")

            start = period.get("start")
            end = period.get("end")

            validate_date(start)
            validate_date(end)

            if start > end:
                raise ValueError("Period start must not be after end.")

            allowed = period.get("allowed_shifts")

            if not isinstance(allowed, list):
                raise ValueError("Allowed shifts must be a list.")

            for kind in allowed:
                if kind not in ["day", "night"]:
                    raise ValueError("Invalid shift type in period.")

    pairs = config.get("weekend_only_pairs", [])

    if not isinstance(pairs, list):
        raise ValueError("Weekend only pairs must be a list.")

    doctor_ids = set()

    for doctor in config["doctors"]:
        doctor_ids.add(doctor["id"])

    for pair in pairs:

        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("Each pair must contain two doctor IDs.")

        for doctor_id in pair:
            if type(doctor_id) is not int or doctor_id not in doctor_ids:
                raise ValueError("Invalid doctor ID in weekend pair.")

        if pair[0] == pair[1]:
            raise ValueError("A pair must contain two different doctors.")