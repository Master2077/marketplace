from django.shortcuts import get_object_or_404, render
from django.db.models import Q

from catalog.models import Product


def detail(request, slug):
    visible = Q(is_active=True)
    if request.user.is_authenticated:
        visible |= Q(owner=request.user)
    product = get_object_or_404(Product.objects.select_related("category").filter(visible), slug=slug)
    return render(request, "product_info/detail.html", {"product": product})
