import os
import re

from directory.models import Specialty
from .i18n import TRANSLATIONS


def service_context(language, articles):
    def t(en, bn):
        return bn if language == "bn" else en

    ui = TRANSLATIONS[language]
    guides = []
    for article in articles:
        title = article.name_bn if language == "bn" else article.name
        if not title or (language == "en" and re.search(r"[\u0980-\u09ff]", title)):
            title = {"clinic-visit": ui["physical_consultation"],
                     "remote-consultation": ui["online_consultation"]}.get(article.slug)
        if title:
            guides.append((article, title))

    specialties = Specialty.objects.only("name", "name_bn", "slug").order_by("name")
    if specialties.filter(slug="general-medicine").exists():
        specialties = specialties.exclude(slug="medicine")
    channels = [("chat-dots", t("Text chat", "লিখিত বার্তা")),
                ("whatsapp", t("WhatsApp where enabled", "সুবিধা থাকলে হোয়াটসঅ্যাপ"))]
    if os.getenv("VIDEO_MEETING_BASE_URL", "").startswith("https://"):
        channels.append(("camera-video", t("Audio or video room", "অডিও বা ভিডিও কল")))
    return {
        "guides": guides,
        "specialties": specialties[:8],
        "channels": channels,
        "clinic_features": [
            ("person-vcard", t("Compare profiles by specialty and hospital.", "বিশেষজ্ঞতা ও হাসপাতাল অনুযায়ী প্রোফাইল দেখুন।")),
            ("calendar2-week", t("Choose a chamber, date and available time.", "চেম্বার, তারিখ ও খালি সময় বেছে নিন।")),
            ("wallet2", t("Review the fee and pay online or at the chamber.", "ফি দেখে অনলাইনে বা চেম্বারে পরিশোধ করুন।")),
            ("clock-history", t("Check confirmation and visit history in your account.", "অ্যাকাউন্টে বুকিং নিশ্চিতকরণ ও আগের ভিজিট দেখুন।")),
            ("arrow-counterclockwise", t("Check cancellation eligibility and refund status.", "বাতিলের সুযোগ ও টাকা ফেরতের অবস্থা দেখুন।")),
        ],
        "remote_features": [
            ("person-lock", t("Sign in and select a doctor offering remote care.", "লগইন করে অনলাইনে পরামর্শ দেন এমন ডাক্তার বেছে নিন।")),
            ("credit-card", t("For paid visits, complete online payment before joining.", "ফি প্রযোজ্য হলে যোগ দেওয়ার আগে অনলাইনে পরিশোধ করুন।")),
            ("shield-check", t("Join from your dashboard after confirmation. Access is restricted to authorized users.", "নিশ্চিত হলে ড্যাশবোর্ড থেকে যোগ দিন। শুধু অনুমোদিত ব্যবহারকারীরাই সেশনে প্রবেশ করতে পারেন।")),
        ],
        "comparison": [
            (t("Location", "স্থান"), t("Hospital or chamber", "হাসপাতাল বা চেম্বার"), t("A private space with internet", "ইন্টারনেটসহ ব্যক্তিগত স্থান")),
            (t("Booking", "বুকিং"), t("Select a chamber and time", "চেম্বার ও সময় বাছুন"), t("Sign in and choose a remote visit", "লগইন করে অনলাইন ভিজিট বাছুন")),
            (t("Interaction", "যোগাযোগ"), t("Face to face", "সরাসরি"), t("Chat or an available meeting link", "চ্যাট বা উপলব্ধ মিটিং লিংক")),
            (t("Payment", "পেমেন্ট"), t("Online or at the chamber", "অনলাইনে বা চেম্বারে"), t("Online before joining, if a fee applies", "ফি থাকলে আগে অনলাইনে")),
            (t("Travel", "যাতায়াত"), t("Visit the chamber", "চেম্বারে যেতে হবে"), t("No travel for the session", "সেশনের জন্য যাতায়াত লাগে না")),
            (t("Physical exam", "শারীরিক পরীক্ষা"), t("Possible in person", "সরাসরি সম্ভব"), t("No hands-on exam", "সরাসরি পরীক্ষা সম্ভব নয়")),
            (t("Follow-up", "ফলোআপ"), t("Select Follow up when booking", "বুকিংয়ে ফলোআপ বাছুন"), t("If offered by your doctor", "ডাক্তার সুযোগ দিলে")),
        ],
        "steps": [
            ("search", t("Find your doctor", "ডাক্তার খুঁজুন"), t("Search by name, specialty or symptom.", "নাম, বিশেষজ্ঞতা বা লক্ষণ দিয়ে খুঁজুন।")),
            ("person-video3", t("Choose a visit", "ধরন বাছুন"), t("Choose in-person or online care.", "চেম্বার বা অনলাইন বেছে নিন।")),
            ("calendar2-check", t("Book a time", "সময় ঠিক করুন"), t("Pick an open slot and review your details.", "খালি সময় বেছে নিয়ে তথ্য মিলিয়ে নিন।")),
            ("wallet2", t("Choose payment", "পেমেন্ট বাছুন"), t("Pay online, or pay at the chamber for an in-person visit.", "অনলাইনে দিন বা সরাসরি ভিজিটে চেম্বারে দিন।")),
            ("check2-circle", t("Get care", "পরামর্শ নিন"), t("Check confirmation, then attend or join online.", "বুকিং নিশ্চিত হলে চেম্বারে যান বা অনলাইনে যোগ দিন।")),
        ],
        "benefits": [
            ("search-heart", t("Doctor discovery", "ডাক্তার খোঁজা"), t("Filter by specialty, location and schedule.", "বিশেষজ্ঞতা, এলাকা ও সময় অনুযায়ী খুঁজুন।")),
            ("receipt", t("Fees up front", "আগেই ফি দেখুন"), t("Review the consultation fee before booking.", "বুকিংয়ের আগে পরামর্শ ফি দেখে নিন।")),
            ("shield-lock", t("Controlled access", "তথ্যের সুরক্ষা"), t("Account access or a private link protects booking details.", "বুকিংয়ের তথ্য দেখতে অ্যাকাউন্ট বা ব্যক্তিগত লিংক লাগে।")),
            ("translate", t("Two languages", "দুই ভাষায় সেবা"), t("Switch between English and Bengali.", "বাংলা ও ইংরেজিতে সেবা নিন।")),
        ],
        "questions": [
            (t("How do I book an appointment?", "কীভাবে অ্যাপয়েন্টমেন্ট বুক করব?"), t("Open a doctor’s profile, choose a chamber and time, enter your details and review the fee before booking.", "ডাক্তারের প্রোফাইলে চেম্বার ও সময় বেছে নিন। নিজের তথ্য দিয়ে ফি যাচাই করে বুক করুন।")),
            (t("Can I pay at the chamber?", "চেম্বারে কি ফি দিতে পারি?"), t("Yes. Choose Pay at Chamber for an in-person visit and pay during your visit.", "হ্যাঁ। সরাসরি ভিজিটের জন্য চেম্বারে পেমেন্ট বেছে নিন এবং ভিজিটের সময় ফি দিন।")),
            (t("Is advance payment required for a chamber visit?", "চেম্বারে দেখাতে কি আগে ফি দিতে হবে?"), t("No. You can book without an advance payment by selecting Pay at Chamber.", "না। চেম্বারে পেমেন্ট বেছে নিলে অগ্রিম ফি ছাড়াই বুক করতে পারেন।")),
            (t("How do I join an online consultation?", "অনলাইন পরামর্শে কীভাবে যোগ দেব?"), t("Sign in, choose an online visit and pay any fee. Once confirmed, open the appointment on your dashboard and join the session. Channels depend on the doctor and configuration.", "লগইন করে অনলাইন ভিজিট বেছে নিন। প্রযোজ্য ফি পরিশোধের পর বুকিং নিশ্চিত হলে ড্যাশবোর্ড থেকে যোগ দিন। যোগাযোগের মাধ্যম ডাক্তার ও সেবার সেটিংসের ওপর নির্ভর করে।")),
            (t("Which payment methods can I use?", "কোন মাধ্যমে পেমেন্ট করতে পারি?"), t("Checkout lists the online methods currently enabled. Chamber payment is for in-person visits only.", "চেকআউটে চালু থাকা অনলাইন মাধ্যমগুলো দেখবেন। চেম্বারে পেমেন্ট শুধু সরাসরি ভিজিটের জন্য।")),
            (t("Where can I check my appointment status?", "বুকিংয়ের অবস্থা কোথায় দেখব?"), t("Check your dashboard or keep your private checkout link if you booked as a guest.", "ড্যাশবোর্ডে দেখুন। অতিথি হিসেবে বুক করলে ব্যক্তিগত চেকআউট লিংক সংরক্ষণ করুন।")),
            (t("Can I cancel or reschedule?", "বুকিং বাতিল বা সময় পরিবর্তন করতে পারি?"), t("Use Cancel when available on your dashboard. For time changes or refund questions, contact support. Eligibility depends on the appointment and policy.", "ড্যাশবোর্ডে বাতিলের সুযোগ থাকলে ব্যবহার করুন। সময় পরিবর্তন বা টাকা ফেরতের বিষয়ে সহায়তা নিন। সিদ্ধান্ত বুকিংয়ের অবস্থা ও নীতিমালার ওপর নির্ভর করে।")),
            (t("Where is my receipt?", "রসিদ কোথায় পাব?"), t("Open the payment page after verification. Signed-in patients can also use the receipt link in appointment history.", "পেমেন্ট যাচাইয়ের পর পেমেন্ট পেজ খুলুন। লগইন করে বুক করলে ভিজিটের ইতিহাসেও রসিদের লিংক পাবেন।")),
            (t("Who can see my consultation?", "আমার পরামর্শের তথ্য কারা দেখতে পারেন?"), t("The patient, the assigned doctor and administrators with session permission can access the session. Keep your login and booking links private.", "রোগী, সংশ্লিষ্ট ডাক্তার ও সেশনের অনুমতিপ্রাপ্ত প্রশাসক সেশনে প্রবেশ করতে পারেন। লগইন ও বুকিং লিংক গোপন রাখুন।")),
            (t("What should I do in an emergency?", "জরুরি অবস্থায় কী করব?"), t("Seek emergency care immediately. Do not wait for an appointment or a reply here.", "দ্রুত জরুরি চিকিৎসা নিন। এখানে বুকিং বা উত্তরের জন্য অপেক্ষা করবেন না।")),
        ],
    }
