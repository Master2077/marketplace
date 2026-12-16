"""Готовый HTML страницы товара только для анонимных посетителей."""
from copy import copy
from hashlib import sha256
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse
from django.middleware.csrf import get_token
from django.template.loader import render_to_string
from django.utils.cache import add_never_cache_headers, patch_vary_headers
from django.utils.timezone import get_current_timezone_name
from django.utils.translation import get_language
from common.data_cache import cached_value, generation

PRODUCT_PAGE_TTL = 60
CSRF_MARKER = "__MARKETPLACE_GUEST_PRODUCT_CSRF_TOKEN__"


def guest_product_response(view, request):
    # Версия читается до загрузки товара: параллельное изменение не сможет
    # записать старый HTML в новую версию кэша.
    """Возвращает готовую страницу товара для гостя с кэшем на 60 секунд.

    В Redis хранится общий HTML с маркером вместо CSRF-токена. Токен текущего
    посетителя подставляется после чтения кэша. Авторизованные запросы сюда
    не направляются; права владельца и персональные сердца в кэш не попадают.
    """
    version = generation("product_pages")
    identity = (request.scheme, request.get_host(), request.path,
                get_language(), get_current_timezone_name())
    suffix = sha256(repr(identity).encode()).hexdigest()

    def render_public_page():
        """Формирует общую страницу без данных сессии, заменив CSRF-токен маркером."""
        view.object = view.get_object()  # Только доступный гостю товар; 404 не кэшируем.
        # Отдельная копия не позволяет гостевым cookie и истории попасть в общий HTML.
        public_request = copy(request)
        public_request.META = request.META.copy()
        public_request.COOKIES = {}
        public_request.session = {}
        public_request.user = AnonymousUser()
        public_request._messages = []
        public_request._favorite_ids = {"product": set(), "post": set()}
        context = view.get_context_data()
        context["csrf_token"] = CSRF_MARKER
        return render_to_string(view.template_name, context, request=public_request)

    html = cached_value("product_pages", version, suffix, render_public_page, PRODUCT_PAGE_TTL)
    # Ни токен, ни cookie посетителя в Redis не записываются.
    response = HttpResponse(html.replace(CSRF_MARKER, get_token(request)))
    # Redis хранит общий HTML, но браузеры/прокси не должны сохранять ответ
    # с персональным CSRF-токеном или повторять его после входа в аккаунт.
    add_never_cache_headers(response)
    patch_vary_headers(response, ("Cookie",))
    return response
