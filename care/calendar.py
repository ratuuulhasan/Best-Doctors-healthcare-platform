from datetime import datetime, time, timedelta
from django.utils import timezone
from .models import Appointment
from .services import RELEASED, within_schedule


def calendar_days(chamber, first, count, reservations=None):
    begins = timezone.make_aware(datetime.combine(first, time.min))
    ends = begins + timedelta(days=count)
    busy = reservations if reservations is not None else list(Appointment.objects.filter(chamber__doctor_id=chamber.doctor_id,
        start__gt=begins-timedelta(hours=1), start__lt=ends).exclude(status__in=RELEASED)
        .values_list("start", "duration_minutes", "chamber_id"))
    duration = timedelta(minutes=chamber.slot_minutes)
    cutoff = timezone.now() + timedelta(minutes=chamber.cutoff_minutes)
    for offset in range(count):
        day = first + timedelta(days=offset)
        starts = set()
        from directory.sessions import sessions_on
        for candidate, close in sessions_on(chamber, day):
            while candidate + duration <= close:
                if candidate.date() == day and candidate > cutoff and within_schedule(chamber, candidate):
                    starts.add(candidate)
                candidate += duration

        full = chamber.daily_limit is not None and sum(
            cid == chamber.pk and timezone.localtime(t).date() == day for t, minutes, cid in busy
        ) >= chamber.daily_limit
        slots = []
        for candidate in sorted(starts):
            free = not full and not any(t < candidate+duration and t+timedelta(minutes=n) > candidate for t,n,cid in busy)
            slots.append({"time": candidate.strftime("%H:%M"), "available": free})
        yield {"date": day.isoformat(), "slots": slots}


def reservations_for_doctors(ids, first, count):
    from collections import defaultdict
    starts = timezone.make_aware(datetime.combine(first, time.min))
    rows = Appointment.objects.filter(chamber__doctor_id__in=ids, start__gt=starts-timedelta(hours=1),
        start__lt=starts+timedelta(days=count)).exclude(status__in=RELEASED).values_list(
            "chamber__doctor_id","start","duration_minutes","chamber_id")
    result = defaultdict(list)
    for pk, start, duration, chamber in rows:
        result[pk].append((start,duration,chamber))
    return result
