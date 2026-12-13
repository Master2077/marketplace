from common.service_responses import service_errors
from .services import add_to_cart, update_cart_item, cart_context
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView


class OrdersView(TemplateView):
    """Показывает корзину по авторам и пока пустую историю реальных заказов."""
    template_name = "orders/orders.html"

    def get_context_data(self, **kwargs):
        """Добавляет рассчитанные сервисом группы товаров и итоговые суммы."""
        context = super().get_context_data(**kwargs)
        context.update(cart_context(self.request.user))
        return context


class CartActionView(View):
    """Объединяет POST-действия корзины и проверку входа для JSON-запросов."""
    http_method_names = ["post"]

    def dispatch(self, request, *args, **kwargs):
        """Возвращает гостю ошибку 401 и ссылку входа вместо изменения корзины."""
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в аккаунт, чтобы пользоваться корзиной.",
                                 "login_url": reverse("login") + "?next=" + reverse("orders")}, status=401)
        return super().dispatch(request, *args, **kwargs)

class CartAddView(CartActionView):
    """Обрабатывает кнопку покупки как добавление товара в корзину."""
    @service_errors
    def post(self, request, pk):
        """Вызывает сервис добавления и возвращает новое количество с сообщением."""
        quantity = add_to_cart(request.user, pk)
        return JsonResponse({"message": "Товар добавлен в корзину.", "quantity": quantity})


class CartUpdateView(CartActionView):
    """Обрабатывает изменение выбранной позиции корзины."""
    @service_errors
    def post(self, request, pk):
        """Меняет позицию через сервис и возвращает заново рассчитанный HTML корзины."""
        update_cart_item(request.user, pk, request.POST.get("action"), request.POST.get("selected"))
        html = render_to_string("orders/includes/cart.html", cart_context(request.user), request=request)
        return JsonResponse({"html": html})
