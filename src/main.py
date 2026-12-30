"""Handle console commands and display scheduling results."""

import csv
import logging
import multiprocessing
import sys
from pathlib import Path

from config import load_config
from diagnostics import diagnose
from logger import setup_logging
from parallel import Calculation
from shift_generator import create_doctors, generate_shifts


def show_menu():
    """Print the available commands and their meanings."""
    print("""
===================================
      HOSPITAL SHIFT PLANNER
===================================
START     Start calculation
STATUS    Show calculation status
PAUSE     Pause calculation
RESUME    Resume calculation
RESTART   Restart calculation
RESULTS   Show up to 10 schedules
CRITICAL  Show staffing reserves and shortages
RELOAD    Reload configuration
HELP      Show menu
EXIT      Exit application
===================================""")


def show_results(calculation):
    """
    Show the result count and preview up to ten saved schedules.

    :param calculation: Calculation whose results to display.
    :raises OSError: If a result file cannot be opened or read.
    :raises csv.Error: If a CSV row cannot be parsed.
    :raises StopIteration: If a file ends before the expected row.
    """
    if calculation.issues:
        print("No valid schedules. Use CRITICAL for details.")
        return
    if calculation.control is None:
        print("No run yet. Use CRITICAL or START.")
        return
    worker_counts = list(calculation.control.counts)
    print(f"Total schedules found: {sum(worker_counts)}")
    print(f"CSV files: {calculation.folder}")
    displayed_count = 0
    for worker_index, schedule_count in enumerate(worker_counts):
        if not schedule_count or displayed_count == 10:
            continue
        path = calculation.folder / f"worker_{worker_index + 1}.csv"
        with path.open(encoding="utf-8-sig", newline="") as file:
            schedule_rows = csv.reader(file)
            column_names = next(schedule_rows)
            for _ in range(min(schedule_count, 10 - displayed_count)):
                schedule_row = next(schedule_rows)
                displayed_count += 1
                print(f"\nSchedule {displayed_count} | Preferences met: {schedule_row[0]}")
                for shift_label, doctor_names in zip(column_names[1:], schedule_row[1:]):
                    print(shift_label, doctor_names)


def show_staffing_report(calculation):
    """
    Display staffing reserves and conflicts without starting a search.
    :param calculation: Calculation with the current doctors and shifts.
    """
    print("\n--- Staffing report ---")
    issues = diagnose(calculation.config, calculation.doctors, calculation.shifts, show_report=True)
    for issue in issues:
        print(issue)

def prepare_calculation(path):
    """
    Load a configuration and prepare the search without starting workers.
    :param path: Path to the JSON configuration file.
    :return: A calculation, or None if the configuration could not be loaded.
    """
    try:
        config = load_config(path)
        doctors = create_doctors(config["doctors"])
        shifts = generate_shifts(config)
        print(f"\nHospital: {config['hospital_name']}")
        print(f"Doctors: {len(doctors)}")
        print(f"Days: {config['days']}")
        print(f"Mode: {config.get('mode', 'ALL')}")
        print(f"Processes: {config.get('processes', 2)}")
        return Calculation(config, doctors, shifts)
    except FileNotFoundError:
        logging.error("Configuration file not found: %s", path)
        print(f"Configuration file '{path}' was not found.")
        print("Create the file and use RELOAD or restart with a valid file path.")
        return None
    except (OSError, ValueError, OverflowError) as error:
        logging.error("Configuration error: %s", error)
        print(f"Configuration error: {error}")
        return None


def main():
    """
    Read commands until exit and stop any remaining workers before closing.
    :raises OSError: If a log or result file cannot be accessed.
    :raises RuntimeError: If a worker cannot start.
    """
    setup_logging("main")
    logging.info("Application started")
    path = Path(__file__).resolve().parents[1] / "config" / "hospital.json"
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
    show_menu()
    calculation = prepare_calculation(path)
    try:
        while True:
            command = input("\nEnter command: ").strip().upper()
            logging.info("Command entered: %s", command)
            if command == "EXIT":
                break
            elif command == "HELP":
                show_menu()
            elif command == "RELOAD":
                new_calculation = prepare_calculation(path)
                if new_calculation is not None:
                    if calculation is not None:
                        calculation.stop()
                    calculation = new_calculation
                    print("Configuration reloaded. Use START.")
            elif calculation is None:
                print("Correct the configuration and use RELOAD.")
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
                show_results(calculation)
            elif command == "CRITICAL":
                show_staffing_report(calculation)
            else:
                print("Unknown command. Type HELP.")
    except (KeyboardInterrupt, EOFError):
        print("Closing application...")
    finally:
        if calculation is not None:
            calculation.stop()
        logging.info("Application closed")
        print("Application closed.")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    try:
        main()
    except (OSError, RuntimeError, csv.Error, StopIteration) as system_error:
        logging.exception("Application error")
        print(f"System error: {system_error}")
