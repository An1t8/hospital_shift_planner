from datetime import date


class Doctor:
    def __init__(self, doctor_id: int, name: str, unavailable_dates=None, unavailable_weekdays=None, allowed_shifts=None):
        self.doctor_id = doctor_id
        self.name = name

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
