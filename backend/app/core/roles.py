from enum import Enum


class Role(str, Enum):
    doctor = "doctor"
    ta = "Teaching Assistant"           
    student = "student"