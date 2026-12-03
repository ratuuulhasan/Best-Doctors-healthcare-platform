from datetime import datetime, timedelta
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from billing.patients import features
from directory.models import Chamber, Doctor
from .models import Appointment, AppointmentStatusHistory, Review
from .notifications import notify

SLOT = timedelta(minutes=30)
RELEASED = ("cancelled", "rejected")


def within_schedule(chamber, start):
    from directory.sessions import sessions_on
    local = timezone.localtime(start)
    duration = timedelta(minutes=chamber.slot_minutes)
    end = local + duration
    last_day = (end - timedelta(microseconds=1)).date()
    if last_day != local.date() and not chamber.available(end - timedelta(microseconds=1)):
        return False
    return any(
        opens <= local and end <= closes and (local - opens) % duration == timedelta(0)
        for opens, closes in sessions_on(chamber, local.date())
    )


def visible_appointments(user, rights):
    from django.db.models import Q
    mine = Q(patient=user)
    if "history" not in rights:
        mine &= Q(status__in=["pending","confirmed"])
    return Appointment.objects.filter(mine | Q(chamber__doctor__owner=user))


def validate_slot(chamber, start, exclude=None):
    local = timezone.localtime(start)
    if start <= timezone.now() + timedelta(minutes=chamber.cutoff_minutes) or local.second or local.microsecond:
        raise ValidationError("Choose an available future appointment time.")
    if not within_schedule(chamber, start):
        raise ValidationError("The full appointment must fit inside an open chamber session.")
    active = Appointment.objects.filter(chamber__doctor_id=chamber.doctor_id).exclude(status__in=RELEASED).exclude(pk=exclude)
    busy = active.filter(start__gt=start-timedelta(hours=1), start__lt=start+timedelta(minutes=chamber.slot_minutes))
    if any(t + timedelta(minutes=n) > start for t, n in busy.values_list("start", "duration_minutes")):
        raise ValidationError("The doctor is already booked during this time.")
    if chamber.daily_limit is not None and active.filter(chamber=chamber, start__date=local.date()).count() >= chamber.daily_limit:
        raise ValidationError("The chamber has reached its booking limit for this date.")


def record(booking, actor, event=None):
    AppointmentStatusHistory.objects.create(appointment=booking, actor=actor, status=event or booking.status, start=booking.start)
    recipients = {booking.patient_id: booking.patient} if booking.patient_id else {}
    owner = booking.chamber.doctor.owner
    if owner:
        recipients[owner.pk] = owner
    for user in recipients.values():
        notify(user, f"Appointment #{booking.pk} · {booking.status} · {timezone.localtime(booking.start):%Y-%m-%d %H:%M}.")


@transaction.atomic
def reserve(user, data):
    rights = features(user)
    if "booking" not in rights:
        raise PermissionDenied("An active appointment booking plan is required.")
    return reserve_slot(user, data, priority="priority" in rights)


@transaction.atomic
def reserve_slot(user, data, priority=False, public_request=False):
    doctor = Doctor.public().select_for_update(of=("self",)).filter(pk=data["chamber"].doctor_id).first()
    if not doctor:
        raise ValidationError("This doctor is no longer available.")
    if public_request:
        from billing.permissions import doctor_rights
        if "booking" not in doctor_rights(doctor):
            raise PermissionDenied
    chamber = Chamber.objects.filter(pk=data["chamber"].pk, doctor=doctor).first()
    if not chamber:
        raise ValidationError("This chamber is no longer available.")
    validate_slot(chamber, data["start"])
    try:
        with transaction.atomic():
            booking = Appointment.objects.create(**{**data, "chamber": chamber}, patient=user, fee=chamber.fee, duration_minutes=chamber.slot_minutes, priority=priority)
    except IntegrityError as exc:
        raise ValidationError("This time has already been reserved.") from exc
    record(booking, user)
    return booking


@transaction.atomic
def update_booking(booking_id, actor, status, start=None):
    booking = Appointment.objects.select_for_update(of=("self",)).select_related("chamber__doctor").get(pk=booking_id)
    manager = actor.pk == booking.chamber.doctor.owner_id or actor.has_perm("care.change_appointment")
    if not manager and (actor.pk != booking.patient_id or status != "cancelled"):
        raise PermissionDenied
    if booking.status not in ("pending","confirmed"):
        raise ValidationError("This appointment is closed.")
    event = status
    if status == "cancelled":
        if not manager and booking.start <= timezone.now() + timedelta(hours=settings.CANCELLATION_HOURS):
            raise ValidationError("The patient cancellation window has closed.")
    elif status == "rescheduled":
        Doctor.objects.select_for_update().get(pk=booking.chamber.doctor_id)
        validate_slot(booking.chamber, start, exclude=booking.pk)
        booking.duration_minutes = booking.chamber.slot_minutes
        booking.start, booking.reminder_sent = start, False
        status = "confirmed"
    elif (booking.status,status) not in {("pending","confirmed"),("pending","rejected"),("confirmed","completed"),("confirmed","no_show")}:
        raise ValidationError("This status change is unavailable.")
    elif status in ("completed","no_show") and booking.start > timezone.now():
        raise ValidationError("The appointment has not started yet.")
    booking.status = status
    booking.save(update_fields=["start","status","reminder_sent","duration_minutes"])
    record(booking, actor, event)
    return booking


def eligible_visits(user, doctor):
    return Appointment.objects.filter(patient=user, chamber__doctor=doctor, status="completed", review__isnull=True).order_by("-start")


@transaction.atomic
def submit_review(user, doctor, values, appointment=None):
    visits = eligible_visits(user, doctor).select_for_update(of=("self",))
    visit = visits.filter(pk=appointment).first() if appointment else visits.first()
    if not visit:
        raise ValidationError("Choose one of your completed, unreviewed appointments.")
    try:
        with transaction.atomic():
            return Review.objects.create(patient=user, doctor=doctor, appointment=visit, **values)
    except IntegrityError as exc:
        raise ValidationError("This appointment already has a review.") from exc
