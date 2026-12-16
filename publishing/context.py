from urllib.parse import urlsplit

from .i18n import TRANSLATIONS, get_lang
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from .models import NavigationLink, Setting, WebsiteNotice, Article

MENU_LABELS_BN = {
    "Home": "হোম", "Doctors": "ডাক্তার", "Hospitals": "হাসপাতাল",
    "Specialists": "বিশেষজ্ঞ", "Specialties": "বিশেষজ্ঞতা", "Diseases": "রোগ",
    "Services": "সেবা", "Contact": "যোগাযোগ", "Contact Us": "যোগাযোগ",
    "About": "পরিচিতি", "Blog": "ব্লগ", "FAQ": "সাধারণ জিজ্ঞাসা",
    "Plans": "প্ল্যান", "Patient Membership": "রোগীর সদস্যতা",
}


def public_menu_links(items, lang):
    blocked_paths = {
        "/accounts/login",
        "/accounts/login/patient",
        "/accounts/register/patient",
        "/accounts/signup",
    }
    blocked_labels = {
        "patient login", "patient sign in", "patient registration",
        "register as patient", "রোগী লগইন", "রোগী নিবন্ধন",
    }
    doctor_registration_paths = {
        "/doctor-registration",
        "/accounts/join/doctor",
        "/accounts/register/doctor",
    }
    return [
        {
            "path": item.path,
            "label": MENU_LABELS_BN.get(item.label, item.label) if lang == "bn" else item.label,
        }
        for item in items
        if item.path.rstrip("/").casefold() not in blocked_paths
        and item.label.strip().casefold() not in blocked_labels
        and urlsplit(item.path).path.rstrip("/") not in doctor_registration_paths
    ]


def site(request):
    from billing.patients import active_subscription, features

    from config.doctor_workspace import doctor_menu
    lang = get_lang(request)
    menus = {"header": [], "footer": []}
    for item in NavigationLink.objects.filter(active=True):
        menus[item.placement].append(item)
    user = getattr(request, "user", None)
    active_membership = active_subscription(user) if user and user.is_authenticated else None
    patient_rights = features(user) if user and user.is_authenticated else set()
    patient_tier = (
        "premium"
        if (user and user.is_authenticated and user.role == "patient" and active_membership)
        else "free"
    )
    settings = dict(Setting.objects.values_list("key", "value"))
    return {
        "site_settings": settings,
        "notices": WebsiteNotice.objects.filter(WebsiteNotice.states()["Active"]),
        "footer_socials": social_links(settings),
        "footer_pages": footer_pages(lang, menus["footer"]),
        "menus": menus,
        "header_menus": public_menu_links(
            [item for item in menus["header"] if item.path not in {"/", "/doctors/", "/hospitals/", "/specialties/", "/services/", "/blog/", "/contact/"}],
            lang,
        ),
        "lang": lang,
        "dm": doctor_menu(request) if user else None,
        "ui": TRANSLATIONS[lang],
        "active_membership": active_membership,
        "patient_rights": patient_rights,
        "patient_tier": patient_tier,
    }


def social_links(settings):
    for key, name in (("facebook", "Facebook"), ("instagram", "Instagram"), ("linkedin", "LinkedIn"),
                      ("youtube", "YouTube")):
        url = settings.get(f"social_{key}", "").strip()
        if not url:
            continue
        try:
            URLValidator(schemes=["https"])(url)
        except ValidationError:
            continue
        if urlsplit(url).username is None:
            yield key, name, url


def footer_pages(lang, menu):
    labels = {
        "help-center": ("Help Center", "সহায়তা কেন্দ্র"),
        "feedback": ("Feedback", "মতামত"),
        "privacy-policy": ("Privacy Policy", "গোপনীয়তা নীতি"),
        "terms-of-service": ("Terms of Service", "ব্যবহারের শর্তাবলি"),
    }
    aliases = {"privacy": "privacy-policy", "terms": "terms-of-service", "help": "help-center"}
    paths = {item.path for item in menu}
    pages = Article.objects.filter(published=True, kind="pages").values_list("slug", "name", "name_bn")
    seen = set()
    for slug, name, name_bn in pages.order_by("slug"):
        key = aliases.get(slug, slug)
        path = f"/pages/{slug}/"
        if key in labels:
            label = labels[key][lang == "bn"]
        elif path in paths:
            label = name_bn if lang == "bn" else name
        else:
            continue
        if label and label not in seen:
            seen.add(label)
            yield path, label
