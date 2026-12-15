from string import Template

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from accounts.rbac import admin_required
from .models import Notification, NotificationPreference, NotificationTemplate
from .notifications import CHANNELS, DEFAULTS


DELIVERY_STATES = ("queued", "sending", "submitted", "sent", "delivered", "failed", "skipped", "unknown")


@login_required
@never_cache
def inbox(request):
    rows = Notification.objects.filter(user=request.user).select_related(
        "admin_booking__chamber__doctor", "admin_booking__payment"
    ).order_by("-created", "-pk")
    return render(request, "care/inbox.html", {
        "page": Paginator(rows, 25).get_page(request.GET.get("page")),
    })


@admin_required("care.view_notification")
@never_cache
def admin_inbox(request):
    rows = Notification.objects.select_related(
        "user", "admin_booking__chamber__doctor", "admin_booking__payment"
    ).prefetch_related("deliveries").order_by("-created", "-pk")
    event = request.GET.get("event")
    state = request.GET.get("state")
    channel = request.GET.get("channel")
    if event in DEFAULTS:
        rows = rows.filter(event=event)
    delivery_filters = {}
    if state in DELIVERY_STATES:
        delivery_filters["deliveries__status"] = state
    elif state in ("read", "unread"):
        rows = rows.filter(read_at__isnull=state == "unread")
    if channel in CHANNELS:
        delivery_filters["deliveries__channel"] = channel
    if delivery_filters:
        rows = rows.filter(**delivery_filters).distinct()
    return render(request, "care/inbox.html", {
        "page": Paginator(rows, 30).get_page(request.GET.get("page")), "operations": True,
        "events": DEFAULTS, "channels": CHANNELS, "states": ("read", "unread", *DELIVERY_STATES),
    })


def mark_rows_read(rows, pk):
    rows = rows.filter(read_at__isnull=True)
    if pk is not None:
        rows = rows.filter(pk=pk)
    rows.update(read_at=timezone.now())


@login_required
@require_POST
def mark_read(request, pk=None):
    mark_rows_read(Notification.objects.filter(user=request.user), pk)
    return redirect("notification-inbox")


@admin_required("care.view_notification", "care.change_notification")
@require_POST
def admin_read(request, pk):
    mark_rows_read(Notification.objects.all(), pk)
    return redirect("notification-admin")


class PreferenceForm(forms.ModelForm):
    class Meta:
        model = NotificationPreference
        fields = ("language", "email", "whatsapp", "sms")


def edit_preferences(request, user, operations):
    preference = NotificationPreference.objects.filter(user=user).first() or NotificationPreference(user=user)
    form = PreferenceForm(request.POST if request.method == "POST" else None, instance=preference)
    if not operations and user.role == "doctor" and hasattr(user, "doctor"):
        from .doctor_whatsapp import destination
        number, key = destination(user.doctor)
        bn = request.COOKIES.get("bd_lang") == "bn"
        if number:
            label = (f"{number} নম্বরে নতুন অ্যাপয়েন্টমেন্টের WhatsApp বার্তা পেতে সম্মতি দিচ্ছি।"
                     if bn else f"I agree to receive new appointment alerts on WhatsApp at {number}.")
            form.fields["alerts"] = forms.BooleanField(required=False, label=label,
                                                      initial=preference.booking_consent == key)
            form.fields["recipient"] = forms.CharField(widget=forms.HiddenInput, initial=key, required=False)
        else:
            form.fields["alerts"] = forms.BooleanField(
                required=False, disabled=True,
                label="প্রোফাইলে WhatsApp নম্বর যোগ করুন।" if bn else "Add a valid WhatsApp number in your doctor profile.",
            )
    if form.is_valid():
        values = form.cleaned_data.copy()
        if "alerts" in values:
            consent = values.pop("alerts")
            recipient = values.pop("recipient", "")
            if consent and (not values["whatsapp"] or recipient != key):
                form.add_error("alerts", "WhatsApp চালু করে নম্বর যাচাই করুন।" if bn else "Enable WhatsApp and confirm the current number.")
            values["booking_consent"] = key if consent else ""
        if not values["whatsapp"]:
            values["booking_consent"] = ""
        if not form.errors:
            NotificationPreference.objects.update_or_create(user=user, defaults=values)
            return redirect("notification-admin" if operations else "notification-inbox")
    return render(request, "care/notification_settings.html", {
        "form": form, "recipient": user, "operations": operations,
    })


@login_required
@never_cache
def preferences(request):
    return edit_preferences(request, request.user, False)


@admin_required("care.view_notification", "care.change_notification")
@never_cache
def admin_preferences(request, pk):
    return edit_preferences(request, get_object_or_404(get_user_model(), pk=pk), True)


class TemplateForm(forms.ModelForm):
    class Meta:
        model = NotificationTemplate
        fields = ("message", "message_bn")
        labels = {"message": "English message", "message_bn": "বাংলা বার্তা"}

    def clean(self):
        values = super().clean()
        for field, message in values.items():
            template = Template(message)
            if len(message) > 500 or not template.is_valid() or set(template.get_identifiers()) - {"reference", "when"}:
                self.add_error(field, "Use up to 500 characters and only the supported placeholders.")
        return values


@admin_required("care.view_notification", "care.change_notification")
@never_cache
def templates(request):
    from django.http import Http404

    event = request.GET.get("event", "general")
    if event not in DEFAULTS:
        raise Http404
    english, bangla = DEFAULTS[event]
    row = NotificationTemplate.objects.filter(event=event).first() or NotificationTemplate(
        event=event, message=english, message_bn=bangla,
    )
    form = TemplateForm(request.POST if request.method == "POST" else None, instance=row)
    if form.is_valid():
        NotificationTemplate.objects.update_or_create(event=event, defaults=form.cleaned_data)
        return redirect("notification-admin")
    return render(request, "care/notification_settings.html", {
        "form": form, "events": DEFAULTS, "event": event, "operations": True,
    })
