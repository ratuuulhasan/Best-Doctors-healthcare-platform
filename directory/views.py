from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from accounts.rbac import role_required
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.utils.cache import patch_vary_headers
from django.db.models import Avg, Case, Count, Exists, F, OuterRef, Prefetch, Q, When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from publishing.models import Article
from care.models import Appointment
from accounts.views import Signup, _attach_dev_activation_hint, send_activation
from accounts.onboarding import needs_onboarding
from django.db import IntegrityError, transaction
from .forms import ApplicationForm, TYPES
from .models import (
    Department,
    Chamber,
    Doctor,
    HOSPITAL_CATEGORIES,
    Specialty,
    Hospital,
    Division,
    District,
    Upazila,
    ProfileChange,
)
from .search import listing_cards, search, text_match
from .homepage import hero_search_options, homepage_directory


HOSPITAL_PHOTOS = {
    "birdem-general-hospital": {
        "source": "https://commons.wikimedia.org/wiki/File:BIRDEM_Bangladesh.jpg",
        "author": "Imrankabirhossain",
        "license": "4.0",
    },
    "chittagong-medical-college-hospital": {
        "source": "https://commons.wikimedia.org/wiki/File:CMC_BUILDING.jpg",
        "author": "OB",
        "license": "4.0",
    },
    "dhaka-medical-college-hospital": {
        "source": "https://commons.wikimedia.org/wiki/File:West_entrance_of_Dhaka_medical_college_.jpg",
        "author": "Salim_Khandoker",
        "license": "3.0",
    },
}


def home(request):
    from .conditions import recommendations
    term = " ".join(request.GET.get("q", "").split())[:150]
    is_doctor_directory = request.resolver_match.url_name == "doctors"
    has_filters = any(value.strip() for key, value in request.GET.items() if key != "page")
    options = [] if is_doctor_directory else hero_search_options()
    hero_tags = [option for option in options if option["ids"]]
    if not is_doctor_directory and not has_filters and not request.GET.get("page"):
        return render(request, "directory/home.html", {**homepage_directory(), "hero_tags": hero_tags})
    symptoms, diseases, mapped = recommendations(term)
    selected = next((option for option in options if term.casefold() in
                     (option["en"].casefold(), option["bn"])), None)
    if selected is not None:
        mapped = Specialty.objects.filter(pk__in=selected["ids"])
    doctor_name = request.GET.get("name", "") if is_doctor_directory else ""
    qs = search(request.GET, mapped=mapped, doctor_name=doctor_name)
    if selected is not None:
        additional = Doctor.additional_specialties.through.objects.filter(specialty__in=mapped)
        qs = qs.filter(Q(specialty__in=mapped) | Q(pk__in=additional.values("doctor_id")))
    sponsored_doctors = []
    suggested_doctors = []
    if is_doctor_directory and not has_filters:
        sponsored_doctors = list(qs.filter(paid_featured=True)[:3])
        suggested_doctors = list(qs.filter(featured=True, paid_featured=False)[:3])
        qs = qs.exclude(pk__in=[doctor.pk for doctor in sponsored_doctors + suggested_doctors])

    eligible = Doctor.public().order_by().values("pk")
    public = Q(doctor__in=eligible)
    extra = Q(additional_doctors__in=eligible) & ~Q(additional_doctors__specialty=F("pk"))
    specialties = Specialty.objects.annotate(
        total=Count("doctor", filter=public, distinct=True)
        + Count("additional_doctors", filter=extra, distinct=True)
    )
    hospitals = Hospital.objects.annotate(total=Count("doctor", filter=public))
    tags = {}
    for values in Doctor.public().values_list("tags", flat=True):
        for tag in {t.strip() for t in values.split(",") if t.strip()}:
            tags[tag] = tags.get(tag, 0) + 1
    return render(
        request,
        "directory/home.html",
        {
            "is_doctor_directory": is_doctor_directory,
            "has_filters": has_filters,
            "show_home_results": has_filters or bool(request.GET.get("page")),
            "hero_tags": hero_tags,
            "missing_mapping": selected is not None and not selected["ids"],
            "sponsored_doctors": sponsored_doctors,
            "suggested_doctors": suggested_doctors,
            "urgent": (selected and selected["urgent"]) or symptoms.filter(urgent=True).exists() or diseases.filter(urgent=True).exists(),
            "suggested_departments": Department.objects.filter(specialties__in=mapped).distinct(),
            "suggested_specialties": mapped,
            "page": Paginator(qs, 9).get_page(request.GET.get("page")),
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
        Doctor.public().select_related("department", "location__district__division").prefetch_related(
            Prefetch(
                "chambers",
                queryset=Chamber.objects.filter(active=True).select_related(
                    "area", "location__district", "hospital__location__district",
                ).prefetch_related("schedules", "closures"),
                to_attr="public_chambers",
            ),
            "leave_dates",
        ),
        slug=slug,
    )
    Doctor.objects.filter(pk=doctor.pk).update(views=F("views") + 1)
    doctor.views += 1
    from billing.patients import features
    from care.services import eligible_visits
    from care.availability import next_openings
    from .contact import whatsapp_link
    rights = features(request.user)
    chambers = doctor.public_chambers
    for chamber in chambers:
        chamber.bookable = bool(
            doctor.consultation_types and chamber.consultation_fee is not None and chamber.schedules.all()
        )
    bookable = [chamber for chamber in chambers if chamber.bookable]
    openings = next_openings(doctor, bookable) if bookable else {}
    for chamber in chambers:
        chamber.next_opening = openings.get(chamber.pk)
        chamber.chat_url = whatsapp_link(chamber, rights)
    reviews = doctor.reviews.filter(approved=True).annotate(
        verified_visit=Q(appointment__status="completed")
    )
    return render(
        request,
        "directory/detail.html",
        {
            "doctor": doctor,
            "reviews": reviews,
            "rights": rights,
            "chambers": chambers,
            "can_book": bool(bookable),
            "doctor_chat": whatsapp_link(doctor, rights),
            "can_review": request.user.is_authenticated and eligible_visits(request.user, doctor).exists(),
            "distribution": reviews.order_by().values("rating").annotate(total=Count("id")).order_by("-rating"),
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
    from care.notifications import notify, notify_admins
    owner = request.user if request.user.is_authenticated else None
    if owner and Doctor.objects.filter(owner=owner).exists():
        return redirect("dashboard")
    if needs_onboarding(request.user):
        return redirect("doctor-profile-completion")
    data = request.POST if request.method == "POST" else None
    selected_plan = request.session.get("listing_plan", "basic")
    form = ApplicationForm(
        data,
        request.FILES or None,
        initial={"requested_plan": selected_plan},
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
                values = {"event": "profile_submitted", "key": f"doctor-profile:{doctor.pk}", "reference": doctor.pk}
                notify_admins(**values)
                if owner:
                    notify(owner, **values)
                if wants_account:
                    values = {"event": "doctor_registered", "key": f"doctor-registered:{owner.pk}", "reference": owner.pk}
                    notify(owner, **values)
                    notify_admins(**values)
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


MEDICINE_SLUGS = ("general-medicine", "medicine")


def medicine_doctors():
    return Doctor.public().filter(
        Q(specialty__slug__in=MEDICINE_SLUGS) | Q(additional_specialties__slug__in=MEDICINE_SLUGS)
    ).distinct()


def browse(request, kind, slug=None):
    model = Hospital if kind == "hospitals" else Specialty
    if slug:
        item = get_object_or_404(model, slug=slug)
        if kind == "hospitals":
            doctors = Doctor.public().filter(Q(hospital=item) | Q(chambers__hospital=item, chambers__active=True))
        elif slug in MEDICINE_SLUGS:
            doctors = medicine_doctors()
        else:
            doctors = Doctor.public().filter(Q(specialty=item) | Q(additional_specialties=item))
        doctors = listing_cards(doctors.distinct())
        return render(
            request,
            "directory/browse.html",
            {"item": item, "doctors": doctors, "kind": kind},
        )
    if kind == "hospitals":
        return hospital_directory(request)

    rows = model.objects.all()
    suggestions = []
    if kind == "specialties":
        suggestions = list(rows.values("slug", "name", "name_bn"))
        slugs = {s["slug"] for s in suggestions}
        if set(MEDICINE_SLUGS) <= slugs:
            rows = rows.exclude(slug="medicine")
            suggestions = [s for s in suggestions if s["slug"] != "medicine"]
        eligible = Doctor.public().order_by().values("pk")
        rows = rows.annotate(
            doctor_count=Count("doctor", filter=Q(doctor__in=eligible), distinct=True)
            + Count(
                "additional_doctors",
                filter=Q(additional_doctors__in=eligible) & ~Q(additional_doctors__specialty=F("pk")),
                distinct=True,
            )
        )
        if set(MEDICINE_SLUGS) <= slugs:
            rows = rows.annotate(doctor_count=Case(
                When(slug="general-medicine", then=medicine_doctors().count()),
                default=F("doctor_count"),
            ))
    if request.GET.get("q"):
        q = request.GET["q"].strip()
        if kind == "specialties":
            from .conditions import SPECIALIST_ALIASES
            alias_slug = SPECIALIST_ALIASES.get(q.casefold(), "")
            if q.casefold() in ("general medicine", *MEDICINE_SLUGS) or alias_slug in MEDICINE_SLUGS:
                alias_slug = "general-medicine" if "general-medicine" in slugs else "medicine"
            elif q.casefold() in ("dental", "chest medicine", "diabetes"):
                alias_slug = {"dental": "dentistry", "chest medicine": "pulmonology", "diabetes": "endocrinology"}[q.casefold()]
            q_filter = (
                Q(name__icontains=q)
                | Q(name_bn__icontains=q)
                | Q(slug__icontains=q)
                | Q(department__name__icontains=q)
                | Q(department__name_bn__icontains=q)
            )
            if alias_slug:
                q_filter |= Q(slug=alias_slug)
            rows = rows.filter(q_filter)
        else:
            rows = rows.filter(
                Q(name__icontains=q) | Q(name_bn__icontains=q)
            )
    specialist_ads = (
        Doctor.public()
        .filter(specialty__isnull=False)
        .select_related("specialty", "hospital")
        .order_by("-featured", "-verified", "-views", "-pk")[:8]
        if kind == "specialties"
        else Doctor.objects.none()
    )
    return render(
        request,
        "directory/browse.html",
        {
            "items": rows.distinct(),
            "specialty_suggestions": suggestions,
            "specialist_ads": specialist_ads,
            "kind": kind,
            "divisions": Division.objects.all(),
            "districts": District.objects.select_related("division"),
            "locations": Upazila.objects.all(),
            "specialties": Specialty.objects.all(),
            "departments": Department.objects.prefetch_related("specialties"),
            "categories": [c[0] for c in HOSPITAL_CATEGORIES],
        },
    )


def featured_hospitals(rows):
    image_priority = Case(When(slug__in=tuple(HOSPITAL_PHOTOS), then=0), default=1)
    return rows.order_by("-verified", image_priority, "name", "pk")[:3]


def hospital_directory(request):
    params = request.GET
    rows = Hospital.objects.select_related("location__district").prefetch_related("departments").order_by("name", "pk")
    featured = featured_hospitals(rows)
    name_fields = ("name", "name_bn")
    query = params.get("q", "").strip()[:150]
    name = params.get("name", "").strip()[:150]
    if query:
        rows = rows.filter(text_match(
            (*name_fields, "address", "location__name", "location__name_bn",
             "location__district__name", "location__district__name_bn"),
            query,
        ))
    if name:
        rows = rows.filter(text_match(name_fields, name))

    related_filters = {
        "location": "location_id",
        "district": "location__district_id",
        "division": "location__district__division_id",
        "specialty": "departments__id",
    }
    for key, field in related_filters.items():
        value = params.get(key)
        if value:
            rows = (
                rows.filter(**{field: value})
                if value.isascii() and value.isdigit() and len(value) < 10
                else rows.none()
            )
    if params.get("kind"):
        rows = rows.filter(kind=params["kind"])
    rows = rows.distinct()

    has_filters = bool(query or name or params.get("kind") or any(params.get(key) for key in related_filters))
    tab = params.get("tab")
    wants_featured = tab == "featured" or (
        tab != "all" and not (has_filters or params.get("page") or params.get("all") == "1")
    )
    paginator = Paginator(rows, 12)
    has_hospitals = bool(paginator.count) or (has_filters and Hospital.objects.exists())
    has_featured = has_hospitals and featured.exists()
    show_featured = wants_featured and has_featured
    page = None
    if show_featured:
        items = list(featured)
        if has_filters:
            matching_ids = set(rows.filter(pk__in=[item.pk for item in items]).values_list("pk", flat=True))
            items = [item for item in items if item.pk in matching_ids]
    else:
        page = paginator.get_page(params.get("page"))
        items = page

    # Count public affiliations once per doctor, including active chambers as on the profile.
    items = list(items)
    if items:
        counts = Doctor.public().aggregate(**{
            f"h{item.pk}": Count("pk", distinct=True, filter=(
                Q(hospital=item) | Q(chambers__hospital=item, chambers__active=True)
            )) for item in items
        })
        for item in items:
            item.doctor_count = counts[f"h{item.pk}"]

    template = "directory/hospital_results.html" if request.headers.get("X-Hospital-Results") == "1" else "directory/hospital_directory.html"
    response = render(request, template, {
        "cards": [(hospital, HOSPITAL_PHOTOS.get(hospital.slug)) for hospital in items],
        "page": page,
        "show_featured": show_featured,
        "has_featured": has_featured,
        "has_hospitals": has_hospitals,
        "match_count": paginator.count,
        "has_filters": has_filters,
        "divisions": Division.objects.all(),
        "districts": District.objects.all(),
        "locations": Upazila.objects.all(),
        "specialties": Specialty.objects.all(),
        "categories": [value for value, _ in HOSPITAL_CATEGORIES],
    })
    patch_vary_headers(response, ["X-Hospital-Results"])
    return response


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

    def __init__(self, *args, language="en", **kwargs):
        super().__init__(*args, **kwargs)
        self.bn = language == "bn"
        self.fields["new_photo"].widget.attrs["accept"] = "image/jpeg,image/png,image/webp"
        if self.bn:
            from publishing.templatetags.appointment_copy import appointment_label
            labels = {
                "name": "নাম (ইংরেজি)", "name_bn": "নাম (বাংলা)", "specialty": "বিশেষজ্ঞতা",
                "hospital": "হাসপাতাল", "location": "এলাকা", "designation": "পদবি",
                "degrees": "ডিগ্রি", "qualifications": "যোগ্যতা", "career": "কর্মজীবন",
                "experience": "অভিজ্ঞতা (বছর)", "gender": "লিঙ্গ", "languages": "ভাষা",
                "about": "পরিচিতি", "tags": "ট্যাগ", "services": "সেবা",
                "consultation_types": "পরামর্শের ধরন", "website": "ওয়েবসাইট",
                "phone": "ফোন", "whatsapp": "হোয়াটসঅ্যাপ", "sub_specialty": "উপবিশেষজ্ঞতা",
                "min_fee": "সর্বনিম্ন ফি", "max_fee": "সর্বোচ্চ ফি", "new_photo": "নতুন ছবি",
            }
            for key, field in self.fields.items():
                field.label = labels.get(key, field.label)
                if isinstance(field, forms.ModelChoiceField):
                    field.label_from_instance = lambda obj: getattr(obj, "name_bn", "") or str(obj)
            self.fields["consultation_types"].choices = [(t, appointment_label(t, language)) for t in TYPES]

    def clean_new_photo(self):
        from .profile_forms import prepare_portrait
        photo = self.cleaned_data.get("new_photo")
        return prepare_portrait(photo, lambda en, bn: bn if self.bn else en) if photo else None

    def clean(self):
        data = super().clean()
        low, high = data.get("min_fee"), data.get("max_fee")
        if low is not None and high is not None and high < low:
            self.add_error("max_fee", "সর্বোচ্চ ফি সর্বনিম্ন ফির চেয়ে কম হতে পারবে না।" if self.bn else "Maximum fee must cover the minimum fee.")
        return data


@login_required
@transaction.atomic
def edit(request):
    from publishing.i18n import get_lang
    from django.utils.translation import override
    lang = get_lang(request)
    doctor = get_object_or_404(Doctor.public().select_for_update(of=("self",)), owner=request.user)
    with override(lang):
        return edit_profile(request, doctor, lang)


def edit_profile(request, doctor, lang):
    form = EditForm(request.POST or None, request.FILES or None, instance=doctor, language=lang)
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
        messages.success(request, "পর্যালোচনার জন্য পরিবর্তন জমা হয়েছে।" if lang == "bn" else "Changes submitted for review.")
        return redirect("dashboard")
    groups = [
        ("ব্যক্তিগত তথ্য", "Personal information", "new_photo name name_bn gender languages about phone whatsapp website"),
        ("পেশাগত তথ্য", "Professional information", "specialty sub_specialty designation degrees qualifications career experience"),
        ("চিকিৎসাসেবা", "Practice", "hospital location services tags consultation_types min_fee max_fee"),
    ]
    return render(request, "doctor/edit.html", {
        "form": form,
        "groups": [(bn if lang == "bn" else en, [form[k] for k in keys.split()]) for bn, en, keys in groups],
        "in_review": ProfileChange.objects.filter(doctor=doctor).exists(),
    })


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
