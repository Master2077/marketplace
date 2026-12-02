from django.shortcuts import render
from django.core.paginator import Paginator

from catalog.models import Product


def index(request):
    """Страница «Главная»."""
    products = Product.objects.filter(is_active=True).select_related("category").order_by("-created_at", "-pk")
    paginator = Paginator(products, 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "home/index.html", {
        "products": page_obj,
        "page_obj": page_obj,
        "page_numbers": paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1),
    })
