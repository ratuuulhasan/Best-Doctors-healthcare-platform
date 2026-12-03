from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from directory.models import Doctor
from .gateways import GatewayError, SSLCommerzGateway
from .models import CommerceOrder, Payment, Plan, Subscription
from .reconciliation import add_months


@login_required
@require_POST
@transaction.atomic
def buy_plan(request, code):
    doctor = get_object_or_404(Doctor.objects.select_for_update(), owner=request.user, status="approved", active=True)
    plan = get_object_or_404(Plan, code=code)
    months = 12 if request.POST.get("period") == "year" else 1
    price = plan.yearly_bdt if months == 12 else plan.monthly_bdt
    if price is None or price <= 0:
        return HttpResponseBadRequest("This billing period is unavailable.")
    gateway = SSLCommerzGateway()
    if not gateway.is_configured():
        return redirect("cart")
    order, _ = CommerceOrder.objects.get_or_create(customer=request.user, doctor=doctor, listing_plan=plan,
            purpose="subscription", status="pending", amount=price, months=months, defaults={"description":plan.label})
    return redirect("commercial-checkout", reference=order.reference)


@login_required
def checkout(request, reference):
    order = get_object_or_404(CommerceOrder, reference=reference, customer=request.user)
    error = ""
    if request.method == "POST" and order.status == "pending":
        gateway = SSLCommerzGateway()
        try:
            result = gateway.initiate(order, request.build_absolute_uri(reverse("commercial-callback")),
                                      request.build_absolute_uri(reverse("gateway-return")))
        except GatewayError as exc:
            error = str(exc)
        else:
            return redirect(result.redirect_url)
    return render(request, "commerce.html", {"order":order, "error":error})


@csrf_exempt
@require_POST
def callback(request):
    try:
        result = SSLCommerzGateway().verify_callback(request.POST.dict())
    except GatewayError:
        return HttpResponseBadRequest("Payment verification failed.")
    if not result.verified:
        return HttpResponseBadRequest("Unverified payment.")
    with transaction.atomic():
        order = get_object_or_404(CommerceOrder.objects.select_for_update(), reference=result.reference)
        if order.amount != result.amount:
            return HttpResponseBadRequest("Amount mismatch.")
        if order.status == "pending":
            if order.purpose == "subscription":
                doctor = Doctor.objects.select_for_update().get(pk=order.doctor_id)
                last = Subscription.objects.filter(doctor=doctor, expires__gt=timezone.now(),
                        payment__status="settled").order_by("-expires").first()
                start = last.expires if last else timezone.now()
                term = Subscription.objects.create(doctor=doctor, plan_id=order.listing_plan_id,
                         starts=start, expires=add_months(start, order.months))
                Payment.objects.create(subscription=term, reference=order.reference, amount=result.amount, status="settled")
            order.status = "settled"
            order.settled_at = timezone.now()
            order.save(update_fields=["status","settled_at"])
    from django.http import JsonResponse
    return JsonResponse({"status":"settled"})
