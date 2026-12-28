import multiprocessing as mp
import time
import logging
from logger import setup_logging

from scheduler import (
    get_available_doctors,
    get_available_combinations,
    generate_schedule,
    should_stop
)

from rules import (
    has_required_qualifications,
    has_valid_relationships
)


def create_tasks(doctors, shifts):
    tasks = []

    if not shifts:
        return [[]]

    first_shift = shifts[0]

    available_doctors = get_available_doctors(
        doctors, first_shift, []
    )

    doctor_groups = get_available_combinations(
        available_doctors, first_shift
    )

    for group in doctor_groups:

        if not has_required_qualifications(group, first_shift):
            continue

        if not has_valid_relationships(group):
            continue

        schedule = [(first_shift, group)]
        tasks.append(schedule)

    return tasks


def worker(worker_id, tasks, doctors, shifts, results,
           config, start_time, lock, stop_event,
           pause_event, counts):

    try:
        setup_logging(f"worker_{worker_id + 1}")

        logging.info(f"Worker {worker_id + 1} started.")
        logging.info(f"Assigned tasks: {len(tasks)}")

        for index, task in enumerate(tasks, start=1):

            if should_stop(config, start_time, stop_event, pause_event):
                break

            logging.info(f"Processing task {index}.")

            generate_schedule(
                doctors, shifts, task, results,
                config, start_time, lock, stop_event,
                pause_event, worker_id, counts
            )

            logging.info(f"Schedules found: {counts[worker_id]}")

    except Exception:
        logging.exception("Worker encountered an error.")
        stop_event.set()
        raise

    finally:
        logging.info(
            f"Worker {worker_id + 1} finished. "
            f"Total results: {counts[worker_id]}"
        )


class Calculation:

    def __init__(self, config, doctors, shifts):
        self.config = config
        self.doctors = doctors
        self.shifts = shifts

        self.ctx = mp.get_context("spawn")
        self.manager = None

        self.processes = []
        self.results = []
        self.counts = []

        self.stop_event = None
        self.pause_event = None
        self.lock = None

        self.start_time = None
        self.task_count = 0


    def is_running(self):
        for process in self.processes:
            if process.is_alive():
                return True

        return False


    def start(self):
        if self.is_running():
            print("Calculation is already running.")
            return

        self.stop()

        tasks = create_tasks(self.doctors, self.shifts)
        self.task_count = len(tasks)

        if not tasks:
            self.results = []
            print("No valid schedules found.")
            return

        workers = min(
            self.config.get("processes", 2),
            len(tasks)
        )

        self.manager = self.ctx.Manager()

        self.results = self.manager.list()
        self.counts = self.ctx.Array("i", workers)

        self.stop_event = self.ctx.Event()
        self.pause_event = self.ctx.Event()
        self.lock = self.ctx.Lock()

        self.start_time = time.monotonic()
        logging.info(
            f"Calculation started. "
            f"Mode: {self.config.get('mode', 'ALL')}, "
            f"Workers: {workers}, Tasks: {len(tasks)}"
        )

        for worker_id in range(workers):
            worker_tasks = tasks[worker_id::workers]

            process = self.ctx.Process(
                target=worker,
                args=(
                    worker_id,
                    worker_tasks,
                    self.doctors,
                    self.shifts,
                    self.results,
                    self.config,
                    self.start_time,
                    self.lock,
                    self.stop_event,
                    self.pause_event,
                    self.counts
                )
            )

            process.start()
            logging.info(
                f"Worker {worker_id + 1} started with PID {process.pid}."
            )
            self.processes.append(process)

        print(f"Calculation started with {workers} workers.")


    def pause(self):
        if not self.is_running():
            print("No active calculation.")
            return

        if self.pause_event.is_set():
            print("Calculation is already paused.")
            return

        self.pause_event.set()
        logging.info("Calculation pause requested.")
        print("Pause requested.")


    def resume(self):
        if not self.is_running():
            print("No active calculation.")
            return

        if not self.pause_event.is_set():
            print("Calculation is not paused.")
            return

        self.pause_event.clear()
        logging.info("Calculation resumed.")
        print("Calculation resumed.")


    def status(self):
        if self.start_time is None:
            print("No active calculation.")
            return
        if self.is_running():
            if self.pause_event.is_set():
                state = "PAUSED"
            elif self.stop_event.is_set():
                state = "STOPPING"
            else:
                state = "RUNNING"
        else:
            state = "FINISHED"
        for process in self.processes:
            if process.exitcode not in (None, 0):
                state = "ERROR"

        print("\n--- Calculation status ---")
        print(f"State: {state}")
        print(f"Mode: {self.config.get('mode', 'ALL')}")
        print(f"Tasks: {self.task_count}")
        print(f"Workers: {len(self.processes)}")
        print(f"Schedules found: {len(self.results)}")

        if self.is_running():
            elapsed = time.monotonic() - self.start_time
            print(f"Elapsed time: {elapsed:.2f} seconds")

        for index, process in enumerate(self.processes):

            if process.is_alive():
                if self.pause_event.is_set():
                    worker_state = "PAUSED"
                else:
                    worker_state = "RUNNING"

            elif process.exitcode == 0:
                worker_state = "FINISHED"

            else:
                worker_state = "ERROR"

            print(
                f"Worker {index + 1} | "
                f"PID: {process.pid} | "
                f"{worker_state} | "
                f"Results: {self.counts[index]}"
            )

    def stop(self):
        if self.processes:
            logging.info("Stopping calculation.")

        if self.stop_event is not None:
            self.stop_event.set()

        if self.pause_event is not None:
            self.pause_event.clear()

        for process in self.processes:
            process.join(timeout=1)

            if process.is_alive():
                logging.warning(
                    f"Forcefully terminating process {process.pid}."
                )

                process.terminate()
                process.join()

            logging.info(
                f"Process {process.pid} exited "
                f"with code {process.exitcode}."
            )

        if self.manager is not None:
            self.manager.shutdown()
            self.manager = None

        self.results = []
        self.counts = []
        self.start_time = None
        self.stop_event = None
        self.pause_event = None
        self.lock = None

    def restart(self):
        logging.info("Calculation restart requested.")
        self.stop()
        self.start()