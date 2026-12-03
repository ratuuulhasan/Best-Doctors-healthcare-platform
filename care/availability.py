from datetime import date, datetime

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from billing.patients import features
from .calendar import calendar_days
from directory.models import Chamber



def slots(request, pk):
    chamber = get_object_or_404(
        Chamber.objects.prefetch_related("schedules", "closures", "doctor__leave_dates"),
        pk=pk, active=True,
        doctor__status="approved",
        doctor__active=True,
    )
    if not (request.user.is_authenticated and request.user.pk == chamber.doctor.owner_id):
        if not features(request.user).intersection({"booking", "availability"}):
            return JsonResponse({"error": "A patient plan with calendar access is required."}, status=403)
    try:
        day = date.fromisoformat(request.GET.get("date", ""))
    except ValueError:
        return JsonResponse({"error": "Choose a date."}, status=400)
    if day < timezone.localdate() or day >= date.max:
        return JsonResponse({"slots": []})
    result = next(calendar_days(chamber, day, 1))
    return JsonResponse({"slots": [s["time"] for s in result["slots"] if s["available"]]})


def next_openings(doctor, chambers, reservations=None):
    found = {}
    for chamber in chambers:
        for day in calendar_days(chamber, timezone.localdate(), 14, reservations):
            available = next((s["time"] for s in day["slots"] if s["available"]), None)
            if available:
                found[chamber.pk] = timezone.make_aware(datetime.fromisoformat(day["date"] + "T" + available))
                break
    return found