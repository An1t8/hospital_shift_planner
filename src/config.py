import json
from pathlib import Path
from typing import Optional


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


def validate_config(config: dict) -> None:
    required_keys = ["hospital_name", "start_date", "days", "doctors", "shifts"]

    for key in required_keys:
        if key not in config:
            raise ValueError(f"Required key {key} is missing")

    if not isinstance(config["days"], int) or config["days"] <= 0:
        raise ValueError(f"Days must be an integer greater than 0")

    if not isinstance(config["doctors"], list) or not config["doctors"]:
        raise ValueError(f"Doctors must be a non-empty list.")


if __name__ == "__main__":
    path = Path(__file__).parent.parent / "config" / "hospital.json"
    hospital_config = load_config(path)

    if hospital_config is not None:
        try:
            validate_config(hospital_config)
            print("Configuration loaded successfully.")
        except ValueError as error:
            print(f"Configuration error: {error}")


