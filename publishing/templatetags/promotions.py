from django import template

from publishing.ads import Advertisement, AdvertisementDay

register = template.Library()


@register.inclusion_tag("publishing/advertisement.html", takes_context=True)
def advertisement(context, placement):
    campaign = Advertisement.live().filter(placement=placement).order_by("-priority", "-starts", "pk").first()
    if campaign and context["request"].method == "GET":
        AdvertisementDay.increment(campaign, "impressions")
    return {"campaign": campaign, "lang": context.get("lang", "bn")}
