from datetime import date


class Doctor:
    def __init__(self, doctor_id: int, name: str):
        self.doctor_id = doctor_id
        self.name = name


class Shift:
    def __init__(self, day: date, shift_type: str, required_doctors: int):
        self.day = day
        self.shift_type = shift_type
        self.required_doctors = required_doctors
