from datetime import date, timedelta
from urllib.parse import urlencode
from uuid import uuid4

from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from billing.permissions import doctor_rights
from directory.contact import phone_digits
from directory.models import Chamber, Doctor
from publishing.i18n import get_lang
from publishing.models import Setting
from .forms import BookingForm
from .models import Appointment
from .services import reserve_slot


class PublicForm(BookingForm):
    consent = forms.BooleanField()
    email = forms.EmailField(required=False)

    class Meta(BookingForm.Meta):
        fields = ("chamber", "consultation", "start", "name", "phone", "email")

    def __init__(self, *args, lang, **kwargs):
        super().__init__(*args, **kwargs)
        labels = {
            "chamber": ("চেম্বার", "Chamber"), "consultation": ("পরামর্শের ধরন", "Consultation type"),
            "start": ("বাংলাদেশের তারিখ ও সময়", "Date and time in Bangladesh"),
            "name": ("রোগীর নাম", "Patient name"), "phone": ("মোবাইল নম্বর", "Mobile number"),
            "email": ("ইমেইল (ঐচ্ছিক)", "Email (optional)"),
            "consent": ("এই অনুরোধ পরিচালনার জন্য আমার যোগাযোগের তথ্য ব্যবহারে সম্মতি দিচ্ছি।",
                        "I consent to the use of my contact details to manage this appointment request."),
        }
        for key, values in labels.items():
            self.fields[key].label = values[lang == "en"]
        if lang == "bn":
            names = {"In-Clinic Visit":"চেম্বারে", "Telehealth":"টেলিহেলথ", "Online Video":"ভিডিও কল"}
            self.fields["consultation"].choices = [(value, names.get(value,label)) for value,label in self.fields["consultation"].choices]
        self.fields["start"].widget.attrs["data-calendar-start"] = "1"

    def clean_phone(self):
        return phone_digits(self.cleaned_data["phone"])

    def clean_start(self):
        start = self.cleaned_data["start"]
        if timezone.localtime(start).date() > timezone.localdate() + timedelta(days=371):
            raise forms.ValidationError("Choose an appointment within the booking calendar.")
        return start


@require_GET
def calendar(request, pk):
    chamber = get_object_or_404(Chamber.objects.select_related("doctor").prefetch_related(
        "schedules", "closures", "doctor__leave_dates"), pk=pk, active=True,
        doctor__status="approved", doctor__active=True)
    if "booking" not in doctor_rights(chamber.doctor):
        raise PermissionDenied
    today = timezone.localdate()
    try:
        first = date.fromisoformat(request.GET.get("date") or today.isoformat())
    except ValueError:
        return JsonResponse({"error": "Invalid date"}, status=400)
    if not today <= first <= today + timedelta(days=365):
        return JsonResponse({"error": "Date out of range"}, status=400)
    from .calendar import calendar_days
    days = list(calendar_days(chamber, first, 7))
    return JsonResponse({"days": days, "fee": chamber.fee})


@require_http_methods(["GET", "POST"])
def request_visit(request, slug):
    doctor = get_object_or_404(Doctor.public(), slug=slug)
    if "booking" not in doctor_rights(doctor):
        raise PermissionDenied
    chambers = doctor.chambers.filter(active=True)
    initial_chamber = chambers.values_list("pk", flat=True).first()
    requested = request.GET.get("chamber", "")
    if requested.isascii() and requested.isdigit() and len(requested) <= 9 and chambers.filter(pk=int(requested)).exists():
        initial_chamber = int(requested)
    form = PublicForm(request.POST if request.method == "POST" else None, doctor=doctor,
                      lang=get_lang(request), initial={"chamber": initial_chamber})
    if form.is_valid():
        values = form.cleaned_data.copy()
        values.pop("consent")
        values.update(reference=uuid4(), consent_at=timezone.now(), visit="New patient")
        try:
            booking = reserve_slot(request.user if request.user.is_authenticated else None, values, public_request=True)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            from django.db import transaction
            from .whatsapp import send_request_template
            transaction.on_commit(lambda: send_request_template(booking), robust=True)
            return redirect("public-booking-status", reference=booking.reference)
    return render(request, "care/request.html", {"doctor": doctor, "form": form})


@never_cache
@require_GET
def status(request, reference):
    booking = get_object_or_404(Appointment.objects.select_related("chamber__doctor"), reference=reference)
    doctor = booking.chamber.doctor
    support = Setting.objects.filter(key="support_whatsapp").values_list("value", flat=True).first()
    number = support
    if "direct_contact" in doctor_rights(doctor):
        for item in (booking.chamber, doctor):
            if item.whatsapp_access != "disabled" and item.whatsapp:
                number = item.whatsapp
                break
    try:
        digits = phone_digits(number)
    except ValidationError:
        link = ""
    else:
        message = (f"Best Doctors অ্যাপয়েন্টমেন্টের অনুরোধ · {doctor} · {booking.chamber} · "
                   f"{timezone.localtime(booking.start):%d/%m/%Y %H:%M} · {reference.hex[:12].upper()}")
        link = "https://wa.me/" + digits + "?" + urlencode({"text": message})
    response = render(request, "care/status.html", {"booking": booking, "wa": link, "short_ref": reference.hex[:12].upper(),
                      "rescheduled": booking.history.filter(status="rescheduled").exists()})
    response["Referrer-Policy"] = "no-referrer"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
