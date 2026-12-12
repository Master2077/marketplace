from blog.queries import posts_with_activity
from django.db.models import Q
from blog.counts import compact_count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views import View
from django.views.generic import TemplateView
from catalog.models import Product
from blog.models import BlogPost
from .models import FavoriteProduct, FavoritePost


class FavoritesView(TemplateView):
    template_name = "favorites/favorites.html"

    def get_context_data(self, **kwargs):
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
    def post(self, request, kind, pk):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в аккаунт, чтобы сохранять избранное."}, status=401)
        action = request.POST.get("action")
        if action not in ("add", "remove"):
            return JsonResponse({"error": "Некорректное действие."}, status=400)
        if kind == "product":
            model, target, field, visible = FavoriteProduct, Product, "product", {"is_active": True}
        elif kind == "post":
            model, target, field, visible = FavoritePost, BlogPost, "post", {"is_published": True}
        else:
            return JsonResponse({"error": "Неизвестный тип избранного."}, status=404)
        lookup = {"user": request.user, field + "_id": pk}
        if action == "add":
            get_object_or_404(target, pk=pk, **visible)
            model.objects.get_or_create(**lookup)
        else:
            model.objects.filter(**lookup).delete()
        result = {"saved": action == "add"}
        if kind == "post":
            count = FavoritePost.objects.filter(post_id=pk).count()
            result.update(likes_count=count, formatted_likes=compact_count(count))
        return JsonResponse(result)
