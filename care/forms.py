from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from directory.forms import phone_validator
from .models import Appointment, Review


class BookingForm(forms.ModelForm):
    phone = forms.CharField(validators=[phone_validator])
    start = forms.DateTimeField(
        label="Date and time (Bangladesh)",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local", "step": "60"}),
    )
    consultation = forms.ChoiceField()

    class Meta:
        model = Appointment
        fields = [
            "chamber",
            "consultation",
            "visit",
            "start",
            "name",
            "phone",
            "message",
        ]

    def __init__(self, *args, doctor, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["chamber"].queryset = doctor.chambers.filter(active=True)
        self.fields["consultation"].choices = [
            (x, x) for x in doctor.consultation_types
        ]

    def clean(self):
        data = super().clean()
        start, chamber = data.get("start"), data.get("chamber")
        if start and chamber:
            from .services import validate_slot
            validate_slot(chamber, start)
        return data


class ReviewForm(forms.ModelForm):
    def __init__(self, *args, lang="en", **kwargs):
        super().__init__(*args, **kwargs)
        from .feedback_questions import REVIEW_TOPICS
        if lang == "bn":
            labels = {"rating": "সামগ্রিক রেটিং (১–৫)", "communication": "যোগাযোগ (১–৫)", "professionalism": "পেশাদারত্ব (১–৫)",
                      "waiting_time": "অপেক্ষার অভিজ্ঞতা (১–৫)", "visit_cost": "ভিজিটের খরচ (১–৫)", "availability": "সময়ের প্রাপ্যতা (১–৫)", "body": "লিখিত রিভিউ"}
            for key, label in labels.items():
                self.fields[key].label = label
        choices = [("", "—"), ("positive", "ভালো" if lang == "bn" else "Did well"),
                   ("improve", "উন্নতি প্রয়োজন" if lang == "bn" else "Needs improvement"),
                   ("na", "প্রযোজ্য নয়" if lang == "bn" else "Not applicable")]
        for key, names in REVIEW_TOPICS.items():
            self.fields[key] = forms.ChoiceField(required=False, choices=choices, label=names[lang == "en"])

    def clean(self):
        from .feedback_questions import REVIEW_TOPICS
        data = super().clean()
        data["feedback"] = {key: answer for key in REVIEW_TOPICS if (answer := data.pop(key, None))}
        return data

    class Meta:
        model = Review
        fields = ["rating", "communication", "professionalism", "waiting_time", "visit_cost", "availability", "body"]
