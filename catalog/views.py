from django.db.models import Q
from django.views.generic import DetailView, TemplateView

from .models import Product


class CatalogView(TemplateView):
    template_name = "catalog/catalog.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for product in Product.objects.order_by("-created_at")[:5]:
            print(product.name)
        return context


class ProductDetailView(DetailView):
    template_name = "catalog/product_detail.html"
    context_object_name = "product"

    def get_queryset(self):
        visible = Q(is_active=True)
        if self.request.user.is_authenticated:
            visible |= Q(owner=self.request.user)
        return Product.objects.select_related("category", "owner__seller_profile").filter(visible)
