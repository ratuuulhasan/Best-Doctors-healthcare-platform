from collections import Counter, defaultdict

from publishing.models import Article

from .conditions import SPECIALIST_ALIASES
from .models import Chamber, Disease, District, Division, Doctor, Specialty, Symptom
from .search import search


# Display labels and stable catalogue slugs only. Specialty assignments come from the directory.
HERO_TERMS = (
    ("headache", "Headache", "মাথাব্যথা"), ("fever", "Fever", "জ্বর"),
    ("cough", "Cough", "কাশি"), ("chest-pain", "Chest Pain", "বুকে ব্যথা"),
    ("stomach-pain", "Stomach Pain", "পেট ব্যথা"), ("back-pain", "Back Pain", "কোমর ব্যথা"),
    ("diabetes", "Diabetes", "ডায়াবেটিস"), ("eye-problems", "Eye Problem", "চোখের সমস্যা"),
    ("tooth-pain", "Tooth Pain", "দাঁত ব্যথা"), ("skin-problems", "Skin Problem", "চর্মরোগ"),
    ("joint-pain", "Joint Pain", "জয়েন্টে ব্যথা"), ("heart-problems", "Heart Problem", "হৃদরোগ"),
    ("ear-pain", "Ear Pain", "কানে ব্যথা"), ("cold", "Cold", "সর্দি"),
)


def hero_search_options():
    slugs = [slug for slug, _, _ in HERO_TERMS]
    ids = defaultdict(set)
    urgent = set()
    symptoms = Symptom.objects.filter(slug__in=slugs)
    diseases = Disease.objects.filter(slug__in=slugs + [s + "-condition" for s in slugs])
    for rows in (
        symptoms.values_list("slug", "specialties", "urgent"),
        symptoms.values_list("slug", "disease__specialties", "urgent"),
        diseases.values_list("slug", "specialties", "urgent"),
    ):
        for slug, specialty_id, flagged in rows.order_by():
            slug = slug.removesuffix("-condition")
            if specialty_id:
                ids[slug].add(specialty_id)
            if flagged:
                urgent.add(slug)
    aliases = dict(Specialty.objects.filter(slug__in=SPECIALIST_ALIASES.values()).values_list("slug", "pk"))
    options = []
    for slug, en, bn in HERO_TERMS:
        for label in (en.casefold(), bn):
            alias = SPECIALIST_ALIASES.get(label)
            if alias in aliases:
                ids[slug].add(aliases[alias])
        options.append({"en": en, "bn": bn, "ids": ids[slug], "urgent": slug in urgent})
    return options


def homepage_directory():
    public = Doctor.public().order_by()
    specialties = Specialty.objects.only("name", "name_bn", "slug").in_bulk()
    districts = District.objects.only("name", "name_bn", "division_id").in_bulk()
    divisions = Division.objects.only("name", "name_bn").in_bulk()
    specialties_by_doctor = defaultdict(set)
    districts_by_doctor = defaultdict(set)

    # Match directory search across the doctor's address, hospital, and active chambers.
    rows = public.values_list("pk", "specialty_id", "location__district_id",
                              "hospital__location__district_id")
    for pk, specialty, district, hospital_district in rows.iterator():
        specialties_by_doctor[pk].add(specialty)
        districts_by_doctor[pk].update((district, hospital_district))
    extra = Doctor.additional_specialties.through.objects.filter(doctor__in=public)
    for pk, specialty in extra.values_list("doctor_id", "specialty_id").iterator():
        specialties_by_doctor[pk].add(specialty)
    chambers = Chamber.objects.filter(active=True, doctor__in=public)
    for pk, district, hospital_district in chambers.values_list(
        "doctor_id", "location__district_id", "hospital__location__district_id"
    ).iterator():
        districts_by_doctor[pk].update((district, hospital_district))

    specialty_counts, district_counts, division_counts, pairs = Counter(), Counter(), Counter(), Counter()
    for pk, specialty_ids in specialties_by_doctor.items():
        places = districts_by_doctor[pk] - {None}
        specialty_counts.update(specialty_ids)
        district_counts.update(places)
        division_counts.update({districts[d].division_id for d in places if d in districts})
        pairs.update((s, d) for s in specialty_ids for d in places if s in specialties and d in districts)

    def ranked(items, counts):
        return sorted(((item, counts[item.pk]) for item in items.values()),
                      key=lambda row: (-row[1], row[0].name, row[0].pk))

    combos = sorted(pairs, key=lambda pair: (-pairs[pair], districts[pair[1]].name,
                                             specialties[pair[0]].name, pair))[:18]
    return {
        "home_specialties": ranked(specialties, specialty_counts)[:12],
        "home_doctors": search({}).order_by("-review_count", "-score", "-experience", "pk")[:6],
        "doctor_total": len(specialties_by_doctor),
        "home_divisions": ranked(divisions, division_counts)[:8],
        "home_districts": ranked(districts, district_counts),
        "home_pairs": [(specialties[s], districts[d], pairs[s, d]) for s, d in combos],
        "home_faqs": Article.objects.filter(kind="faq", published=True).exclude(body="").only(
            "name", "name_bn", "body"
        ).order_by("pk")[:6],
    }
