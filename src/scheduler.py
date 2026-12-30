"""Build schedules one shift at a time and undo assignments when trying another team."""

from itertools import combinations
from rules import can_work, is_available, team_meets_requirements, weekly_minimums_met


def needs_shift_this_week(doctor, shift, assigned_shifts):
    """
    Check whether a doctor still needs this type of shift this week.

    :param doctor: Doctor being considered.
    :param shift: Proposed day or night shift.
    :param assigned_shifts: Shifts already assigned to the doctor.
    :return: True if the weekly minimum for this shift type is unmet.
    """
    if shift.shift_type == "day":
        minimum = doctor.min_weekly_day_shifts
    else:
        minimum = doctor.min_weekly_night_shifts

    if minimum == 0:
        return False

    matching_shifts = sum(
        previous_shift.shift_type == shift.shift_type and previous_shift.week == shift.week
        for previous_shift in assigned_shifts
    )
    return matching_shifts < minimum


def generate_schedule(doctors, shifts, worker_id, worker_count, should_stop):
    """
    Search for valid schedules by trying teams and undoing assignments.

    :param doctors: Doctors available for planning.
    :param shifts: Shifts in chronological order.
    :param worker_id: Zero-based index of this worker.
    :param worker_count: Number of workers sharing the search.
    :param should_stop: Callback that returns True to end the search.
    :yields: Each complete schedule found by this worker.
    """
    shifts_by_doctor = {doctor.doctor_id: [] for doctor in doctors}
    schedule = []
    candidates_by_shift = []

    for planned_shift in shifts:
        if should_stop():
            return
        candidates = [doctor for doctor in doctors if is_available(doctor, planned_shift)]
        # A preference affects the order of the search, never eligibility.
        candidates.sort(key=lambda doctor: planned_shift.shift_type not in doctor.preferred_shifts)
        candidates_by_shift.append(candidates)

    def search(shift_index, work_divided):
        """
        Try teams for the next shift and backtrack after each choice.

        :param shift_index: Index of the next shift to fill.
        :param work_divided: Whether workers have already split the search.
        :yields: Complete schedules extending the current assignments.
        """
        if should_stop():
            return

        if shift_index == len(shifts):
            if not work_divided and worker_id != 0:
                return
            for doctor in doctors:
                if len(shifts_by_doctor[doctor.doctor_id]) < doctor.min_shifts:
                    return
            yield schedule.copy()
            return

        shift = shifts[shift_index]
        next_index = shift_index + 1
        last_shift_of_week = next_index == len(shifts) or shifts[next_index].week != shift.week
        available_doctors = [
            candidate for candidate in candidates_by_shift[shift_index]
            if can_work(candidate, shift, shifts_by_doctor[candidate.doctor_id])
        ]

        def needs_this_shift(candidate):
            """
            Prioritize candidates who still need this shift type.

            :param candidate: Doctor being ranked.
            :return: True if this assignment helps meet a weekly minimum.
            """
            return needs_shift_this_week(candidate, shift, shifts_by_doctor[candidate.doctor_id])

        available_doctors.sort(key=needs_this_shift, reverse=True)
        divide_here = not work_divided and len(available_doctors) > shift.required_doctors
        possible_teams = combinations(available_doctors, shift.required_doctors)
        for team_index, team in enumerate(possible_teams):
            if should_stop():
                return
            if divide_here and team_index % worker_count != worker_id:
                continue
            if not team_meets_requirements(team, shift):
                continue

            schedule.append((shift, team))
            for doctor in team:
                shifts_by_doctor[doctor.doctor_id].append(shift)

            if not last_shift_of_week or weekly_minimums_met(doctors, shifts_by_doctor, shift.week):
                yield from search(next_index, work_divided or divide_here)

            for doctor in team:
                shifts_by_doctor[doctor.doctor_id].pop()
            schedule.pop()

    yield from search(0, False)
