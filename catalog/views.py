from .product_page_cache import guest_product_response
from django.utils.cache import add_never_cache_headers
from .cache import get_categories, catalog_page
from .services import save_product
from django.db.models import Q, Count, Exists, OuterRef
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from urllib.parse import urlencode
from seller.recent import get_recent_sellers
from django.views.generic import DetailView, TemplateView, UpdateView
from django.http import JsonResponse
from django.template.loader import render_to_string
from user_profile.access import AuthorRequiredMixin
from .forms import ProductEditForm

from .models import Product


class CatalogView(TemplateView):
    """Показывает каталог авторов с категориями, поиском, сортировкой и пагинацией."""
    template_name = "catalog/catalog.html"

    def get_context_data(self, **kwargs):
        """Готовит фильтры и страницу авторов; общий каталог без поиска получает через кэш."""
        context = super().get_context_data(**kwargs)
        query = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "")
        categories = get_categories()
        if category not in {str(item["pk"]) for item in categories}:
            category = ""
        sort = "new" if self.request.GET.get("sort") == "new" else "popular"
        products = Product.objects.filter(owner_id=OuterRef("pk"), is_active=True)
        sellers = get_user_model().objects.filter(is_active=True, is_author=True).select_related("seller_profile", "profile").annotate(
            product_count=Count("products", filter=Q(products__is_active=True), distinct=True),
        )
        if category:
            sellers = sellers.filter(Exists(products.filter(category_id=category)))
        if query:
            sellers = sellers.alias(matching_product=Exists(products.filter(
                Q(name__icontains=query) | Q(description__icontains=query)
            ))).filter(
                Q(profile__nickname__icontains=query)
                | Q(profile__display_name__icontains=query)
                | Q(matching_product=True)
            )
        if sort == "popular":
            sellers = sellers.annotate(
                subscriber_count=Count("subscribers", filter=Q(subscribers__user__is_active=True), distinct=True),
            ).order_by("-subscriber_count", "-date_joined", "-pk")
        else:
            sellers = sellers.order_by("-date_joined", "-pk")
        page = (Paginator(sellers, 30).get_page(self.request.GET.get("page")) if query
                else catalog_page(category, sort, self.request.GET.get("page")))
        context.update(
            sellers=page, page_obj=page,
            page_numbers=page.paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1),
            query_prefix=urlencode({"q": query, "category": category, "sort": sort}) + "&page=",
            search_query=query, selected_category=category, sort=sort,
            recent_sellers=get_recent_sellers(self.request),
            all_sellers_query=urlencode({"q": query, "sort": sort}),
            category_links=[{"name": item["name"], "active": str(item["pk"]) == category,
                             "query": urlencode({"q": query, "sort": sort, "category": item["pk"]})}
                            for item in categories],
        )
        return context


class ProductDetailView(DetailView):
    """Показывает товар с учётом видимости, владельца и прав модератора."""
    template_name = "catalog/product_detail.html"
    context_object_name = "product"

    def get(self, request, *args, **kwargs):
        """Использует общий HTML-кэш только для гостей, сохраняя персональный ответ после входа."""
        if not request.user.is_authenticated:
            return guest_product_response(self, request)
        response = super().get(request, *args, **kwargs)
        add_never_cache_headers(response)
        return response

    def get_queryset(self):
        """Ограничивает доступ к скрытым товарам их владельцем и пользователями с правами модерации."""
        visible = Q(is_active=True)
        if self.request.user.is_authenticated:
            visible |= Q(owner=self.request.user)
            if self.request.user.has_perm("catalog.can_unpublish_product") or self.request.user.has_perm("catalog.delete_product"):
                visible = Q()
        return Product.objects.select_related("category", "owner__seller_profile", "owner__profile").filter(visible)


class ProductUpdateView(AuthorRequiredMixin, UpdateView):
    """Открывает и сохраняет модальный редактор только собственного товара автора."""
    form_class = ProductEditForm
    template_name = "catalog/includes/product_edit_form.html"
    prefix = "product-edit"
    http_method_names = ["get", "post"]

    def get_queryset(self):
        """Не позволяет получить чужой товар через адрес редактора."""
        return Product.objects.filter(owner=self.request.user)

    def get(self, request, *args, **kwargs):
        """Возвращает HTML редактора в JSON для открытия окна без перезагрузки страницы."""
        self.object = self.get_object()
        return JsonResponse({"html": render_to_string(self.template_name, {"form": self.get_form(), "product": self.object}, request=request)})

    def form_invalid(self, form):
        """Возвращает ошибки полей в JSON с кодом 400."""
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)

    def form_valid(self, form):
        """Сохраняет товар через сервис и возвращает обновлённую карточку."""
        self.object = save_product(self.request.user, form.save(commit=False))
        return JsonResponse({"card": render_to_string(
            "seller/includes/product_card.html", {"product": self.object}, request=self.request,
        )})
