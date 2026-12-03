from django.views.decorators.http import require_GET
from django.db.models import F
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone

from billing.permissions import doctor_rights
from .contact import phone_digits, whatsapp_link
from .models import Chamber, DirectoryMetric, Doctor


def track(kind, entity_id):
    row, _ = DirectoryMetric.objects.get_or_create(day=timezone.localdate(), kind=kind, entity_id=entity_id)
    DirectoryMetric.objects.filter(pk=row.pk).update(count=F("count")+1)


@require_GET
def contact_click(request, slug, channel, chamber_pk=None):
    doctor = get_object_or_404(Doctor.public(), slug=slug)
    rights = doctor_rights(doctor)
    if "direct_contact" not in rights:
        raise Http404
    profile = get_object_or_404(Chamber, doctor=doctor, pk=chamber_pk, active=True) if chamber_pk else doctor
    if channel == "whatsapp":
        url = whatsapp_link(profile, rights)
    elif channel == "phone" and profile.phone:
        from django.core.exceptions import ValidationError
        try:
            url = "tel:+" + phone_digits(profile.phone)
        except ValidationError:
            raise Http404
    else:
        raise Http404
    if not url:
        raise Http404
    from django.http import HttpResponse
    if request.method == "GET":
        track(channel, doctor.pk)
    response = HttpResponse(status=302)
    response["Location"] = url
    response["Cache-Control"] = "no-store"
    return response
