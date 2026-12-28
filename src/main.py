import time
from pathlib import Path

from config import load_config, validate_config
from shift_generator import create_doctors, generate_shifts
from parallel import run_parallel


def main():
    path = Path(__file__).parent.parent / "config" / "hospital.json"
    config = load_config(path)

    if config is None:
        return

    try:
        validate_config(config)

        doctors = create_doctors(config["doctors"])
        shifts = generate_shifts(config)

        start_time = time.monotonic()

        results = run_parallel(doctors, shifts, config)

        elapsed_time = time.monotonic() - start_time

        print(f"Mode: {config.get('mode', 'ALL')}")
        print(f"Configured processes: {config.get('processes', 2)}")
        print(f"Calculation time: {elapsed_time:.4f} seconds")
        print(f"Total schedules found: {len(results)}")

        for index, result in enumerate(results[:10], start=1):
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

    except OSError as error:
        print(f"System error: {error}")


if __name__ == "__main__":
    main()