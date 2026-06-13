from datetime import datetime, timedelta


def millis_between(start: datetime, end: datetime) -> int:
    """Returns the number of milliseconds between two datetime objects."""
    return int((end - start).total_seconds() * 1000)


def remove_weekend_days(start: datetime, end: datetime) -> int:
    """
    Counts the number of weekend days (Saturday/Sunday) between two datetimes.
    Used to subtract weekends from elapsed time calculations.
    """
    weekend_days = 0
    current = start.date()
    end_date = end.date()
    while current < end_date:
        if current.weekday() >= 5:  # 5 = Saturday, 6 = Sunday
            weekend_days += 1
        current += timedelta(days=1)
    return weekend_days
