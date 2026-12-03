from .models import Plan, Subscription


def doctor_rights(doctor):
    plans = Plan.objects.filter(subscription__in=Subscription.active().filter(doctor=doctor))
    configured = list(plans.values("public_booking", "enhanced_profile", "direct_contact"))
    if not configured:
        configured = Plan.objects.filter(code="basic").values("public_booking", "enhanced_profile", "direct_contact")
    return _enabled(configured)


def _enabled(configured):
    rights = set()
    for plan in configured:
        if plan["public_booking"]:
            rights.update(("booking", "availability"))
        rights.update(key for key in ("enhanced_profile", "direct_contact") if plan[key])
    return rights


def rights_for_doctors(ids):
    from collections import defaultdict
    keys = ("public_booking","enhanced_profile","direct_contact")
    basic = _enabled(Plan.objects.filter(code="basic").values(*keys))
    granted = defaultdict(list)
    for row in Subscription.active().filter(doctor_id__in=ids).values("doctor_id", *["plan__"+k for k in keys]):
        granted[row["doctor_id"]].append({k:row["plan__"+k] for k in keys})
    return {pk: _enabled(granted[pk]) if pk in granted else basic for pk in ids}
