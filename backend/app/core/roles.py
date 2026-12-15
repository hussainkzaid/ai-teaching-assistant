from enum import Enum


class Role(str, Enum):
    doctor = "doctor"
    ta = "ta"  # stored as "ta" in the database (users.role / course_members.role)
    student = "student"