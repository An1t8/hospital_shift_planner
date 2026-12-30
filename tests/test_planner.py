"""Test configuration, scheduling rules and parallel search controls."""

import csv
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from config import load_config, validate_config
from diagnostics import diagnose
from parallel import Calculation
from rules import is_available
from scheduler import generate_schedule
from shift_generator import create_doctors, generate_shifts


def load_example(code):
    """
    Load the first example matching a scenario code.

    :param code: File name prefix such as VO1.
    :return: Validated example configuration.
    :raises StopIteration: If no example matches the code.
    :raises OSError: If the example cannot be read.
    :raises ValueError: If the configuration is invalid.
    """
    return load_config(next((ROOT / "examples").glob(code + "*.json")))


def find_schedules(config):
    """
    Run the search in the test process.

    :param config: Hospital configuration for the test.
    :return: Iterator over valid schedules.
    """
    return generate_schedule(
        create_doctors(config["doctors"]), generate_shifts(config),
        worker_id=0, worker_count=1, should_stop=lambda: False,
    )


class RulesTest(unittest.TestCase):
    """Check input validation and scheduling rules without worker processes."""
    def test_calendar_and_weekend_pair(self):
        """Verify that a weekend-only pair can work together on Saturday but not Friday."""
        config = load_example("VO1")
        config["doctors"].append({"doctor_id": 3, "name": "Grant"})
        config.update(
            start_date="2027-01-08", shifts={"day": 2, "night": 0}, weekend_only_pairs=[[1, 2]]
        )
        issues = diagnose(config, create_doctors(config["doctors"][:2]), generate_shifts(config))
        self.assertIn("only available team", issues[0])
        results = list(find_schedules(config))
        self.assertEqual(len(results), 6)
        for schedule in results:
            friday_shift, friday_team = schedule[0]
            self.assertEqual(friday_shift.day.weekday(), 4)
            self.assertNotEqual({doctor.doctor_id for doctor in friday_team}, {1, 2})
        config["weekend_only_pairs"] = []
        self.assertEqual(len(list(find_schedules(config))), 9)

    def test_validation(self):
        """Reject invalid limits, dates, staffing rules and unknown fields."""
        invalid_examples = [
            {"limit": -1},
            {"mode": "TIMEOUT"},
            {"days": True},
            {"start_date": "2027-02-29"},
            {"weekend_shifts": {"day": -1}},
            {"weekend_only_pairs": [[1, 99]]},
            {"weekly_shifts": {}},
        ]
        for invalid_settings in invalid_examples:
            with self.subTest(invalid_settings=invalid_settings), self.assertRaises(ValueError):
                validate_config({**load_example("VO1"), **invalid_settings})
        config = load_example("VO1")
        config["doctors"][0]["availability_periods"] = [
            {"start": "2027-02-03", "end": "2027-02-02", "allowed_shifts": []}]
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_temporary_rules_and_exceptions(self):
        """Check date exceptions, temporary shift restrictions and staffing overrides."""
        config = load_example("O4V")
        shifts = generate_shifts(config)
        doctors = create_doctors(config["doctors"])
        barbora, cyril = doctors[1], doctors[2]
        shifts_by_date = {(shift.day.day, shift.shift_type): shift for shift in shifts}
        self.assertFalse(is_available(barbora, shifts_by_date[1, "day"]))
        self.assertTrue(is_available(barbora, shifts_by_date[22, "day"]))
        self.assertFalse(is_available(cyril, shifts_by_date[14, "night"]))
        self.assertTrue(is_available(cyril, shifts_by_date[15, "night"]))
        config["shift_overrides"] = {"2027-02-06": {"day": 1}}
        self.assertEqual(generate_shifts(config)[10].required_doctors, 1)

    def test_week_boundary(self):
        """Apply weekly limits separately on each side of a Monday."""
        config = load_example("VO1")
        config.update(start_date="2026-12-26", days=3, shifts={"day": 1, "night": 0})
        config["doctors"][0].update(min_weekly_shifts=1, max_weekly_shifts=1)
        self.assertEqual(len(list(find_schedules(config))), 2)

    def test_night_rest_and_limits(self):
        """Check how night rest and a total shift limit reduce valid schedules."""
        config = load_example("VO1")
        for doctor in config["doctors"]:
            doctor["rest_after_night"] = True
        self.assertEqual(len(list(find_schedules(config))), 2)
        config["doctors"][0]["max_shifts"] = 1
        self.assertEqual(list(find_schedules(config)), [])

    def test_preferences_do_not_exclude(self):
        """Verify that preferences affect search order without excluding schedules."""
        config = load_example("VO1")
        config["doctors"][1]["preferred_shifts"] = ["day"]
        results = list(find_schedules(config))
        self.assertEqual(len(results), 4)
        first_schedule = results[0]
        first_shift, first_team = first_schedule[0]
        self.assertEqual(first_shift.shift_type, "day")
        self.assertEqual(first_team[0].doctor_id, 2)

    def test_four_weeks(self):
        """Check staffing and individual restrictions across a four-week schedule."""
        config = load_example("O4V")
        schedule = next(find_schedules(config))
        self.assertEqual(len(schedule), 56)
        hana_day_shift_weeks = set()
        gabriela_workdays = set()
        assigned_doctor_days = set()
        david_shift_count = 0
        for shift, team in schedule:
            shift_date = shift.day
            team_ids = {doctor.doctor_id for doctor in team}
            is_day_shift = shift.shift_type == "day"
            self.assertEqual(len(team_ids), 3 if is_day_shift and shift_date.weekday() < 5 else 2)
            for doctor_id in team_ids:
                self.assertNotIn((shift_date, doctor_id), assigned_doctor_days)
                assigned_doctor_days.add((shift_date, doctor_id))
            if 8 <= shift_date.day <= 14:
                self.assertNotIn(1, team_ids)
            if shift_date.weekday() == 0 and shift_date.day != 22:
                self.assertNotIn(2, team_ids)
            if shift_date.day <= 14 and not is_day_shift:
                self.assertNotIn(3, team_ids)
            if shift_date.weekday() < 5:
                self.assertFalse({5, 6} <= team_ids)
            if 7 in team_ids:
                gabriela_workdays.add(shift_date.day)
            if 8 in team_ids and is_day_shift:
                hana_day_shift_weeks.add(shift_date.isocalendar()[:2])
            if 4 in team_ids:
                david_shift_count += 1
        self.assertLessEqual(david_shift_count, 8)
        self.assertEqual(len(hana_day_shift_weeks), 4)
        for day in gabriela_workdays:
            self.assertFalse(set(range(day, day + 4)) <= gabriela_workdays)


class ProcessTest(unittest.TestCase):
    """Check parallel searches and worker controls using temporary output folders."""
    def start_example(self, code, **changes):
        """
        Start an example and register cleanup for its workers and files.

        :param code: Example file name prefix.
        :param changes: Configuration overrides for this test.
        :return: Calculation used to inspect the run.
        :raises ValueError: If the modified configuration is invalid.
        """
        config = {**load_example(code), **changes}
        validate_config(config)
        temporary_directory = TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        calculation = Calculation(
            config, create_doctors(config["doctors"]),
            generate_shifts(config), Path(temporary_directory.name),
        )
        self.addCleanup(calculation.stop)
        calculation.start()
        return calculation

    def wait_for_results(self, calculation):
        """
        Wait up to twelve seconds for each worker to finish successfully.

        :param calculation: Calculation whose workers to join.
        :return: Total number of saved schedules.
        :raises AssertionError: If a worker fails or does not finish in time.
        """
        for process in calculation.processes:
            process.join(12)
            self.assertEqual(process.exitcode, 0)
        return sum(calculation.control.counts)

    def test_all_and_limit(self):
        """Check unique CSV results when searching exhaustively or with a shared limit."""
        for mode, limit, expected_count in [("ALL", 1, 4), ("LIMIT", 3, 3), ("LIMIT", 10, 4)]:
            calculation = self.start_example("VO1", mode=mode, limit=limit)
            self.assertEqual(self.wait_for_results(calculation), expected_count)
            rows = []
            for path in calculation.folder.glob("*.csv"):
                with path.open(encoding="utf-8-sig", newline="") as file:
                    rows.extend(list(csv.reader(file))[1:])
            self.assertEqual(len(set(map(tuple, rows))), expected_count)
            for _, first_day, first_night, second_day, second_night in rows:
                self.assertNotEqual(first_day, first_night)
                self.assertNotEqual(second_day, second_night)

    def test_qualifications_and_pairs(self):
        """Check qualifications and colleague restrictions in saved schedules."""
        calculation = self.start_example("VU3")
        self.assertEqual(self.wait_for_results(calculation), 10)
        unique_schedules = set()
        for path in calculation.folder.glob("*.csv"):
            with path.open(encoding="utf-8-sig", newline="") as file:
                for row in csv.DictReader(file):
                    unique_schedules.add(tuple(row.values()))
                    for key, names in row.items():
                        if key == "Preferences met":
                            continue
                        team = {int(name.split()[0]) for name in names.split(", ")}
                        self.assertEqual(len(team), 2)
                        self.assertTrue(team & {1, 2, 3, 7})
                        self.assertFalse({2, 3} <= team)
                        if 4 in team:
                            self.assertTrue(team & {1, 7})
                        if key.endswith("night"):
                            self.assertNotIn(8, team)
        self.assertEqual(len(unique_schedules), 10)

    def test_shortage(self):
        """Verify that insufficient staffing prevents a search."""
        calculation = self.start_example("R5X")
        self.assertIn("short by 2", calculation.issues[0])
        self.assertEqual(calculation.state(), "INFEASIBLE")

    def test_pause_resume_restart_stop(self):
        """Check that results pause, resume and stop and that restart replaces workers."""
        calculation = self.start_example("VT2", processes=2)
        calculation.pause()
        for _ in range(200):
            if calculation.state() == "PAUSED":
                break
            time.sleep(0.02)
        self.assertEqual(calculation.state(), "PAUSED")
        count = sum(calculation.control.counts)
        time.sleep(0.1)
        self.assertEqual(sum(calculation.control.counts), count)
        calculation.resume()
        for _ in range(200):
            if sum(calculation.control.counts) > count:
                break
            time.sleep(0.01)
        self.assertGreater(sum(calculation.control.counts), count)
        previous_processes = calculation.processes
        calculation.restart()
        self.assertFalse(any(process.is_alive() for process in previous_processes))
        calculation.stop()
        self.assertFalse(calculation.is_running())

    def test_timeout_includes_pause(self):
        """Verify that the timeout continues to run while workers are paused."""
        calculation = self.start_example("VT2", mode="TIMEOUT", timeout=1)
        calculation.pause()
        self.wait_for_results(calculation)
        self.assertEqual(calculation.state(), "TIMEOUT")


if __name__ == "__main__":
    unittest.main()
