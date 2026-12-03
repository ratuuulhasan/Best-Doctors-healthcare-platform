import json

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from directory.forms import DAYS
from directory.models import Doctor, Hospital

register = template.Library()


SPECIALTY_ICONS = {
    "heart": ("cardio", "heart", "হৃদ", "হার্ট"),
    "brain-surgery": ("neurosurg", "neuro surg", "নিউরোসার্জ", "নিউরো সার্জ"),
    "brain": ("neuro", "নিউরো", "স্নায়ু"),
    "breast": ("breast", "ব্রেস্ট", "স্তন"),
    "maternal": ("gynec", "gynae", "obste", "গাইনি", "প্রসূতি", "স্ত্রীরোগ"),
    "stomach": ("gastro", "গ্যাস্ট্র", "পরিপাক"),
    "bone": ("orthop", "অর্থোপ", "হাড়"),
    "kidney": ("nephr", "kidney", "কিডনি", "নেফ্র"),
    "bladder": ("urolog", "ইউরোল", "মূত্র"),
    "child": ("pediatr", "paediatr", "child", "শিশু"),
    "skin": ("dermat", "skin", "চর্ম", "ত্বক"),
    "ear": ("ear", "otolaryng", "নাক", "কান", "ইএনটি"),
    "eye": ("ophthalm", "eye", "চক্ষু", "চোখ"),
    "tooth": ("dental", "dentist", "oral", "ডেন্টাল", "দন্ত"),
    "hormone": ("endocr", "diabet", "hormon", "ডায়াবেট", "হরমোন"),
    "mind": ("psych", "mental", "মানসিক", "মনোরোগ"),
    "surgery": ("surg", "সার্জ", "শল্য"),
    "medicine": ("medicine", "মেডিসিন"),
}


@register.filter
def specialty_icon(specialty):
    label = f"{specialty.name} {specialty.name_bn} {specialty.slug}".lower().replace("-", " ")
    if "ent" in label.split():
        return "ear"
    return next(
        (icon for icon, terms in SPECIALTY_ICONS.items() if any(term in label for term in terms)),
        "general",
    )


@register.filter
def bn_digits(value):
    return str(value).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


@register.simple_tag(takes_context=True)
def selected_filter(context, name):
    return context["request"].GET.get(name, "")


@register.filter
def weekday(value):
    return DAYS[value] if isinstance(value, int) and 0 <= value < 7 else ""


@register.filter
def split(value, sep=","):
    if not value:
        return []
    return [item for item in str(value).split(sep) if item.strip()]


@register.filter
def strip(value):
    return str(value).strip() if value is not None else ""


@register.simple_tag(takes_context=True)
def structured_data(context, obj):
    if isinstance(obj, Doctor):
        data = {
            "@type": "Physician",
            "name": str(obj),
            "medicalSpecialty": str(obj.specialty),
        }
    elif isinstance(obj, Hospital):
        data = {"@type": "Hospital", "name": str(obj), "address": obj.address}
    else:
        return ""
    data["@context"] = "https://schema.org"
    request = context["request"]
    data["url"] = request.build_absolute_uri(request.path)
    payload = (
        json.dumps(data, ensure_ascii=True)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    return format_html(
        '<script type="application/ld+json">{}</script>', mark_safe(payload)
    )
