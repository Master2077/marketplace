from catalog.cache import get_categories
from catalog.services import save_product, is_product_owner, set_product_visibility, delete_product
from blog.queries import posts_with_activity
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.auth import get_user_model
from uuid import uuid4
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils.functional import cached_property
from django.views import View
from django.views.generic import CreateView, FormView, DetailView

from catalog.models import Product
from blog.models import BlogPost
from catalog.forms import ProductForm, ProductVisibilityForm
from .forms import SellerProfileForm
from user_profile.access import AuthorRequiredMixin
from user_profile.views import LoginView as SellerLoginView
from .models import SellerProfile
from .recent import remember_seller


class SellerAccessMixin(AuthorRequiredMixin):
    """Обозначает страницы кабинета, доступные только пользователям со статусом автора."""
    pass


class AuthorDetailView(DetailView):
    """Показывает публичную страницу автора без черновиков и элементов управления."""
    template_name = "seller/seller.html"
    context_object_name = "author"

    def get(self, request, *args, **kwargs):
        """После успешного открытия страницы добавляет автора в историю посетителя."""
        response = super().get(request, *args, **kwargs)
        remember_seller(request, self.object.pk)
        return response

    def get_queryset(self):
        """Разрешает публичный просмотр только активных аккаунтов со статусом автора."""
        return get_user_model().objects.filter(is_active=True, is_author=True).select_related("seller_profile", "profile")

    def get_context_data(self, **kwargs):
        """Готовит общедоступный профиль, активные товары, опубликованный блог и категории."""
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
        context["categories"] = get_categories()
        return context


class SellerView(SellerAccessMixin, FormView):
    """Показывает кабинет автора и принимает изменения его профиля."""
    template_name = "seller/seller.html"
    form_class = SellerProfileForm
    prefix = "profile"
    success_url = reverse_lazy("seller")

    @property
    def section(self):
        """Определяет выбранный раздел кабинета: товары или блог."""
        return "blog" if self.request.GET.get("section") == "blog" else "products"

    def get_success_url(self):
        """После сохранения возвращает в тот же раздел кабинета."""
        url = super().get_success_url()
        return f"{url}?section=blog" if self.section == "blog" else url

    @cached_property
    def profile(self):
        """Получает профиль автора или подготавливает ещё не сохранённый профиль."""
        profile = SellerProfile.objects.filter(user=self.request.user).first()
        if profile is None:
            profile = SellerProfile(
                user=self.request.user,
            )
        return profile

    def get_form_kwargs(self):
        """Привязывает форму к профилю текущего автора."""
        kwargs = super().get_form_kwargs()
        kwargs["instance"] = self.profile
        return kwargs

    def get_context_data(self, **kwargs):
        """Готовит собственные товары, включая скрытые, посты, черновики и форму профиля."""
        context = super().get_context_data(**kwargs)
        context.update(
            products=Product.objects.filter(owner=self.request.user).select_related("category", "owner__seller_profile", "owner__profile").order_by("-created_at", "-pk"),
            categories=get_categories(),
            profile=self.profile,
            profile_form=context["form"],
            section=self.section,
        )
        context["blog_posts"] = posts_with_activity(BlogPost.objects.filter(author=self.request.user), self.request.user)
        return context

    def form_valid(self, form):
        """Сохраняет проверенную составную форму и выполняет возврат в кабинет."""
        form.save()
        return super().form_valid(form)


class ProductCreateView(SellerAccessMixin, CreateView):
    """Показывает автору форму создания нового товара."""
    template_name = "seller/product_form.html"
    form_class = ProductForm
    success_url = reverse_lazy("seller")

    def form_valid(self, form):
        """Сохраняет товар через сервис с текущим автором в качестве владельца."""
        self.object = save_product(self.request.user, form.save(commit=False))
        return redirect(self.get_success_url())


class SellerProductActionView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Объединяет проверку входа, владельца и отдельного права модерации товара."""
    http_method_names = ["post"]
    login_url = "login"

    @cached_property
    def product(self):
        """Один раз загружает товар из URL или возвращает ошибку 404."""
        return get_object_or_404(Product, pk=self.kwargs["pk"])

    def is_owner_author(self):
        """Проверяет принадлежность товара текущему автору через общий сервис."""
        return is_product_owner(self.request.user, self.product)

    def has_permission(self):
        """Разрешает действие владельцу-автору либо пользователю с требуемым правом."""
        return self.is_owner_author() or super().has_permission()


class ProductVisibilityView(SellerProductActionView):
    """Изменяет публикацию товара с отдельными ограничениями для модератора."""
    permission_required = "catalog.can_unpublish_product"

    def post(self, request, *args, **kwargs):
        """Проверяет флаг видимости, вызывает сервис и выбирает страницу возврата."""
        product = self.product
        form = ProductVisibilityForm(request.POST, instance=product)
        if not form.is_valid():
            return HttpResponseBadRequest("Некорректный статус товара.")
        set_product_visibility(request.user, product, form.cleaned_data["is_active"])
        if self.is_owner_author():
            return redirect("seller")
        return redirect("product_detail", slug=product.slug)


class ProductDeleteView(SellerProductActionView):
    """Удаляет товар владельца или модератора после явного подтверждения."""
    permission_required = "catalog.delete_product"

    def post(self, request, *args, **kwargs):
        """Требует подтверждение удаления и возвращает владельца в кабинет, а модератора на главную."""
        product = self.product
        if request.POST.get("confirm_delete") != "yes":
            return HttpResponseBadRequest("Подтвердите удаление товара.")
        owned = self.is_owner_author()
        delete_product(request.user, product)
        return redirect("seller" if owned else "home")
