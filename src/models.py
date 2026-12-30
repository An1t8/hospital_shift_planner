from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass
class Doctor:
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
    day: date
    shift_type: str
    required_doctors: int
    required_qualifications: tuple = ()
    forbidden_pairs: tuple = ()

    @property
    def week(self):
        """Use both the ISO year and week number across New Year."""
        return self.day.isocalendar()[:2]
