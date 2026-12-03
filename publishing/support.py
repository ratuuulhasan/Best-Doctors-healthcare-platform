from django import forms
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from directory.forms import phone_validator
from publishing.i18n import get_lang
from .models import Contact

SERVICES = [
    ("surgery", "সার্জারি সাপোর্ট", "Surgery support"),
    ("emergency", "ইমার্জেন্সি সাপোর্ট", "Emergency support"),
    ("cardiac", "কার্ডিয়াক সাপোর্ট", "Cardiac support"),
]
DESCRIPTIONS = {
    "surgery": ("সার্জনের চেম্বার, হাসপাতাল ও যোগাযোগের তথ্য পেতে অনুরোধ করুন।", "Request help finding a surgeon’s chamber, hospital or contact details."),
    "emergency": ("হাসপাতালের যোগাযোগের তথ্য পেতে সহায়তা নিন। এই ফর্মে জরুরি চিকিৎসা বা অ্যাম্বুলেন্স পাঠানো হয় না।", "Request hospital contact information. This form cannot dispatch an ambulance or emergency care."),
    "cardiac": ("হৃদরোগ বিশেষজ্ঞের চেম্বার ও কার্ডিয়াক সেবার প্রতিষ্ঠানের তথ্য জানতে যোগাযোগ করুন।", "Get assistance locating cardiology chambers and cardiac facilities."),
}


class SupportForm(forms.Form):
    name = forms.CharField(max_length=150)
    phone = forms.CharField(max_length=32, validators=[phone_validator])
    email = forms.EmailField(required=False)
    message = forms.CharField(max_length=1000, widget=forms.Textarea(attrs={"rows": 3}))


@require_http_methods(["GET", "POST"])
def service(request, code):
    titles = {key: (bn, en) for key, bn, en in SERVICES}
    if code not in titles:
        raise Http404
    english = get_lang(request) == "en"
    form = SupportForm(request.POST if request.method == "POST" else None)
    for key, bn in (("name", "নাম"), ("phone", "মোবাইল নম্বর"), ("email", "ইমেইল (ঐচ্ছিক)"), ("message", "কী ধরনের সমন্বয় প্রয়োজন?")):
        if not english:
            form.fields[key].label = bn
    if form.is_valid():
        Contact.objects.create(subject=titles[code][1], **form.cleaned_data)
        messages.success(request, "Request received." if english else "আপনার সহায়তার অনুরোধ পাওয়া গেছে।")
        return redirect("support-service", code)
    from directory.models import FacilityDetail
    facilities = FacilityDetail.objects.filter(kind="service", support_service=code).select_related("hospital")
    return render(request, "publishing/support.html", {"title": titles[code][english],
                  "description": DESCRIPTIONS[code][english], "form": form, "code": code, "facilities":facilities})
