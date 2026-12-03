from django.db import models
from django.conf import settings
from django.utils import timezone
from directory.models import Doctor


class Plan(models.Model):
    code = models.SlugField(unique=True)
    label = models.CharField(max_length=100)
    yearly_bdt = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    recommended = models.BooleanField(default=False)
    public_booking = models.BooleanField(default=False)
    enhanced_profile = models.BooleanField(default=False)
    direct_contact = models.BooleanField(default=False)
    chamber_limit = models.PositiveSmallIntegerField(null=True, blank=True)
    monthly_bdt = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )

    def __str__(self):
        return self.label


class Subscription(models.Model):
    doctor = models.ForeignKey(Doctor, on_delete=models.PROTECT)
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    starts = models.DateTimeField()
    expires = models.DateTimeField()

    @classmethod
    def active(cls):
        now = timezone.now()
        settled = Payment.objects.filter(
            subscription_id=models.OuterRef("pk"), status="settled"
        )
        return cls.objects.filter(starts__lte=now, expires__gt=now).filter(
            models.Q(plan__code="basic") | models.Q(models.Exists(settled))
        )


class Payment(models.Model):
    subscription = models.ForeignKey(Subscription, on_delete=models.PROTECT)
    reference = models.CharField(max_length=120, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=20,
        choices=[(x, x) for x in ("pending", "settled", "failed")],
        default="pending",
    )


class PlanRequest(models.Model):
    subscription = models.OneToOneField(
        Subscription, on_delete=models.PROTECT, null=True, blank=True
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    doctor = models.ForeignKey(Doctor, on_delete=models.PROTECT)
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    months = models.PositiveSmallIntegerField()
    created = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=16,
        choices=[(x, x.title()) for x in ("pending", "processed", "declined")],
        default="pending",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["doctor"],
                condition=models.Q(status="pending"),
                name="one_pending_plan_request",
            )
        ]


class PatientPlan(models.Model):
    label = models.CharField(max_length=100, unique=True)
    price_bdt = models.DecimalField(max_digits=10, decimal_places=2)
    days = models.PositiveIntegerField()
    active = models.BooleanField(default=True)
    booking = models.BooleanField(default=True)
    availability = models.BooleanField(default=True)
    history = models.BooleanField(default=True)
    direct_contact = models.BooleanField(default=True)
    enhanced_profile = models.BooleanField(default=True)
    priority = models.BooleanField(default=False)
    support = models.BooleanField(default=True)
    instructions = models.TextField(help_text="Merchant payment instructions shown to patients.")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(price_bdt__gt=0, days__gt=0), name="positive_patient_terms")
        ]

    def __str__(self):
        return self.label


class PatientPayment(models.Model):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    plan = models.ForeignKey(PatientPlan, on_delete=models.PROTECT)
    reference = models.CharField(max_length=120)
    provider = models.CharField(max_length=20, choices=[(k,k) for k in ("Bank","bKash","Nagad","SSLCommerz","Stripe")])
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    days = models.PositiveIntegerField()
    status = models.CharField(max_length=12, default="pending", choices=[(k,k.title()) for k in ("pending","settled","failed","refunded")])
    created = models.DateTimeField(auto_now_add=True)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="+", on_delete=models.PROTECT, null=True)
    reviewed = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["provider","reference"], condition=models.Q(status__in=["settled","refunded"]), name="one_settled_patient_receipt")]
        ordering = ["-created"]


class PatientSubscription(models.Model):
    expiry_notified = models.BooleanField(default=False)
    payment = models.OneToOneField(PatientPayment, on_delete=models.PROTECT)
    starts = models.DateTimeField(db_index=True)
    expires = models.DateTimeField(db_index=True)

    @property
    def status(self) -> str:
        now = timezone.now()
        if self.payment.status != "settled":
            return "revoked"
        if self.starts > now:
            return "scheduled"
        return "active" if now < self.expires else "expired"


class PaymentTransaction(models.Model):
    payment = models.ForeignKey(PatientPayment, on_delete=models.PROTECT, related_name="transactions")
    status = models.CharField(max_length=12)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)


def order_reference():
    from uuid import uuid4
    return "BD" + uuid4().hex[:26]


class CommerceOrder(models.Model):
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    doctor = models.ForeignKey(Doctor, null=True, blank=True, on_delete=models.PROTECT)
    months = models.PositiveSmallIntegerField(default=1, choices=[(1,"Monthly"),(12,"Yearly")])
    listing_plan = models.ForeignKey(Plan, null=True, blank=True, on_delete=models.PROTECT)
    appointment = models.ForeignKey("care.Appointment", null=True, blank=True, on_delete=models.PROTECT)
    purpose = models.CharField(max_length=20, choices=[(s,s.title()) for s in ("subscription","advertisement","featured","consultation")])
    description = models.CharField(max_length=150)
    reference = models.CharField(max_length=32, unique=True, default=order_reference, editable=False)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=12, default="pending", choices=[("pending","Pending"),("settled","Settled")])
    settled_at = models.DateTimeField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    @property
    def patient(self):
        return self.customer

    @property
    def plan(self):
        return self.description

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({"amount": "Enter a positive amount."})
        if self.purpose == "subscription" and not (self.doctor_id and self.listing_plan_id):
            raise ValidationError("Subscription orders require a doctor and plan.")
        if self.purpose == "consultation" and not self.appointment_id:
            raise ValidationError("Select the appointment for this consultation fee.")
