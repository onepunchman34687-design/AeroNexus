"""The application's single clock.

AeroNexus simulates one day: **2025-08-15**. Every timestamp the application
writes - the seeded timetable, activity entries, disruptions, recovery plans and
simulated notifications - uses that one clock:

* timezone: **IST (UTC+05:30)**, matching the timetable in the specification;
* date: the fixed **demo date**, so an event lines up with flight times;
* time of day: the actual IST time at which the event happened.

Values are stored naive (no tzinfo), exactly like the seeded flight datetimes,
so reading the API from another timezone never shifts them.
"""

from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
DEMO_DATE = (2025, 8, 15)


def now_ist() -> datetime:
    """Current IST time of day on the fixed demo date (naive, IST wall-clock)."""
    current = datetime.now(IST)
    return datetime(
        DEMO_DATE[0],
        DEMO_DATE[1],
        DEMO_DATE[2],
        current.hour,
        current.minute,
        current.second,
    )
