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
    print("""
===================================
      HOSPITAL SHIFT PLANNER
===================================
START     Start calculation
STATUS    Show calculation status
PAUSE     Pause calculation
RESUME    Resume calculation
RESTART   Restart calculation
STOP      Stop and keep saved results
RESULTS   Show up to 10 schedules
DIAGNOSE  Check staffing and constraints
ABSENT ID Check staffing without a doctor
RELOAD    Reload configuration
HELP      Show menu
EXIT      Exit application
===================================""")


def show_results(calculation):
    if calculation.issues:
        print("No valid schedules. Use DIAGNOSE for details.")
        return
    if calculation.control is None:
        print("No run yet. Use DIAGNOSE or START.")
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


def check_absence(calculation, doctor_id_text):
    try:
        doctor_id = int(doctor_id_text)
    except ValueError:
        print("Use ABSENT followed by a doctor ID.")
        return
    remaining_doctors = [
        doctor for doctor in calculation.doctors if doctor.doctor_id != doctor_id
    ]
    if len(remaining_doctors) == len(calculation.doctors):
        print("Unknown doctor ID.")
        return
    print(f"Staffing check without doctor {doctor_id} for the whole period:")
    issues = diagnose(calculation.config, remaining_doctors, calculation.shifts)
    for issue in issues:
        print(issue)
    if not issues:
        print("No obvious shortage. This check does not guarantee a valid schedule.")


def prepare_calculation(path):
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
            elif command == "STOP":
                calculation.stop()
                calculation.status()
            elif command == "RESULTS":
                show_results(calculation)
            elif command.partition(" ")[0] == "ABSENT":
                check_absence(calculation, command.partition(" ")[2])
            elif command == "DIAGNOSE":
                issues = diagnose(calculation.config, calculation.doctors, calculation.shifts)
                if issues:
                    for issue in issues:
                        print(issue)
                elif calculation.state() == "FINISHED" and not sum(calculation.control.counts):
                    print("No solution. Check combined rules, rest periods and weekly limits.")
                else:
                    print("No obvious shortage. Check RESULTS for a valid schedule.")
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
