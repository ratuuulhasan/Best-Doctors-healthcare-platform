from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from accounts.rbac import role_required
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Exists, F, OuterRef, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from publishing.support import SERVICES
from publishing.models import Article, Setting
from care.public_booking import PublicForm
from publishing.i18n import get_lang
from care.models import Appointment
from accounts.views import Signup, _attach_dev_activation_hint, send_activation
from django.db import IntegrityError, transaction
from .forms import ApplicationForm, TYPES
from .models import (
    Area,
    Department,
    Doctor,
    HOSPITAL_CATEGORIES,
    Specialty,
    Hospital,
    Division,
    District,
    Upazila,
    ProfileChange,
)
from .analytics import track
from .search import search


def home(request):
    from .conditions import recommendations
    symptoms, diseases, _ = recommendations(request.GET.get('q', '').strip()[:150])
    qs = search(request.GET)
    if request.method == "GET" and "page" not in request.GET:
        for key, model in (("specialty", Specialty), ("district", District)):
            raw = request.GET.get(key, "")
            if raw.isascii() and raw.isdigit() and len(raw) <= 9 and model.objects.filter(pk=int(raw)).exists():
                track(key, int(raw))
    public = Q(doctor__status="approved", doctor__active=True)
    extra = Q(
        additional_doctors__status="approved", additional_doctors__active=True
    ) & ~Q(additional_doctors__specialty=F("pk"))
    specialties = Specialty.objects.annotate(
        total=Count("doctor", filter=public, distinct=True)
        + Count("additional_doctors", filter=extra, distinct=True)
    )
    hospitals = Hospital.objects.annotate(total=Count("doctor", filter=public))
    tags = {}
    for values in Doctor.public().values_list("tags", flat=True):
        for tag in {t.strip() for t in values.split(",") if t.strip()}:
            tags[tag] = tags.get(tag, 0) + 1
    page = Paginator(qs, 9).get_page(request.GET.get("page"))
    from billing.permissions import rights_for_doctors
    from care.calendar import reservations_for_doctors
    from care.availability import next_openings
    from django.utils import timezone
    ids = [doctor.pk for doctor in page]
    page_rights = rights_for_doctors(ids)
    reservations = reservations_for_doctors(ids, timezone.localdate(), 14)
    for listing in page:
        listing.card_rights = page_rights[listing.pk]
        chambers = [c for c in listing.chambers.all() if c.active]
        if "booking" in listing.card_rights and listing.consultation_types:
            listing.next_slot = min(next_openings(listing, chambers, reservations[listing.pk]).values(), default=None)
    chips = []
    lookups = {"specialty":specialties, "hospital":hospitals, "division":Division.objects,
               "district":District.objects, "upazila":Upazila.objects, "area":Area.objects}
    for key in ("q", *lookups, "designation", "gender", "consultation", "min_fee", "max_fee", "experience", "date", "availability", "rating", "verified"):
        value = request.GET.get(key)
        if not value:
            continue
        label = value[:150]
        if key in lookups and value.isascii() and value.isdigit() and len(value) <= 9:
            selected = lookups[key].filter(pk=int(value)).first()
            if selected:
                label = str(selected)
        if key == "verified":
            label = "যাচাইকৃত" if get_lang(request) == "bn" else "Verified"
        if key in ("min_fee","max_fee"):
            label = ("≥ ৳" if key == "min_fee" else "≤ ৳") + label
        remaining = request.GET.copy()
        remaining.pop(key)
        remaining.pop("page", None)
        chips.append((label, request.path + "?" + remaining.urlencode()))
    return render(
        request,
        "directory/home.html",
        {
            "hero_doctor": Doctor.public().exclude(photo="", reference_photo="").order_by("name","pk").first(),
            "active_filters":chips,
            "support_services": SERVICES,
            "urgent": symptoms.filter(urgent=True).exists() or diseases.filter(urgent=True).exists(),
            "page": page,
            "specialties": specialties,
            "hospitals": hospitals,
            "departments": Department.objects.prefetch_related("specialties").all(),
            "divisions": Division.objects.all(),
            "districts": District.objects.select_related("division"),
            "upazilas": Upazila.objects.select_related("district"),
            "tags": sorted(tags.items(), key=lambda t: -t[1])[:14],
            "designations": Doctor.public()
            .exclude(designation="")
            .order_by("designation")
            .values_list("designation", flat=True)
            .distinct(),
            "areas": Area.objects.all(),
            "genders": Doctor.public()
            .exclude(gender="")
            .order_by("gender")
            .values_list("gender", flat=True)
            .distinct(),
            "types": TYPES,
            "posts": Article.objects.filter(kind="blog", published=True)[:3],
            "services": Article.objects.filter(kind="services", published=True)[:3],
        },
    )


def detail(request, slug):
    doctor = get_object_or_404(
        Doctor.public().prefetch_related("chambers__schedules", "chambers__closures", "leave_dates"),
        slug=slug,
    )
    Doctor.objects.filter(pk=doctor.pk).update(views=F("views") + 1)
    doctor.views += 1
    if request.method == "GET":
        track("profile", doctor.pk)
    from billing.permissions import doctor_rights
    from care.services import eligible_visits
    from care.availability import next_openings
    from .contact import whatsapp_link
    rights = doctor_rights(doctor)
    from billing.patients import features
    legacy_contact = "direct_contact" in features(request.user) and "direct_contact" not in rights
    chambers = [c for c in doctor.chambers.all() if c.active]
    openings = next_openings(doctor, chambers) if "availability" in rights else {}
    for chamber in chambers:
        chamber.next_opening = openings.get(chamber.pk)
        chamber.chat_url = whatsapp_link(chamber, rights) if "direct_contact" in rights else ""
    reviews = doctor.reviews.filter(approved=True).annotate(
        verified_visit=Q(appointment__status="completed")
    )
    from .profile import profile_sections
    return render(
        request,
        "directory/detail.html",
        {
            **profile_sections(request, doctor, chambers, reviews, rights),
            "doctor": doctor,
            "reviews": reviews,
            "rights": rights,
            "chambers": chambers,
            "legacy_chat": whatsapp_link(doctor, {"direct_contact"}) if legacy_contact else "",
            "doctor_chat": whatsapp_link(doctor, rights) if "direct_contact" in rights else "",
            "responses_enabled": Setting.objects.filter(key="doctor_review_responses", value="1").exists(),
            "can_review": request.user.is_authenticated and eligible_visits(request.user, doctor).exists(),
            "distribution": reviews.order_by().values("rating").annotate(total=Count("id")).order_by("-rating"),
            "booking_form": PublicForm(doctor=doctor, lang=get_lang(request), initial={"chamber":chambers[0].pk if chambers else None}),
            "faqs": Article.objects.filter(kind="faq", published=True)[:4],
            "share_url": request.build_absolute_uri(doctor.get_absolute_url()),
            "related": Doctor.public()
            .filter(specialty=doctor.specialty)
            .exclude(pk=doctor.pk)[:3],
            "saved": request.user.is_authenticated
            and doctor.favorite_set.filter(patient=request.user).exists(),
            "rating": reviews.aggregate(value=Avg("rating"))["value"],
        },
    )


def apply(request):
    owner = request.user if request.user.is_authenticated else None
    if owner and Doctor.objects.filter(owner=owner).exists():
        return redirect("dashboard")
    form = ApplicationForm(
        request.POST or None,
        request.FILES or None,
        initial={"requested_plan": request.session.get("listing_plan", "basic")},
    )
    wants_account = not owner and request.POST.get("create_account") == "on"
    signup = Signup(
        request.POST if wants_account else None,
        prefix="account",
        use_required_attribute=False,
    )
    if form.is_valid() and (not wants_account or signup.is_valid()):
        try:
            with transaction.atomic():
                if wants_account:
                    owner = signup.save_pending()
                    owner.role = "doctor"
                    owner.save(update_fields=["role"])
                doctor = form.submit(owner)
        except IntegrityError:
            form.add_error(
                None,
                "A matching account or registration already exists. Check your details.",
            )
        else:
            request.session.pop("listing_plan", None)
            if wants_account:
                sent, err = send_activation(owner, request=request)
                if sent and "console" in settings.EMAIL_BACKEND:
                    _attach_dev_activation_hint(request, owner)
                elif not sent:
                    messages.warning(
                        request,
                        f"Account created, but activation email delivery failed ({err}).",
                    )
                    _attach_dev_activation_hint(request, owner)
            send_mail(
                "Doctor profile received",
                "Your profile is pending review.",
                None,
                [doctor.review_email],
                fail_silently=True,
            )
            messages.success(request, "Your profile has been submitted for review.")
            return redirect("doctor-login" if wants_account else "home")
    return render(
        request,
        "directory/apply.html",
        {"form": form, "signup": signup, "wants_account": wants_account},
    )


def browse(request, kind, slug=None):
    model = Hospital if kind == "hospitals" else Specialty
    if slug:
        item = get_object_or_404(model, slug=slug)
        doctors = Doctor.public()
        doctors = (
            doctors.filter(Q(hospital=item) | Q(chambers__hospital=item)).distinct()
            if kind == "hospitals"
            else doctors.filter(
                Q(specialty=item) | Q(additional_specialties=item)
            ).distinct()
        )
        return render(
            request,
            "directory/browse.html",
            {"item": item, "doctors": doctors, "kind": kind,
             "facility_reviews": item.visit_reviews.filter(approved=True).order_by("-created")[:10] if kind == "hospitals" else [],
             "facility_rating": item.visit_reviews.filter(approved=True).aggregate(score=Avg("rating"), total=Count("pk")) if kind == "hospitals" else {}},
        )
    rows = model.objects.all()
    if request.GET.get("q"):
        rows = rows.filter(
            Q(name__icontains=request.GET["q"]) | Q(name_bn__icontains=request.GET["q"])
        )
    if kind == "hospitals":
        for key, field in (
            ("location", "location_id"),
            ("district", "location__district_id"),
            ("division", "location__district__division_id"),
            ("specialty", "departments__id"),
        ):
            if request.GET.get(key):
                val = request.GET[key]
                rows = (
                    rows.filter(**{field: val})
                    if val.isascii() and val.isdigit() and len(val) < 10
                    else rows.none()
                )
        if request.GET.get("kind"):
            rows = rows.filter(kind=request.GET["kind"])
    return render(
        request,
        "directory/browse.html",
        {
            "items": rows.distinct(),
            "kind": kind,
            "divisions": Division.objects.all(),
            "districts": District.objects.select_related("division"),
            "locations": Upazila.objects.all(),
            "specialties": Specialty.objects.all(),
            "departments": Department.objects.prefetch_related("specialties"),
            "categories": [c[0] for c in HOSPITAL_CATEGORIES],
        },
    )


class EditForm(forms.ModelForm):
    consultation_types = forms.MultipleChoiceField(
        choices=[(item, item) for item in TYPES],
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )
    new_photo = forms.ImageField(required=False, label="Replacement profile photo")

    class Meta:
        model = Doctor
        fields = [
            "name",
            "name_bn",
            "specialty",
            "hospital",
            "location",
            "designation",
            "degrees",
            "qualifications",
            "career",
            "experience",
            "gender",
            "languages",
            "about",
            "tags",
            "services",
            "consultation_types",
            "website",
            "phone",
            "whatsapp",
            "sub_specialty",
            "min_fee",
            "max_fee",
        ]

    def clean_new_photo(self):
        photo = self.cleaned_data.get("new_photo")
        if photo and (
            photo.size > 3_000_000 or photo.image.format not in ("JPEG", "PNG", "WEBP")
        ):
            raise forms.ValidationError("Choose a JPEG, PNG or WebP under 3 MB.")
        return photo

    def clean(self):
        data = super().clean()
        low, high = data.get("min_fee"), data.get("max_fee")
        if low is not None and high is not None and high < low:
            self.add_error("max_fee", "Maximum fee must cover the minimum fee.")
        return data


@login_required
def edit(request):
    doctor = get_object_or_404(Doctor, owner=request.user, status="approved")
    form = EditForm(request.POST or None, request.FILES or None, instance=doctor)
    if form.is_valid():
        changes = {}
        for field in form.changed_data:
            if field in EditForm.Meta.fields:
                value = form.cleaned_data[field]
                changes[field] = getattr(value, "pk", value)
        if not changes and not form.cleaned_data["new_photo"]:
            return redirect("dashboard")
        ProfileChange.objects.create(
            doctor=doctor, changes=changes, photo=form.cleaned_data["new_photo"]
        )
        messages.success(request, "Changes submitted for review.")
        return redirect("dashboard")
    return render(
        request, "form.html", {"form": form, "heading": "Update professional profile"}
    )


def locations(request):
    model, key = (
        (District, "division") if "division" in request.GET else (Upazila, "district")
    )
    value = request.GET.get(key, "")
    rows = (
        model.objects.filter(**{key + "_id": value})
        if value.isascii() and value.isdigit() and len(value) < 10
        else model.objects.none()
    )
    return JsonResponse(list(rows.values("id", "name", "name_bn")), safe=False)
