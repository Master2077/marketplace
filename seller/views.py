from blog.queries import posts_with_activity
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.auth import get_user_model
from uuid import uuid4
from django.http import HttpResponseBadRequest, JsonResponse
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils.functional import cached_property
from django.views import View
from django.views.generic import CreateView, FormView, DetailView

from catalog.models import Category, Product
from blog.models import BlogPost
from catalog.forms import ProductForm, ProductVisibilityForm
from .forms import SellerProfileForm
from user_profile.access import AuthorRequiredMixin
from user_profile.views import LoginView as SellerLoginView
from .models import SellerProfile
from .recent import remember_seller


class SellerAccessMixin(AuthorRequiredMixin):
    pass


class AuthorDetailView(DetailView):
    template_name = "seller/seller.html"
    context_object_name = "author"

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        remember_seller(request, self.object.pk)
        return response

    def get_queryset(self):
        return get_user_model().objects.filter(is_active=True, is_author=True).select_related("seller_profile", "profile")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if not self.request.user.is_authenticated and not self.request.session.get("blog_viewer_id"):
            self.request.session["blog_viewer_id"] = uuid4().hex
        context["profile"] = getattr(self.object, "seller_profile", None) or SellerProfile(
            user=self.object,
        )
        context["products"] = Product.objects.filter(owner=self.object, is_active=True).select_related("category", "owner__seller_profile", "owner__profile").order_by("-created_at", "-pk")
        context["blog_posts"] = posts_with_activity(BlogPost.objects.filter(author=self.object, is_published=True), self.request.user)
        context["section"] = "blog" if self.request.GET.get("section") == "blog" else "products"
        context["public_mode"] = True
        context["hide_actions"] = True
        context["categories"] = Category.objects.all()
        return context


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
            )
        return profile

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["instance"] = self.profile
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            products=Product.objects.filter(owner=self.request.user).select_related("category", "owner__seller_profile", "owner__profile").order_by("-created_at", "-pk"),
            categories=Category.objects.all(),
            profile=self.profile,
            profile_form=context["form"],
            section=self.section,
        )
        context["blog_posts"] = posts_with_activity(BlogPost.objects.filter(author=self.request.user), self.request.user)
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


class SellerProductActionView(LoginRequiredMixin, PermissionRequiredMixin, View):
    http_method_names = ["post"]
    login_url = "login"

    @cached_property
    def product(self):
        return get_object_or_404(Product, pk=self.kwargs["pk"])

    def is_owner_author(self):
        return self.request.user.is_author and self.product.owner_id == self.request.user.pk

    def has_permission(self):
        return self.is_owner_author() or super().has_permission()


class ProductVisibilityView(SellerProductActionView):
    permission_required = "catalog.can_unpublish_product"

    def post(self, request, *args, **kwargs):
        product = self.product
        form = ProductVisibilityForm(request.POST, instance=product)
        if not form.is_valid():
            return HttpResponseBadRequest("Некорректный статус товара.")
        # Право модератора разрешает только снятие с публикации, не публикацию.
        if form.cleaned_data["is_active"] and not self.is_owner_author():
            raise PermissionDenied("Это право разрешает только отменять публикацию товара.")
        product.is_active = form.cleaned_data["is_active"]
        product.save(update_fields=["is_active", "updated_at"])
        if self.is_owner_author():
            return redirect("seller")
        return redirect("product_detail", slug=product.slug)


class ProductDeleteView(SellerProductActionView):
    permission_required = "catalog.delete_product"

    def post(self, request, *args, **kwargs):
        product = self.product
        if request.POST.get("confirm_delete") != "yes":
            return HttpResponseBadRequest("Подтвердите удаление товара.")
        owned = self.is_owner_author()
        product.delete()
        return redirect("seller" if owned else "home")
