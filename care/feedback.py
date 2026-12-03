from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from publishing.i18n import get_lang
from .feedback_questions import SURVEY_QUESTIONS
from .forms import ReviewForm
from .models import Appointment, FacilityReview, HelpfulVote, Review, VisitSurvey


class FacilityReviewForm(forms.ModelForm):
    class Meta:
        model = FacilityReview
        fields = ["rating", "body"]


class SurveyForm(forms.Form):
    def __init__(self, *args, lang, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [("", "—"), ("yes", "হ্যাঁ" if lang == "bn" else "Yes"),
                   ("no", "না" if lang == "bn" else "No"), ("na", "প্রযোজ্য নয়" if lang == "bn" else "Not applicable")]
        for key, names in SURVEY_QUESTIONS.items():
            self.fields[key] = forms.ChoiceField(label=names[lang == "en"], choices=choices, required=False)
        self.fields["wait_minutes"] = forms.IntegerField(min_value=0, max_value=1440, required=False,
            label="চেম্বারে অপেক্ষার সময় (মিনিট)" if lang == "bn" else "Minutes spent waiting at the chamber")
        self.lang = lang

    def clean(self):
        data = super().clean()
        if data.get("wait_minutes") is None and not any(data.get(key) for key in SURVEY_QUESTIONS):
            raise forms.ValidationError("অন্তত একটি উত্তর দিন।" if self.lang == "bn" else "Enter at least one answer.")
        return data


def survey_results(doctor, lang):
    surveys = VisitSurvey.objects.filter(appointment__chamber__doctor=doctor, appointment__status="completed")
    # Publish a metric only after five people have answered that specific question.
    aggregates = {"wait_count": Count("wait_minutes"), "wait_avg": Avg("wait_minutes")}
    for key in SURVEY_QUESTIONS:
        aggregates[key + "_positive"] = Count("pk", filter=Q(**{f"answers__{key}": "yes"}))
        aggregates[key + "_valid"] = Count("pk", filter=Q(**{f"answers__{key}__in": ["yes", "no"]}))
    values = surveys.aggregate(**aggregates)
    rows = []
    for key, names in SURVEY_QUESTIONS.items():
        total = values[key + "_valid"]
        if total >= 5:
            rows.append((names[lang == "en"], round(100 * values[key + "_positive"] / total), total))
    wait = round(values["wait_avg"]) if values["wait_count"] >= 5 else None
    return {"rows": rows, "wait": wait, "wait_count": values["wait_count"]}


@never_cache
@require_http_methods(["GET", "POST"])
@transaction.atomic
def visit_feedback(request, reference=None, pk=None):
    visits = Appointment.objects.select_related("chamber__doctor").filter(status="completed")
    if request.method == "POST":
        visits = visits.select_for_update(of=("self",))
    if reference is not None:
        visit = get_object_or_404(visits, reference=reference)
    else:
        if not request.user.is_authenticated:
            raise PermissionDenied
        visit = get_object_or_404(visits, pk=pk, patient=request.user)
    if visit.patient_id and request.user.pk != visit.patient_id:
        raise PermissionDenied
    doctor = visit.chamber.doctor
    if request.user.is_authenticated and request.user.pk == doctor.owner_id:
        raise PermissionDenied
    lang = get_lang(request)
    action = request.POST.get("action")
    review_form = survey_form = None
    if not Review.objects.filter(appointment=visit).exists():
        review_form = ReviewForm(request.POST if action == "review" else None, lang=lang)
        if review_form.is_valid():
            Review.objects.get_or_create(appointment=visit, defaults={
                **review_form.cleaned_data, "doctor": doctor, "patient_id": visit.patient_id,
            })
            return redirect(request.path)
    if not VisitSurvey.objects.filter(appointment=visit).exists():
        survey_form = SurveyForm(request.POST if action == "survey" else None, lang=lang)
        if survey_form.is_valid():
            values = survey_form.cleaned_data
            VisitSurvey.objects.get_or_create(appointment=visit, defaults={
                "answers": {key: values[key] for key in SURVEY_QUESTIONS if values.get(key)},
                "wait_minutes": values.get("wait_minutes"),
            })
            return redirect(request.path)
    facility_form = None
    if visit.chamber.hospital_id and not FacilityReview.objects.filter(appointment=visit).exists():
        facility_form = FacilityReviewForm(request.POST if action == "facility" else None)
        if lang == "bn":
            facility_form.fields["rating"].label = "প্রতিষ্ঠানের রেটিং (১–৫)"
            facility_form.fields["body"].label = "প্রতিষ্ঠানে সেবার অভিজ্ঞতা"
        if facility_form.is_valid():
            FacilityReview.objects.get_or_create(appointment=visit, defaults={
                **facility_form.cleaned_data, "hospital_id":visit.chamber.hospital_id,
            })
            return redirect(request.path)
    response = render(request, "care/feedback.html", {"doctor": doctor, "survey_form": survey_form,
                      "review_form": review_form, "facility_form":facility_form, "hospital":visit.chamber.hospital})
    response["Referrer-Policy"] = "no-referrer"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@login_required
@require_POST
def helpful(request, pk):
    review = get_object_or_404(Review.objects.select_related("doctor"), pk=pk, approved=True,
                               doctor__status="approved", doctor__active=True)
    if request.user.pk in (review.patient_id, review.doctor.owner_id):
        raise PermissionDenied
    HelpfulVote.objects.get_or_create(review=review, user=request.user)
    return redirect(review.doctor.get_absolute_url() + "#reviews")


@login_required
@require_POST
def doctor_response(request, pk):
    from publishing.models import Setting
    if not Setting.objects.filter(key="doctor_review_responses", value="1").exists():
        raise PermissionDenied
    review = get_object_or_404(Review, pk=pk, doctor__owner=request.user, approved=True)
    body = request.POST.get("body","").strip()
    if not body or len(body) > 1200:
        from django.http import HttpResponseBadRequest
        return HttpResponseBadRequest("Enter a response of up to 1200 characters.")
    Review.objects.filter(pk=review.pk).update(doctor_response=body, response_approved=False)
    return redirect(review.doctor.get_absolute_url()+"#reviews")
