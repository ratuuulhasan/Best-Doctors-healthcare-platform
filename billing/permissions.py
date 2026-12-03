from .models import Plan, Subscription


def doctor_rights(doctor):
    plans = Plan.objects.filter(subscription__in=Subscription.active().filter(doctor=doctor))
    configured = list(plans.values("public_booking", "enhanced_profile", "direct_contact"))
    if not configured:
        configured = Plan.objects.filter(code="basic").values("public_booking", "enhanced_profile", "direct_contact")
    rights = set()
    for plan in configured:
        if plan["public_booking"]:
            rights.update(("booking", "availability"))
        rights.update(key for key in ("enhanced_profile", "direct_contact") if plan[key])
    return rights
