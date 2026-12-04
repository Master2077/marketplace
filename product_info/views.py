from django.db.models import Q
from django.views.generic import DetailView

from catalog.models import Product


class ProductDetailView(DetailView):
    template_name = "product_info/detail.html"
    context_object_name = "product"

    def get_queryset(self):
        visible = Q(is_active=True)
        if self.request.user.is_authenticated:
            visible |= Q(owner=self.request.user)
        return Product.objects.select_related("category").filter(visible)
