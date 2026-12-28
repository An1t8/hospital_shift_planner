from pathlib import Path
from config import load_config, validate_config
from shift_generator import create_doctors, generate_shifts
from scheduler import generate_schedule
import time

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

        start_time = time.monotonic()

        generate_schedule(
            doctors, shifts, schedule, results, config, start_time
        )

        elapsed_time = time.monotonic() - start_time

        print(f"Mode: {config.get('mode', 'ALL')}")
        print(f"Calculation time: {elapsed_time:.4f} seconds")

        print(f"Total schedules found: {len(results)}")

        for index, result in enumerate(results, start=1):
            print(f"\nSchedule {index}:")

            for shift, group in result:
                doctor_names = []

                for doctor in group:
                    doctor_names.append(doctor.name)

                print(shift.day, shift.shift_type, ", ".join(doctor_names))


    except ValueError as error:
        print(f"Configuration error: {error}")

    except OverflowError:
        print("The planning period exceeds the supported date range.")


if __name__ == "__main__":
    main()

