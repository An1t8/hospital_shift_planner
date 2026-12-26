from pathlib import Path
from config import load_config, validate_config
from shift_generator import create_doctors, generate_shifts

def main():
    path = Path(__file__).parent.parent / "config" / "hospital.json"
    config = load_config(path)

    if config is None:
        return

    try:
        validate_config(config)

        doctors = create_doctors(config["doctors"])
        shifts = generate_shifts(config)

        print("Doctors:")
        for doctor in doctors:
            print(doctor.doctor_id, doctor.name)

        print("\nShifts:")
        for shift in shifts:
            print(shift.day, shift.shift_type, shift.required_doctors)

    except ValueError as error:
        print(f"Configuration error: {error}")

    except OverflowError:
        print("The planning period exceeds the supported date range.")



if __name__ == "__main__":
    main()