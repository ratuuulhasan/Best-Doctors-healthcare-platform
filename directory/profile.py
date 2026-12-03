from collections import defaultdict

from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q, Exists, OuterRef
from django.shortcuts import render

from care.availability import next_openings
from care.feedback import survey_results
from care.feedback_questions import REVIEW_TOPICS
from care.models import HelpfulVote
from billing.permissions import doctor_rights
from publishing.i18n import get_lang
from .models import Doctor


def profile_sections(request, doctor, chambers, reviews, rights):
    lang = get_lang(request)
    entries = doctor.profile_entries.filter(published=True).select_related("chamber")
    if "enhanced_profile" not in rights:
        entries = entries.exclude(kind__in=["video", "procedure"])
    sections = defaultdict(list)
    for entry in entries:
        sections[entry.kind].append(entry)

    metrics = reviews.aggregate(total=Count("pk"), rating=Avg("rating"))
    counts = dict(reviews.order_by().values_list("rating").annotate(Count("pk")))
    query = request.GET.get("review_q", "").strip()[:120]
    selected_rating = request.GET.get("stars", "")
    if selected_rating in ("1", "2", "3", "4", "5"):
        reviews = reviews.filter(rating=int(selected_rating))
    if query:
        reviews = reviews.filter(body__icontains=query)
    topic = request.GET.get("topic")
    if topic in REVIEW_TOPICS:
        reviews = reviews.filter(**{f"feedback__{topic}__in": ["positive", "improve"]})
    reviews = reviews.annotate(helpful_count=Count("helpful_votes", distinct=True))
    if request.user.is_authenticated:
        reviews = reviews.annotate(voted=Exists(HelpfulVote.objects.filter(review_id=OuterRef("pk"), user=request.user)))
    order = request.GET.get("review_order", "")
    sorts = {"highest": ("-rating", "-pk"), "lowest": ("rating", "-pk"), "oldest": ("pk",), "helpful": ("-helpful_count", "-pk")}
    reviews = reviews.order_by(*sorts.get(order, ("-pk",)))
    page = Paginator(reviews, 5).get_page(request.GET.get("review_page"))
    answers = {"positive": ("ভালো", "Did well"), "improve": ("উন্নতি প্রয়োজন", "Needs improvement"), "na": ("প্রযোজ্য নয়", "Not applicable")}
    for review in page:
        review.topics = [(names[lang == "en"], answers[review.feedback[key]][lang == "en"])
                         for key, names in REVIEW_TOPICS.items() if review.feedback.get(key) in answers]
    return {
        "sections": dict(sections),
        "review_total": metrics["total"],
        "profile_rating": metrics["rating"],
        "review_page": page,
        "review_topics": [(key, names[lang == "en"]) for key, names in REVIEW_TOPICS.items()],
        "survey_summary": survey_results(doctor, lang),
        "star_counts": [(star, counts.get(star, 0)) for star in range(5, 0, -1)],
        "listed_hours": any(chamber.schedules.all() for chamber in chambers),
        "currently_open": any(chamber.open_now for chamber in chambers),
    }


def compare(request):
    selections = [
        int(value) for value in request.GET.getlist("id")[:3]
        if value.isascii() and value.isdigit() and len(value) <= 10
    ]
    doctors = Doctor.public().filter(pk__in=selections).annotate(
        rating=Avg("reviews__rating", filter=Q(reviews__approved=True)),
        review_count=Count("reviews", filter=Q(reviews__approved=True)),
    ).prefetch_related("leave_dates", "chambers__schedules", "chambers__closures")
    doctors = sorted(doctors, key=lambda doctor: selections.index(doctor.pk))
    from .analytics import track
    for doctor in doctors:
        if request.method == "GET":
            track("compare", doctor.pk)
        doctor.locations = [chamber for chamber in doctor.chambers.all() if chamber.active]
        doctor.first_slot = None
        if "availability" in doctor_rights(doctor):
            doctor.first_slot = min(next_openings(doctor, doctor.locations).values(), default=None)
    return render(request, "directory/compare.html", {"doctors": doctors})
