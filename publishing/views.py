from django import forms
from django.conf import settings
from django.contrib import messages
from django.core import signing
from django.core.mail import send_mail, mail_admins
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from .models import Article, Contact, Subscriber
from directory.models import Doctor
from directory.search import listing_cards


class ContactForm(forms.ModelForm):
    company_url = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = Contact
        fields = ["name", "email", "phone", "subject", "message"]

    def clean_company_url(self):
        if self.cleaned_data.get("company_url"):
            raise forms.ValidationError("Submission rejected.")


def set_language(request, code):
    lang = code if code in ("en", "bn") else "bn"
    request.session["lang"] = lang
    if request.user.is_authenticated:
        from care.models import NotificationPreference
        NotificationPreference.objects.update_or_create(user=request.user, defaults={"language": lang})
    next_url = request.GET.get("next") or request.META.get("HTTP_REFERER") or "/"
    if not next_url.startswith("/") or not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        next_url = "/"
    response = redirect(next_url)
    response.set_cookie("bd_lang", lang, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return response


def contact(request):
    from .models import Setting

    from .i18n import get_lang

    bn = get_lang(request) == "bn"
    form = ContactForm(request.POST if request.method == "POST" else None, label_suffix="")
    fields = {
        "name": ("Your name", "আপনার নাম", {"autocomplete": "name"}),
        "email": ("Email", "ইমেইল", {"autocomplete": "email"}),
        "phone": ("Phone (optional)", "ফোন (ঐচ্ছিক)", {"autocomplete": "tel"}),
        "subject": ("Subject", "বিষয়", {"list": "contact-topics",
                    "placeholder": "বিষয় বেছে নিন বা লিখুন" if bn else "Choose or type a topic"}),
        "message": ("Message", "বার্তা", {"rows": 4, "aria-describedby": "privacy-hint",
                    "placeholder": "কী সাহায্য দরকার লিখুন" if bn else "Tell us what you need help with"}),
    }
    form.fields["phone"].widget.input_type = "tel"
    for key, (en_label, bn_label, attrs) in fields.items():
        field = form.fields[key]
        field.label = bn_label if bn else en_label
        field.widget.attrs.update(attrs)
        if bn:
            field.error_messages.update(required="এই ঘরটি পূরণ করুন।", invalid="সঠিক ইমেইল ঠিকানা লিখুন।")
    if form.is_valid():
        obj = form.save()
        mail_admins(
            "New website contact",
            f"Review contact message #{obj.pk} in administration.",
            fail_silently=True,
        )
        messages.success(request, "আপনার বার্তা পেয়েছি।" if bn else "Your message has been received.")
        return redirect("contact")
    keys = (
        "contact_person",
        "contact_phone",
        "contact_email",
        "contact_address",
        "contact_map_url",
    )
    info = {
        k: v.strip()
        for k, v in Setting.objects.filter(key__in=keys).values_list("key", "value")
        if v and v.strip()
    }
    return render(
        request,
        "publishing/contact.html",
        {"form": form, "contact_info": info},
    )


class NewsletterForm(forms.Form):
    email = forms.EmailField()


def newsletter(request):
    form = NewsletterForm(request.POST or None)
    if form.is_valid():
        sub, _ = Subscriber.objects.get_or_create(
            email=form.cleaned_data["email"].lower()
        )
        links = []
        for action in ("subscribe", "unsubscribe"):
            token = signing.dumps([sub.pk, action], salt="newsletter")
            links.append(
                action.title()
                + " "
                + settings.PUBLIC_ORIGIN
                + reverse("newsletter-action", args=[token])
            )
        send_mail(
            "Best Doctor newsletter preferences", "\n".join(links), None, [sub.email]
        )
        messages.success(request, "Check your email to manage your subscription.")
        return redirect("home")
    return render(request, "form.html", {"form": form, "heading": "Newsletter"})


def subscription_action(request, token):
    try:
        pk, action = signing.loads(token, salt="newsletter", max_age=60 * 60 * 24 * 30)
    except signing.BadSignature:
        return render(
            request, "message.html", {"heading": "This link has expired"}, status=400
        )
    sub = get_object_or_404(Subscriber, pk=pk)
    if request.method == "POST":
        sub.active = action == "subscribe"
        sub.save(update_fields=["active"])
        messages.success(request, "Newsletter preference saved.")
        return redirect("home")
    return render(request, "form.html", {"heading": action.title() + " · " + sub.email})


def content(request, kind, slug=None):
    qs = Article.objects.filter(published=True, kind=kind)
    if slug:
        alternatives = {
            "general-pediatrics": "pediatric-directory-guide",
            "insurances-accepted": "insurance-directory-guide",
        }
        if (
            kind == "pages"
            and slug in alternatives
            and not qs.filter(slug=slug).exists()
        ):
            slug = alternatives[slug]
        obj = get_object_or_404(qs, slug=slug)
        return render(
            request,
            "publishing/faq.html" if kind == "faq" else "publishing/content.html",
            {
                "item": obj,
                "kind": kind,
                "doctors": (
                    listing_cards(Doctor.public().filter(specialty_id=obj.specialty_id))[:6]
                    if obj.specialty_id
                    else []
                ),
                "related": qs.filter(category=obj.category).exclude(pk=obj.pk)[:3],
            },
        )
    if kind == "faq":
        from .templatetags.faq_copy import translated_matches
        query = request.GET.get("q", "").strip()
        if query:
            qs = qs.filter(Q(name__icontains=query) | Q(name_bn__icontains=query)
                           | Q(body__icontains=query) | Q(tags__icontains=query)
                           | Q(description__icontains=query) | translated_matches(query))
        return render(request, "publishing/faq.html", {
            "kind": kind, "query": query, "page": Paginator(qs, 12).get_page(request.GET.get("page")),
        })
    if request.GET.get("q"):
        q = request.GET["q"]
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(name_bn__icontains=q)
            | Q(tags__icontains=q)
            | Q(body__icontains=q)
        )
    # For services landing page, use the dedicated template
    if kind == "services" and not request.GET.get("q"):
        from .services import service_context
        from .i18n import get_lang
        return render(
            request,
            "publishing/services.html",
            {"kind": kind, **service_context(get_lang(request), qs[:12])},
        )
    return render(
        request,
        "publishing/content.html",
        {"kind": kind, "page": Paginator(qs, 12).get_page(request.GET.get("page"))},
    )
