from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.http import HttpResponseBadRequest
from django.views.decorators.http import require_POST

from catalog.models import Category, Product
from .forms import ProductForm, ProductVisibilityForm, SellerProfileForm
from .models import SellerProfile


@login_required(login_url="seller_login")
def seller(request):
    """Страница «Страница автора»."""
    profile = SellerProfile.objects.filter(user=request.user).first()
    if profile is None:
        profile = SellerProfile(
            user=request.user, display_name=request.user.get_full_name() or request.user.username,
            nickname=request.user.username,
        )
    profile_form = SellerProfileForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=profile, prefix="profile",
    )
    if request.method == "POST" and profile_form.is_valid():
        profile_form.save()
        return redirect("seller")
    products = Product.objects.filter(owner=request.user).select_related("category").order_by("-created_at", "-pk")
    return render(request, "seller/seller.html", {
        "products": products, "categories": Category.objects.all(),
        "profile": profile, "profile_form": profile_form,
    })


@login_required(login_url="seller_login")
def product_create(request):
    form = ProductForm(request.POST, request.FILES) if request.method == "POST" else ProductForm()
    if request.method == "POST" and form.is_valid():
        product = form.save(commit=False)
        product.owner = request.user
        product.save()
        return redirect("seller")
    return render(request, "seller/product_form.html", {"form": form})


@login_required(login_url="seller_login")
@require_POST
def product_visibility(request, pk):
    product = get_object_or_404(Product, pk=pk, owner=request.user)
    form = ProductVisibilityForm(request.POST, instance=product)
    if form.is_valid():
        product.is_active = form.cleaned_data["is_active"]
        product.save(update_fields=["is_active", "updated_at"])
    return redirect("seller")


@login_required(login_url="seller_login")
@require_POST
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk, owner=request.user)
    if request.POST.get("confirm_delete") != "yes":
        return HttpResponseBadRequest("Подтвердите удаление товара.")
    product.delete()
    return redirect("seller")
