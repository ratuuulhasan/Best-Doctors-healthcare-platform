from datetime import datetime, timedelta
from django.utils import timezone


def sessions_on(chamber, day):
    if not chamber.active or any(row.date == day for row in chamber.closures.all()):
        return
    if any(row.date == day for row in chamber.doctor.leave_dates.all()):
        return
    schedules = list(chamber.schedules.all())
    overrides = {row.special_date for row in schedules if row.special_date}
    for anchor in (day - timedelta(days=1), day):
        for row in schedules:
            if row.special_date:
                if row.special_date != anchor:
                    continue
            elif anchor in overrides or day in overrides or row.weekday != anchor.weekday():
                continue
            opens = timezone.make_aware(datetime.combine(anchor, row.opens))
            closes = timezone.make_aware(datetime.combine(anchor, row.closes))
            if closes <= opens:
                closes += timedelta(days=1)
            yield opens, closes
