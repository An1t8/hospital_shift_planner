from datetime import date


class Doctor:
    def __init__(self, doctor_id: int, name: str, unavailable_dates=None, unavailable_weekdays=None, allowed_shifts=None, max_shifts=None, min_shifts=0, rest_after_night=False,
             consecutive_nights_allowed=True,
             max_consecutive_days=None):
        self.doctor_id = doctor_id
        self.name = name
        self.max_shifts = max_shifts
        self.min_shifts = min_shifts
        self.rest_after_night = rest_after_night
        self.consecutive_nights_allowed = consecutive_nights_allowed
        self.max_consecutive_days = max_consecutive_days


        if unavailable_dates is not None:
            self.unavailable_dates = unavailable_dates
        else:
            self.unavailable_dates = []

        if unavailable_weekdays is not None:
            self.unavailable_weekdays = unavailable_weekdays

        else: self.unavailable_weekdays = []

        if allowed_shifts is not None:
            self.allowed_shifts = allowed_shifts
        else: self.allowed_shifts = ["day", "night"]




class Shift:
    def __init__(self, day: date, shift_type: str, required_doctors: int):
        self.day = day
        self.shift_type = shift_type
        self.required_doctors = required_doctors
