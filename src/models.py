"""Define data models for doctors and hospital shifts."""

from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass
class Doctor:
    """
    Represent a doctor and their scheduling restrictions.

    :param doctor_id: Unique doctor identifier.
    :param name: Full name of the doctor.
    :param unavailable_dates: Specific dates when the doctor cannot work.
    :param unavailable_weekdays: Unavailable weekdays from 0 to 6.
    :param available_dates: Exceptions to unavailable weekdays.
    :param allowed_shifts: Allowed shift types.
    :param availability_periods: Temporary availability restrictions.
    :param min_shifts: Minimum number of shifts.
    :param max_shifts: Maximum number of shifts.
    :param min_weekly_shifts: Minimum shifts per week.
    :param max_weekly_shifts: Maximum shifts per week.
    :param min_weekly_day_shifts: Minimum day shifts per week.
    :param min_weekly_night_shifts: Minimum night shifts per week.
    :param rest_after_night: Prevent a day shift after a night shift.
    :param consecutive_nights_allowed: Allow consecutive night shifts.
    :param max_consecutive_days: Maximum consecutive working days.
    :param qualifications: Doctor's professional qualifications.
    :param must_work_with: IDs of colleagues, at least one of whom must be present.
    :param cannot_work_with: IDs of colleagues forbidden on the same shift.
    :param preferred_shifts: Preferred shift types.
    """

    doctor_id: int
    name: str
    unavailable_dates: tuple = ()
    unavailable_weekdays: tuple = ()
    available_dates: tuple = ()
    allowed_shifts: tuple = ("day", "night")
    availability_periods: tuple = ()
    min_shifts: int = 0
    max_shifts: Optional[int] = None
    min_weekly_shifts: int = 0
    max_weekly_shifts: Optional[int] = None
    min_weekly_day_shifts: int = 0
    min_weekly_night_shifts: int = 0
    rest_after_night: bool = False
    consecutive_nights_allowed: bool = True
    max_consecutive_days: Optional[int] = None
    qualifications: tuple = ()
    must_work_with: tuple = ()
    cannot_work_with: tuple = ()
    preferred_shifts: tuple = ()


@dataclass
class Shift:
    """
    Represent a hospital shift and its staffing requirements.

    :param day: Date of the shift.
    :param shift_type: Type of shift, either day or night.
    :param required_doctors: Number of doctors required.
    :param required_qualifications: Qualifications required for the shift.
    :param forbidden_pairs: Pairs of doctors who cannot work together.
    """
    day: date
    shift_type: str
    required_doctors: int
    required_qualifications: tuple = ()
    forbidden_pairs: tuple = ()

    @property
    def week(self):
        """
        Get the ISO year and week number of the shift.

        :return: Tuple containing the ISO year and week number.
        """
        return self.day.isocalendar()[:2]
