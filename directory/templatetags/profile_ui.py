from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def label(context, bengali, english):
    return english if context.get("lang") == "en" else bengali


@register.filter
def localized_name(value, lang):
    if value is None:
        return ""
    if lang == "bn":
        return value.name_bn or value.name
    return value.name or value.name_bn


@register.filter
def digits(value, lang):
    if value is None:
        return ""
    text = str(value)
    return text.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else text


@register.filter
def consult_types(types, lang):
    names = {"In-Clinic Visit": "চেম্বারে", "Telehealth": "টেলিহেলথ", "Online Video": "ভিডিও কল"}
    return ", ".join(names.get(item, item) if lang == "bn" else item for item in types or [])


@register.filter
def day_name(value, lang):
    days = ("সোমবার", "মঙ্গলবার", "বুধবার", "বৃহস্পতিবার", "শুক্রবার", "শনিবার", "রবিবার") if lang == "bn" else (
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
    )
    return days[value] if isinstance(value, int) and 0 <= value < 7 else ""
