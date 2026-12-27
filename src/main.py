from pathlib import Path
from config import load_config, validate_config
from shift_generator import create_doctors, generate_shifts
from scheduler import generate_schedule


def main():
    path = Path(__file__).parent.parent / "config" / "hospital.json"
    config = load_config(path)

    if config is None:
        return

    try:
        validate_config(config)

        doctors = create_doctors(config["doctors"])
        shifts = generate_shifts(config)

        schedule = []
        results = []

        generate_schedule(doctors, shifts, schedule, results)

        print(f"Total schedules found: {len(results)}")

        for index, result in enumerate(results, start=1):
            print(f"\nSchedule {index}:")

            for shift, doctor in result:
                print(shift.day, shift.shift_type, doctor.name)

    except ValueError as error:
        print(f"Configuration error: {error}")

    except OverflowError:
        print("The planning period exceeds the supported date range.")


if __name__ == "__main__":
    main()