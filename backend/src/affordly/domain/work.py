"""What a person does for work, in their own words. It is never needed, only helpful."""

from enum import StrEnum


class WorkStatus(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CASUAL = "casual"
    SELF_EMPLOYED = "self_employed"
    STUDENT = "student"
    ON_LEAVE = "on_leave"
    BETWEEN_JOBS = "between_jobs"
    RETIRED = "retired"
