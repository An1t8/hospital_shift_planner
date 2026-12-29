from datetime import date


class Doctor:
    def __init__(self, doctor_id: int, name: str,
                 unavailable_dates=None,
                 unavailable_weekdays=None,
                 allowed_shifts=None,
                 max_shifts=None,
                 min_shifts=0,
                 rest_after_night=False,
                 consecutive_nights_allowed=True,
                 max_consecutive_days=None,
                 qualifications=None,
                 must_work_with=None,
                 cannot_work_with=None,
                 min_weekly_shifts=0,
                 max_weekly_shifts=None):

        self.doctor_id = doctor_id
        self.name = name
        self.max_shifts = max_shifts
        self.min_shifts = min_shifts
        self.min_weekly_shifts = min_weekly_shifts
        self.max_weekly_shifts = max_weekly_shifts
        self.rest_after_night = rest_after_night
        self.consecutive_nights_allowed = consecutive_nights_allowed
        self.max_consecutive_days = max_consecutive_days

        if unavailable_dates is not None:
            self.unavailable_dates = unavailable_dates
        else:
            self.unavailable_dates = []

        if unavailable_weekdays is not None:
            self.unavailable_weekdays = unavailable_weekdays
        else:
            self.unavailable_weekdays = []

        if allowed_shifts is not None:
            self.allowed_shifts = allowed_shifts
        else:
            self.allowed_shifts = ["day", "night"]

        if qualifications is not None:
            self.qualifications = qualifications
        else:
            self.qualifications = []

        if must_work_with is not None:
            self.must_work_with = must_work_with
        else:
            self.must_work_with = []

        if cannot_work_with is not None:
            self.cannot_work_with = cannot_work_with
        else:
            self.cannot_work_with = []


class Shift:
    def __init__(self, day: date, shift_type: str, required_doctors: int,
                 required_qualifications=None, blocked_ids=None, forbidden_pairs=None):

        self.day = day
        self.shift_type = shift_type
        self.required_doctors = required_doctors

        if required_qualifications is not None:
            self.required_qualifications = required_qualifications
        else:
            self.required_qualifications = []

        if blocked_ids is not None:
            self.blocked_ids = blocked_ids
        else:
            self.blocked_ids = set()

        if forbidden_pairs is not None:
            self.forbidden_pairs = forbidden_pairs

        else:
            self.forbidden_pairs = []







