from datetime import date, timedelta
from functools import reduce
from operator import or_

from django.db import connection
from django.db.models import Avg, Count, Exists, F, OuterRef, Q
from django.utils import timezone
from .models import Doctor, Schedule


def search(params):
    qs = (
        Doctor.public()
        .annotate(
            score=Avg("reviews__rating", filter=Q(reviews__approved=True)),
            review_count=Count("reviews", filter=Q(reviews__approved=True), distinct=True),
        )
        .prefetch_related("chambers__schedules", "chambers__hospital", "chambers__location", "chambers__closures", "leave_dates")
    )
    term = params.get("q", "").strip()
    fields = (
        "name",
        "name_bn",
        "specialty__name",
        "specialty__name_bn",
        "additional_specialties__name",
        "additional_specialties__name_bn",
        "tags",
        "services",
        "degrees",
        "designation",
        "hospital__name",
        "hospital__name_bn",
        "location__name",
        "location__name_bn",
        "location__district__name",
        "location__district__name_bn",
        "location__district__division__name",
        "location__district__division__name_bn",
        "chambers__name",
        "chambers__address",
    )
    if term:
        from .conditions import recommendations
        _, _, mapped = recommendations(term[:150])
        qs = qs.filter(reduce(or_, [Q(**{f + "__icontains": term}) for f in fields]) | Q(specialty__in=mapped) | Q(additional_specialties__in=mapped))
    for key, field in {
        "specialty": "specialty_id",
        "department": "department_id",
        "division": "location__district__division_id",
        "district": "location__district_id",
        "upazila": "location_id",
        "min_fee": "min_fee__gte",
        "max_fee": "min_fee__lte",
        "experience": "experience__gte",
        "area": "chambers__area_id",
    }.items():
        value = params.get(key)
        if value:
            if not value.isascii() or not value.isdigit() or len(value) > 9:
                return qs.none()
            condition = Q(**{field: int(value)})
            if key == "specialty":
                condition |= Q(additional_specialties__pk=int(value))
            qs = qs.filter(condition)
    if params.get("hospital"):
        value = params["hospital"]
        if not value.isascii() or not value.isdigit() or len(value) > 9:
            return qs.none()
        qs = qs.filter(Q(hospital_id=value) | Q(chambers__hospital_id=value))
    for field in ("gender", "designation"):
        if params.get(field):
            qs = qs.filter(**{field + "__iexact": params[field]})
    rating = params.get("rating")
    if rating:
        if rating not in {"1", "2", "3", "4", "5"}:
            return qs.none()
        qs = qs.filter(score__gte=int(rating))
    if params.get("verified"):
        qs = qs.filter(verified=True)
    qs = qs.distinct().order_by(
        *{
            "name": ["name"],
            "experience": [F("experience").desc(nulls_last=True)],
            "fee": [F("min_fee").asc(nulls_last=True)],
            "fee_desc": [F("min_fee").desc(nulls_last=True)],
            "rating": [F("score").desc(nulls_last=True)],
        }.get(params.get("order"), ["-featured", F("score").desc(nulls_last=True), "name"]),
        "pk"
    )
    if params.get("availability"):
        now = timezone.localtime()
        current = now.date()
        previous = current - timedelta(days=1)
        overrides = Schedule.objects.filter(chamber_id=OuterRef("chamber_id"))
        rows = Schedule.objects.filter(chamber__active=True, chamber__doctor_id=OuterRef("pk")).annotate(
            today_exception=Exists(overrides.filter(special_date=current)),
            previous_exception=Exists(overrides.filter(special_date=previous)),
        )
        today = Q(special_date=current) | Q(special_date__isnull=True, weekday=current.weekday(), today_exception=False)
        yesterday = Q(special_date=previous) | Q(special_date__isnull=True, weekday=previous.weekday(),
                                                     today_exception=False, previous_exception=False)
        clock = now.time()
        normal = today & Q(opens__lte=clock, closes__gt=clock)
        overnight = Q(opens__gt=F("closes")) & ((today & Q(opens__lte=clock)) | (yesterday & Q(closes__gt=clock)))
        qs = qs.filter(Exists(rows.filter(normal | overnight).exclude(chamber__closures__date=current)
                              .exclude(chamber__doctor__leave_dates__date=current)))
    if params.get("consultation"):
        kind = params["consultation"]
        if connection.features.supports_json_field_contains:
            qs = qs.filter(consultation_types__contains=[kind])
        else:
            qs = qs.filter(
                pk__in=[
                    pk
                    for pk, types in qs.values_list("pk", "consultation_types")
                    if kind in types
                ]
            )
    if params.get("date") or params.get("order") == "earliest":
        return order_by_openings(qs, params)
    return qs


def order_by_openings(qs, params):
    from django.db.models import Case, IntegerField, Value, When
    from billing.permissions import rights_for_doctors
    from care.calendar import calendar_days, reservations_for_doctors
    today = timezone.localdate()
    try:
        first = date.fromisoformat(params.get("date") or today.isoformat())
    except ValueError:
        return qs.none()
    if not today <= first <= today + timedelta(days=365):
        return qs.none()
    days = 1 if params.get("date") else 14
    openings = []
    doctors = list(qs)
    ids = [doctor.pk for doctor in doctors]
    rights = rights_for_doctors(ids)
    reservations = reservations_for_doctors(ids, first, days)
    for doctor in doctors:
        if "availability" not in rights[doctor.pk] or not doctor.consultation_types:
            continue
        earliest = None
        for chamber in doctor.chambers.all():
            if not chamber.active:
                continue
            for day in calendar_days(chamber, first, days, reservations[doctor.pk]):
                slot = next((s for s in day["slots"] if s["available"]), None)
                if slot:
                    stamp = day["date"] + "T" + slot["time"]
                    earliest = min(stamp, earliest) if earliest else stamp
                    break
        if earliest:
            openings.append((earliest, doctor.pk))
    if params.get("date"):
        qs = qs.filter(pk__in=[pk for _, pk in openings])
    if params.get("order") == "earliest" and openings:
        rank = Case(*[When(pk=pk, then=Value(i)) for i, (_, pk) in enumerate(sorted(openings))],
                    default=Value(len(openings)), output_field=IntegerField())
        qs = qs.order_by(rank, "name", "pk")
    return qs
