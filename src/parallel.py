import csv
import logging
import multiprocessing
import os
import time
from datetime import datetime
from math import comb as count_combinations
from pathlib import Path

from diagnostics import diagnose
from logger import setup_logging
from rules import is_available
from scheduler import generate_schedule

PROCESS_CONTEXT = multiprocessing.get_context("spawn")
RESULTS_DIRECTORY = Path(__file__).resolve().parents[1] / "results"


def current_time():
    # On macOS Python 3.9, monotonic() starts at a different zero in each process.
    if hasattr(time, "CLOCK_MONOTONIC"):
        return time.clock_gettime(time.CLOCK_MONOTONIC)
    return time.monotonic()


class SearchControl:
    def __init__(self, config, worker_count):
        self.mode = config.get("mode", "ALL")
        self.start_time = current_time()
        self.deadline = self.start_time + config["timeout"] if self.mode == "TIMEOUT" else None
        self.limit = config["limit"] if self.mode == "LIMIT" else None
        # Each worker writes only its own counters. The result limit is shared.
        self.reserved_results = PROCESS_CONTEXT.Value("q", 0)
        self.stop = PROCESS_CONTEXT.Event()
        self.pause = PROCESS_CONTEXT.Event()
        self.timed_out = PROCESS_CONTEXT.Event()
        self.failed = PROCESS_CONTEXT.Event()
        self.counts = PROCESS_CONTEXT.RawArray("q", worker_count)
        self.paused = PROCESS_CONTEXT.RawArray("b", worker_count)
        self.finish_times = PROCESS_CONTEXT.RawArray("d", worker_count)

    def should_stop(self, worker_index):
        while not self.stop.is_set():
            if self.deadline is not None and current_time() >= self.deadline:
                self.timed_out.set()
                self.stop.set()
                break
            if not self.pause.is_set():
                if self.paused[worker_index]:
                    logging.info("Resumed")
                    self.paused[worker_index] = 0
                return False
            if not self.paused[worker_index]:
                self.paused[worker_index] = 1
                logging.info("Paused")
            self.stop.wait(0.05)
        return True

    def reserve_result(self):
        if self.limit is None:
            return True
        with self.reserved_results.get_lock():
            if self.reserved_results.value >= self.limit:
                return False
            self.reserved_results.value += 1
            if self.reserved_results.value == self.limit:
                self.stop.set()
            return True


def schedule_to_csv_row(schedule):
    matched_preferences = 0
    teams_by_shift = []
    for shift, team in schedule:
        doctor_names = []
        for doctor in team:
            if shift.shift_type in doctor.preferred_shifts:
                matched_preferences += 1
            doctor_names.append(f"{doctor.doctor_id} {doctor.name}")
        teams_by_shift.append(", ".join(doctor_names))
    return [matched_preferences] + teams_by_shift


def run_worker(worker_index, doctors, shifts, control, folder):
    try:
        setup_logging(f"worker_{worker_index + 1}")
        logging.info("Run %s, branch %s of %s", folder.name, worker_index + 1, len(control.counts))
        path = folder / f"worker_{worker_index + 1}.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            shift_labels = [f"{shift.day} {shift.shift_type}" for shift in shifts]
            writer.writerow(["Preferences met"] + shift_labels)
            schedules = generate_schedule(
                doctors, shifts, worker_index, len(control.counts),
                lambda: control.should_stop(worker_index),
            )
            for schedule in schedules:
                if control.should_stop(worker_index) or not control.reserve_result():
                    break
                writer.writerow(schedule_to_csv_row(schedule))
                count = control.counts[worker_index] + 1
                if count <= 10 or count % 1000 == 0:
                    file.flush()
                control.counts[worker_index] = count
                if count % 1000 == 0:
                    logging.info("Schedules saved: %s", count)
    except Exception:
        control.failed.set()
        control.stop.set()
        logging.exception("Worker failed")
        raise
    finally:
        control.finish_times[worker_index] = current_time()
        logging.info(
            "Finished with %s schedules, timeout=%s",
            control.counts[worker_index], control.timed_out.is_set(),
        )


class Calculation:
    def __init__(self, config, doctors, shifts, output=RESULTS_DIRECTORY):
        self.config = config
        self.doctors = doctors
        self.shifts = shifts
        self.output = output
        self.issues = []
        self.processes = []
        self.control = None
        self.folder = None
        self.cancelled = False

    def is_running(self):
        return any(process.is_alive() for process in self.processes)

    def choose_worker_count(self):
        """Use at most one worker per team at the first possible choice."""
        requested_workers = self.config.get("processes", 2)
        cpu_count = os.cpu_count() or 1
        for shift in self.shifts:
            available_count = sum(is_available(doctor, shift) for doctor in self.doctors)
            if available_count > shift.required_doctors:
                possible_teams = count_combinations(available_count, shift.required_doctors)
                return min(requested_workers, cpu_count, possible_teams)
        return 1

    def start(self):
        if self.is_running():
            print("Already running. Use RESTART to start over.")
            return
        self.issues = diagnose(self.config, self.doctors, self.shifts)
        if self.issues:
            logging.warning("No valid schedule: %s", self.issues)
            print("No valid schedule.")
            for issue in self.issues:
                print(issue)
            return
        self.processes = []
        self.cancelled = False
        run_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f") + f"_{os.getpid()}"
        self.folder = self.output / run_id
        self.folder.mkdir(parents=True)
        worker_count = self.choose_worker_count()
        self.control = SearchControl(self.config, worker_count)
        logging.info("Run %s, workers=%s, mode=%s", run_id, worker_count, self.control.mode)
        try:
            for worker_index in range(worker_count):
                process = (PROCESS_CONTEXT.
                Process(
                    target=run_worker,
                    args=(worker_index, self.doctors, self.shifts, self.control, self.folder),
                ))
                process.start()
                self.processes.append(process)
                logging.info("Worker %s PID %s", worker_index + 1, process.pid)
        except (OSError, RuntimeError):
            self.control.failed.set()
            self.stop()
            raise
        print(f"Calculation started with {worker_count} workers.")

    def pause(self):
        if not self.is_running() or self.control.stop.is_set():
            print("No active calculation.")
            return
        self.control.pause.set()
        print("Pause requested. Use STATUS to confirm.")

    def resume(self):
        if not self.is_running() or not self.control.pause.is_set():
            print("No paused calculation.")
            return
        self.control.pause.clear()
        print("Calculation resumed.")

    def state(self):
        control = self.control
        if control is None:
            return "INFEASIBLE" if self.issues else "READY"
        worker_failed = any(process.exitcode not in (0, None) for process in self.processes)
        if control.failed.is_set() or worker_failed:
            return "ERROR"
        running_workers = [
            worker_index for worker_index, process in enumerate(self.processes)
            if process.is_alive()
        ]
        if running_workers:
            if control.stop.is_set():
                return "STOPPING"
            if control.pause.is_set():
                all_paused = all(control.paused[worker_index] for worker_index in running_workers)
                return "PAUSED" if all_paused else "PAUSING"
            return "RUNNING"
        if self.cancelled:
            return "STOPPED"
        if control.timed_out.is_set():
            return "TIMEOUT"
        return "FINISHED"

    def status(self):
        print(f"State: {self.state()}")
        control = self.control
        if control is None:
            return
        end_time = current_time() if self.is_running() else max(control.finish_times)
        elapsed_seconds = max(0, end_time - control.start_time)
        worker_counts = list(control.counts)
        total_schedules = sum(worker_counts)
        print(f"Mode: {control.mode} | Schedules found: {total_schedules} | Time: {elapsed_seconds:.2f}s")

        for worker_index, process in enumerate(self.processes):
            if process.is_alive():
                worker_state = "PAUSED" if control.paused[worker_index] else "RUNNING"
            else:
                worker_state = "FINISHED" if process.exitcode == 0 else "ERROR"
            print(
                f"Worker {worker_index + 1} | PID: {process.pid} | "
                f"{worker_state} | Results: {worker_counts[worker_index]}"
            )

    def stop(self):
        if self.is_running():
            self.cancelled = True
            self.control.stop.set()
        deadline = current_time() + 1
        for process in self.processes:
            process.join(max(0, deadline - current_time()))
            if process.is_alive():
                logging.warning("Terminating unresponsive worker %s", process.pid)
                process.terminate()
                process.join()
            logging.info("PID %s exited with code %s", process.pid, process.exitcode)

    def restart(self):
        self.stop()
        self.start()
