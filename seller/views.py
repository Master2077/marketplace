from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils.functional import cached_property
from django.views import View
from django.views.generic import CreateView, FormView

from catalog.models import Category, Product
from blog.models import BlogPost
from .forms import ProductForm, ProductVisibilityForm, SellerProfileForm
from .models import SellerProfile


class SellerAccessMixin(LoginRequiredMixin):
    login_url = "seller_login"


class SellerView(SellerAccessMixin, FormView):
    template_name = "seller/seller.html"
    form_class = SellerProfileForm
    prefix = "profile"
    success_url = reverse_lazy("seller")

    @property
    def section(self):
        return "blog" if self.request.GET.get("section") == "blog" else "products"

    def get_success_url(self):
        url = super().get_success_url()
        return f"{url}?section=blog" if self.section == "blog" else url

    @cached_property
    def profile(self):
        profile = SellerProfile.objects.filter(user=self.request.user).first()
        if profile is None:
            profile = SellerProfile(
                user=self.request.user,
                display_name=self.request.user.get_full_name() or self.request.user.username,
                nickname=self.request.user.username,
            )
        return profile

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["instance"] = self.profile
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            products=Product.objects.filter(owner=self.request.user).select_related("category", "owner__seller_profile").order_by("-created_at", "-pk"),
            categories=Category.objects.all(),
            profile=self.profile,
            profile_form=context["form"],
            section=self.section,
        )
        context["blog_posts"] = BlogPost.objects.filter(author=self.request.user)
        return context

    def form_valid(self, form):
        form.save()
        return super().form_valid(form)


class ProductCreateView(SellerAccessMixin, CreateView):
    template_name = "seller/product_form.html"
    form_class = ProductForm
    success_url = reverse_lazy("seller")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class SellerProductActionView(SellerAccessMixin, View):
    http_method_names = ["post"]

    def get_product(self):
        return get_object_or_404(Product, pk=self.kwargs["pk"], owner=self.request.user)


class ProductVisibilityView(SellerProductActionView):
    def post(self, request, *args, **kwargs):
        product = self.get_product()
        form = ProductVisibilityForm(request.POST, instance=product)
        if form.is_valid():
            product.is_active = form.cleaned_data["is_active"]
            product.save(update_fields=["is_active", "updated_at"])
        return redirect("seller")


class ProductDeleteView(SellerProductActionView):
    def post(self, request, *args, **kwargs):
        product = self.get_product()
        if request.POST.get("confirm_delete") != "yes":
            return HttpResponseBadRequest("Подтвердите удаление товара.")
        product.delete()
        return redirect("seller")
