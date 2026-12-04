from django.views.generic import TemplateView

from .models import Product


class CatalogView(TemplateView):
    template_name = "catalog/catalog.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for product in Product.objects.order_by("-created_at")[:5]:
            print(product.name)
        return context
