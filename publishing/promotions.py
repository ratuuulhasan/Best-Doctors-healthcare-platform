from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .ads import Advertisement, AdvertisementDay, validate_ad_url


@never_cache
@require_GET
def follow_ad(request, pk):
    campaign = get_object_or_404(Advertisement.live(), pk=pk)
    try:
        validate_ad_url(campaign.destination)
    except ValidationError as exc:
        raise Http404 from exc
    AdvertisementDay.increment(campaign, "clicks")
    response = HttpResponseRedirect(campaign.destination)
    response["Referrer-Policy"] = "no-referrer"
    return response
