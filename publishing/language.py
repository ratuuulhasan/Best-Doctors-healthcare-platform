from django.utils import translation
from .i18n import get_lang


class DirectoryLanguage:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.LANGUAGE_CODE = get_lang(request)
        with translation.override(request.LANGUAGE_CODE):
            response = self.get_response(request)
            response.setdefault("Content-Language", request.LANGUAGE_CODE)
            return response
