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

from .models import Product, Category


class CatalogView(TemplateView):
    template_name = "catalog/catalog.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "")
        categories = list(Category.objects.all())
        if category not in {str(item.pk) for item in categories}:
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
        sellers = sellers.order_by("-date_joined", "-pk")
        page = Paginator(sellers, 30).get_page(self.request.GET.get("page"))
        context.update(
            sellers=page, page_obj=page,
            page_numbers=page.paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1),
            query_prefix=urlencode({"q": query, "category": category, "sort": sort}) + "&page=",
            search_query=query, selected_category=category, sort=sort,
            recent_sellers=get_recent_sellers(self.request),
            all_sellers_query=urlencode({"q": query, "sort": sort}),
            category_links=[{"name": item.name, "active": str(item.pk) == category,
                             "query": urlencode({"q": query, "sort": sort, "category": item.pk})}
                            for item in categories],
        )
        return context


class ProductDetailView(DetailView):
    template_name = "catalog/product_detail.html"
    context_object_name = "product"

    def get_queryset(self):
        visible = Q(is_active=True)
        if self.request.user.is_authenticated:
            visible |= Q(owner=self.request.user)
            if self.request.user.has_perm("catalog.can_unpublish_product") or self.request.user.has_perm("catalog.delete_product"):
                visible = Q()
        return Product.objects.select_related("category", "owner__seller_profile", "owner__profile").filter(visible)


class ProductUpdateView(AuthorRequiredMixin, UpdateView):
    form_class = ProductEditForm
    template_name = "catalog/includes/product_edit_form.html"
    prefix = "product-edit"
    http_method_names = ["get", "post"]

    def get_queryset(self):
        return Product.objects.filter(owner=self.request.user)

    def get(self, request, *args, **kwargs):
        self.object = self.get_object()
        return JsonResponse({"html": render_to_string(self.template_name, {"form": self.get_form(), "product": self.object}, request=request)})

    def form_invalid(self, form):
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)

    def form_valid(self, form):
        self.object = form.save()
        return JsonResponse({"card": render_to_string(
            "seller/includes/product_card.html", {"product": self.object}, request=self.request,
        )})
