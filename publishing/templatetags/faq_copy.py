from django import template
from django.db.models import Q

register = template.Library()

# Match the original seed text exactly so editorial changes always take precedence.
TRANSLATIONS = {
    "এলাকা অনুযায়ী ডাক্তার কীভাবে খুঁজব?": ("How do I find a doctor near me?", "এলাকা অনুযায়ী ডাক্তার কীভাবে খুঁজব?"),
    "ডাক্তার ডিরেক্টরিতে বিভাগ, জেলা ও উপজেলা বেছে নিন। প্রয়োজনে বিশেষজ্ঞতা বা হাসপাতাল নির্বাচন করে Apply চাপুন।": (
        "Open Find Doctors and select your district. Narrow the results by specialty or hospital, then check the chamber address on the doctor’s profile.",
        "ডাক্তার খুঁজুন পেজে আপনার জেলা বেছে নিন। প্রয়োজনে বিশেষজ্ঞতা বা হাসপাতাল নির্বাচন করুন। এরপর ডাক্তারের প্রোফাইলে চেম্বারের ঠিকানা দেখুন।",
    ),
    "অ্যাপয়েন্টমেন্ট নিশ্চিত হয়েছে কি না কীভাবে জানব?": ("How do I know if my appointment is confirmed?", "অ্যাপয়েন্টমেন্ট নিশ্চিত হয়েছে কি না কীভাবে জানব?"),
    "অনুরোধ পাঠানোর পরে ড্যাশবোর্ডে Pending দেখাবে। চেম্বার অনুরোধটি গ্রহণ করলে সেখানে Confirmed দেখাবে।": (
        "Open your dashboard and check the appointment status. Pending means the chamber is reviewing your request. Confirmed means it has been accepted.",
        "ড্যাশবোর্ডে অ্যাপয়েন্টমেন্টের অবস্থা দেখুন। ‘অপেক্ষমাণ’ থাকলে চেম্বার এখনও আপনার অনুরোধ গ্রহণ করেনি। ‘নিশ্চিত’ দেখালে অনুরোধটি গ্রহণ করা হয়েছে।",
    ),
    "নিজের প্রোফাইল কীভাবে সংশোধন করব?": ("How can I update my doctor profile?", "নিজের প্রোফাইল কীভাবে সংশোধন করব?"),
    "আপনার অ্যাকাউন্টে সাইন ইন করে ড্যাশবোর্ড থেকে Edit profile নির্বাচন করুন। সংশোধন পাঠানোর পর পর্যালোচনা শেষ হলে তা প্রকাশিত হবে।": (
        "Sign in and choose Edit profile on your dashboard. Changes to your bio, languages and services appear immediately on a published profile. Other edits need approval.",
        "লগইন করে ড্যাশবোর্ড থেকে প্রোফাইল সম্পাদনা করুন। প্রকাশিত প্রোফাইলের পরিচিতি, ভাষা ও সেবার তথ্য সঙ্গে সঙ্গে বদলাবে। অন্য পরিবর্তনের জন্য অনুমোদন লাগবে।",
    ),
}


@register.filter
def faq_text(value, lang):
    return TRANSLATIONS.get(value, (value, value))[lang == "bn"]


def translated_matches(query):
    matches = [source for source, variants in TRANSLATIONS.items()
               if any(query.casefold() in text.casefold() for text in variants)]
    return Q(name__in=matches) | Q(name_bn__in=matches) | Q(body__in=matches)
