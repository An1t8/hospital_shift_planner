import multiprocessing as mp
from pathlib import Path
import logging
from logger import setup_logging

from config import load_config, validate_config
from shift_generator import create_doctors, generate_shifts
from parallel import Calculation


def show_menu():
    print("\n===================================")
    print("      HOSPITAL SHIFT PLANNER")
    print("===================================")
    print("START     Start calculation")
    print("STATUS    Show calculation status")
    print("PAUSE     Pause calculation")
    print("RESUME    Resume calculation")
    print("RESTART   Restart calculation")
    print("RESULTS   Show schedules")
    print("RELOAD    Reload configuration")
    print("HELP      Show menu")
    print("EXIT      Exit application")
    print("===================================")


def show_results(results):
    print(f"\nTotal schedules found: {len(results)}")

    if len(results) == 0:
        print("No schedules available.")
        return

    for index, result in enumerate(results[:10], start=1):
        print(f"\nSchedule {index}:")

        for shift, group in result:
            doctor_names = []

            for doctor in group:
                doctor_names.append(doctor.name)

            print(
                shift.day,
                shift.shift_type,
                ", ".join(doctor_names)
            )

    if len(results) > 10:
        print("\nShowing the first 10 schedules.")


def prepare_calculation(path):
    config = load_config(path)

    if config is None:
        return None

    try:
        if not isinstance(config, dict):
            raise ValueError("Configuration must be an object.")

        validate_config(config)

        doctors = create_doctors(config["doctors"])
        shifts = generate_shifts(config)

        print(f"\nHospital: {config['hospital_name']}")
        print(f"Doctors: {len(doctors)}")
        print(f"Days: {config['days']}")
        print(f"Mode: {config.get('mode', 'ALL')}")
        print(f"Processes: {config.get('processes', 2)}")

        return Calculation(config, doctors, shifts)


    except ValueError as error:
        logging.error(f"Configuration error: {error}")
        print(f"Configuration error: {error}")


    except OverflowError:
        logging.error("Planning period exceeds supported date range.")
        print("The planning period exceeds the supported date range.")

    return None


def main():
    try:
        setup_logging("main")
    except (OSError, RuntimeError) as error:
        logging.exception("System error.")
        print(f"System error: {error}")

    logging.info("Application started.")
    path = Path(__file__).parent.parent / "config" / "hospital.json"

    show_menu()

    calculation = prepare_calculation(path)

    try:
        while True:
            command = input("\nEnter command: ").strip().upper()
            logging.info(f"Command entered: {command}")

            if command == "EXIT":
                print("Closing application...")
                break

            elif command == "HELP":
                show_menu()

            elif command == "RELOAD":
                new_calculation = prepare_calculation(path)

                if new_calculation is not None:
                    if calculation is not None:
                        calculation.stop()

                    calculation = new_calculation
                    print("Configuration reloaded.")

            elif calculation is None:
                print("Load a valid configuration first.")

            elif command == "START":
                calculation.start()

            elif command == "STATUS":
                calculation.status()

            elif command == "PAUSE":
                calculation.pause()

            elif command == "RESUME":
                calculation.resume()

            elif command == "RESTART":
                calculation.restart()

            elif command == "RESULTS":
                show_results(calculation.results)

            else:
                print("Unknown command. Type HELP.")

    except (KeyboardInterrupt, EOFError):
        print("\nClosing application...")

    except (OSError, RuntimeError) as error:
        print(f"System error: {error}")


    finally:
        if calculation is not None:
            calculation.stop()
        logging.info("Application closed.")
        print("Application closed.")


if __name__ == "__main__":

    mp.freeze_support()
    main()
