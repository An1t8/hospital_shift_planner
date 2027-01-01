"""Coordinate worker processes and save schedules to CSV files."""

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
    """
    Read a monotonic clock shared across worker processes.

    :return: Time in seconds for measuring elapsed time.
    """
    # On macOS Python 3.9, monotonic() starts at a different zero in each process.
    if hasattr(time, "CLOCK_MONOTONIC"):
        return time.clock_gettime(time.CLOCK_MONOTONIC)
    return time.monotonic()


class SearchControl:
    """Share search limits, worker counters and pause or stop signals."""
    def __init__(self, config, worker_count):
        """
        Set up shared state for one run.

        :param config: Search mode and optional result or time limit.
        :param worker_count: Number of workers to track.
        """
        self.mode = config.get("mode", "ALL")
        self.start_time = current_time()

        if self.mode == "TIMEOUT":
            self.deadline = self.start_time + config["timeout"]
        else:
            self.deadline = None

        if self.mode == "LIMIT":
            self.limit = config["limit"]
        else:
            self.limit = None

        self.reserved_results = PROCESS_CONTEXT.Value("q", 0)
        self.stop = PROCESS_CONTEXT.Event()
        self.pause = PROCESS_CONTEXT.Event()
        self.timed_out = PROCESS_CONTEXT.Event()
        self.failed = PROCESS_CONTEXT.Event()
        self.counts = PROCESS_CONTEXT.RawArray("q", worker_count)
        self.paused = PROCESS_CONTEXT.RawArray("b", worker_count)
        self.finish_times = PROCESS_CONTEXT.RawArray("d", worker_count)

    def should_stop(self, worker_index):
        """
        Wait through a pause while checking for a stop request or timeout.

        :param worker_index: Zero-based index of the worker at this checkpoint.
        :return: True if the worker must end its search.
        """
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
        """
        Reserve a result under a lock when workers share a limit.
        :return: True if this worker may save the schedule.
        """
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
    """
    Format a schedule for CSV export.
    :param schedule: Pairs of shifts and assigned teams.
    :return: Preference count followed by the doctors on each shift.
    """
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
    """
    Search one part of the schedule space and save results to a worker file.

    :param worker_index: Zero-based worker index.
    :param doctors: Doctors available for planning.
    :param shifts: Shifts in chronological order.
    :param control: Shared counters, limits and signals.
    :param folder: Output directory for this run.
    :raises OSError: If a log or result file cannot be written.
    :raises csv.Error: If a schedule cannot be written as a CSV row.
    """
    try:
        setup_logging(f"worker_{worker_index + 1}")
        logging.info("Run %s, branch %s of %s", folder.name, worker_index + 1, len(control.counts))
        path = folder / f"worker_{worker_index + 1}.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            shift_labels = []
            for shift in shifts:
                shift_labels.append(f"{shift.day} {shift.shift_type}")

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
    """Manage a hospital configuration and its current search."""
    def __init__(self, config, doctors, shifts, output=RESULTS_DIRECTORY):
        """
        Prepare a calculation without starting any processes.

        :param config: Validated hospital settings.
        :param doctors: Doctors included in the search.
        :param shifts: Shifts to fill in chronological order.
        :param output: Parent directory for result folders.
        """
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
        """
        Check whether any worker is still alive
        :return: True if at least one worker is running or paused.
        """
        return any(process.is_alive() for process in self.processes)

    def choose_worker_count(self):
        """
        Limit workers by the requested count, CPU count and first team choice.
        :return: Number of workers to start, with a minimum of one.
        """
        requested_workers = self.config.get("processes", 2)
        cpu_count = os.cpu_count()
        if not cpu_count:
            cpu_count = 1

        for shift in self.shifts:
            available_count = 0
            for doctor in self.doctors:
                if is_available(doctor, shift):
                    available_count += 1

            if available_count > shift.required_doctors:
                possible_teams = count_combinations(available_count, shift.required_doctors)
                return min(requested_workers, cpu_count, possible_teams)
        return 1

    def start(self):
        """
        Check staffing and start workers if the search can proceed.
        :raises OSError: If the output folder or a process cannot be created.
        :raises RuntimeError: If a worker cannot start.
        """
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
                process = PROCESS_CONTEXT.Process(
                    target=run_worker,
                    args=(worker_index, self.doctors, self.shifts, self.control, self.folder),
                )
                process.start()
                self.processes.append(process)
                logging.info("Worker %s PID %s", worker_index + 1, process.pid)
        except (OSError, RuntimeError):
            self.control.failed.set()
            self.stop()
            raise
        print(f"Calculation started with {worker_count} workers.")

    def pause(self):
        """Ask workers to pause at their next checkpoint."""
        if not self.is_running() or self.control.stop.is_set():
            print("No active calculation.")
            return
        self.control.pause.set()
        print("Pause requested. Use STATUS to confirm.")

    def resume(self):
        """Allow paused workers to continue searching."""
        if not self.is_running() or not self.control.pause.is_set():
            print("No paused calculation.")
            return
        self.control.pause.clear()
        print("Calculation resumed.")

    def state(self):
        """
        Read worker status and the reason a run ended.
        :return: Current state label for the console.
        """
        control = self.control
        if control is None:
            if self.issues:
                return "INFEASIBLE"
            return "READY"

        for process in self.processes:
            if process.exitcode not in (0, None):
                return "ERROR"
        if control.failed.is_set():
            return "ERROR"

        running_workers = []
        for worker_index, process in enumerate(self.processes):
            if process.is_alive():
                running_workers.append(worker_index)

        if running_workers:
            if control.stop.is_set():
                return "STOPPING"
            if control.pause.is_set():
                for worker_index in running_workers:
                    if not control.paused[worker_index]:
                        return "PAUSING"
                return "PAUSED"
            return "RUNNING"
        if self.cancelled:
            return "STOPPED"
        if control.timed_out.is_set():
            return "TIMEOUT"
        return "FINISHED"

    def status(self):
        """Print the search state, elapsed time and per-worker result counts."""
        print(f"State: {self.state()}")
        control = self.control
        if control is None:
            return

        if self.is_running():
            end_time = current_time()
        else:
            end_time = max(control.finish_times)

        elapsed_seconds = max(0, end_time - control.start_time)
        worker_counts = list(control.counts)
        total_schedules = sum(worker_counts)
        print(f"Mode: {control.mode} | Schedules found: {total_schedules} | Time: {elapsed_seconds:.2f}s")

        for worker_index, process in enumerate(self.processes):
            if process.is_alive():
                if control.paused[worker_index]:
                    worker_state = "PAUSED"
                else:
                    worker_state = "RUNNING"
            elif process.exitcode == 0:
                worker_state = "FINISHED"
            else:
                worker_state = "ERROR"

            print(
                f"Worker {worker_index + 1} | PID: {process.pid} | "
                f"{worker_state} | Results: {worker_counts[worker_index]}"
            )

    def stop(self):
        """Request a stop and terminate workers still active after the grace period."""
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
        """
        Stop the current search and start again with the same settings.

        :raises OSError: If the new run cannot create its folder or processes.
        :raises RuntimeError: If a worker cannot start.
        """
        self.stop()
        self.start()
