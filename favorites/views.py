from common.service_responses import service_errors
from .services import update_favorite
from blog.queries import posts_with_activity
from django.db.models import Q
from blog.counts import compact_count
from django.http import JsonResponse
from django.views import View
from django.views.generic import TemplateView
from catalog.models import Product
from blog.models import BlogPost


class FavoritesView(TemplateView):
    """Показывает реальные избранные товары и посты текущего пользователя с поиском."""
    template_name = "favorites/favorites.html"

    def get_context_data(self, **kwargs):
        """Загружает избранное только своего аккаунта и подготавливает активность постов."""
        context = super().get_context_data(**kwargs)
        query = self.request.GET.get("q", "").strip()
        section = "posts" if self.request.GET.get("section") == "posts" else "products"
        context.update(products=[], posts=[], favorites_page=True, search_query=query, section=section)
        if self.request.user.is_authenticated:
            context["products"] = Product.objects.filter(
                favorites__user=self.request.user, is_active=True,
            ).select_related("category", "owner__profile").order_by("-favorites__created_at", "-pk")
            context["posts"] = BlogPost.objects.filter(
                favorites__user=self.request.user, is_published=True,
            ).select_related("author__profile").order_by("-favorites__created_at", "-pk")
            if query:
                context["products"] = context["products"].filter(Q(name__icontains=query) | Q(description__icontains=query))
                context["posts"] = context["posts"].filter(Q(title__icontains=query) | Q(content__icontains=query))
        if self.request.user.is_authenticated:
            context["posts"] = posts_with_activity(context["posts"], self.request.user)
        return context


class FavoriteUpdateView(View):
    """Принимает добавление и удаление избранного без перезагрузки страницы."""
    @service_errors
    def post(self, request, kind, pk):
        """Проверяет вход и действие, вызывает сервис и форматирует счётчик лайков."""
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в аккаунт, чтобы сохранять избранное."}, status=401)
        action = request.POST.get("action")
        if action not in ("add", "remove"):
            return JsonResponse({"error": "Некорректное действие."}, status=400)
        result = update_favorite(request.user, kind, pk, action)
        if "likes_count" in result:
            result["formatted_likes"] = compact_count(result["likes_count"])
        return JsonResponse(result)
