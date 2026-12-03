from datetime import datetime, time, timedelta
from django import forms
from django.contrib.auth.decorators import permission_required
from django.db.models import Avg, Count, Sum
from django.shortcuts import render
from django.utils import timezone

from billing.models import PaymentTransaction
from care.models import Appointment


class PeriodForm(forms.Form):
    start = forms.DateField(widget=forms.DateInput(attrs={"type":"date"}))
    end = forms.DateField(widget=forms.DateInput(attrs={"type":"date"}))

    def clean(self):
        values = super().clean()
        if values.get("end") and values.get("start") and not values["start"] <= values["end"] < datetime.max.date():
            raise forms.ValidationError("Choose a valid inclusive reporting period.")
        return values


@permission_required(("billing.view_paymenttransaction","care.view_appointment"), raise_exception=True)
def reports(request):
    today = timezone.localdate()
    form = PeriodForm(request.GET or {"start":today.replace(day=1),"end":today})
    context = {"form":form}
    if form.is_valid():
        start = timezone.make_aware(datetime.combine(form.cleaned_data["start"], time.min))
        end = timezone.make_aware(datetime.combine(form.cleaned_data["end"] + timedelta(days=1),time.min))
        from directory.models import DirectoryMetric
        from directory.models import Disease, District, Specialty
        from care.models import Review
        from publishing.ads import AdvertisementDay
        metrics = DirectoryMetric.objects.filter(day__gte=start.date(), day__lt=end.date())
        context["metrics"] = list(metrics.values("kind").annotate(total=Sum("count")).order_by("kind"))
        context["max_metric"] = max((row["total"] for row in context["metrics"]), default=1)
        rankings = []
        for key, model in (("specialty", Specialty), ("district", District), ("condition", Disease)):
            counts = list(metrics.filter(kind=key).values("entity_id").annotate(total=Sum("count")).order_by("-total","entity_id")[:10])
            labels = model.objects.in_bulk([r["entity_id"] for r in counts])
            rankings.extend((key, str(labels[r["entity_id"]]), r["total"]) for r in counts if r["entity_id"] in labels)
        context["rankings"] = rankings
        context["ads"] = AdvertisementDay.objects.filter(day__gte=start.date(), day__lt=end.date()).aggregate(impressions=Sum("impressions", default=0), clicks=Sum("clicks", default=0))
        context["feedback"] = Review.objects.filter(created__gte=start, created__lt=end, approved=True).aggregate(total=Count("pk"), rating=Avg("rating"))
        cohort = Appointment.objects.filter(history__status="pending",history__created__gte=start, history__created__lt=end).distinct()
        requests = cohort.count()
        confirmed = cohort.filter(history__status__in=("confirmed","rescheduled")).count()
        context["cohort"] = {"requests":requests, "confirmed":confirmed, "percent":round(100 * confirmed / requests, 1) if requests else None}
        context["appointments"] = Appointment.objects.filter(start__gte=start, start__lt=end).values("status").annotate(total=Count("id")).order_by("status")
        context["transactions"] = PaymentTransaction.objects.filter(created__gte=start, created__lt=end,status__in=["settled","refunded"]).values("status").annotate(total=Count("id"), bdt=Sum("payment__amount")).order_by("status")
        if request.GET.get("format") == "csv":
            import csv
            from django.http import HttpResponse
            response = HttpResponse(content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = 'attachment; filename="best-doctors-report.csv"'
            writer = csv.writer(response)
            writer.writerow(["category", "metric", "count"])
            for row in context["metrics"]:
                writer.writerow(["directory",row["kind"],row["total"]])
            for row in context["appointments"]:
                writer.writerow(["appointment",row["status"],row["total"]])
            for key, total in context["ads"].items():
                writer.writerow(["advertising", key, total])
            return response
    return render(request,"reports.html",context)
