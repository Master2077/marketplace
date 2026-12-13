from catalog.cache import home_product_page
from blog.queries import posts_with_activity
from django.views.generic import ListView
from django.core.paginator import Paginator
from uuid import uuid4
from urllib.parse import urlencode
from django.db.models import Q
from seller.recent import get_recent_sellers
from user_profile.models import UserProfile
from subscriptions.models import AuthorSubscription

from catalog.models import Product
from blog.models import BlogPost


class HomeView(ListView):
    """Показывает главную ленту товаров и постов, поиск и персональные блоки пользователя."""
    template_name = "home/index.html"
    context_object_name = "products"
    paginate_by = 20

    def get_queryset(self):
        """Выбирает активные товары и при необходимости ищет по товару и профилю продавца."""
        self.search_query = self.request.GET.get("q", "").strip()
        products = Product.objects.filter(is_active=True)
        if self.search_query:
            products = products.filter(
                Q(name__icontains=self.search_query)
                | Q(description__icontains=self.search_query)
                | Q(owner__profile__nickname__icontains=self.search_query)
                | Q(owner__profile__display_name__icontains=self.search_query)
            )
        return products.select_related("category", "owner__seller_profile", "owner__profile").order_by("-created_at", "-pk")

    def paginate_queryset(self, queryset, page_size):
        """Использует кэш ID для общей ленты; результаты поиска разбивает на страницы без кэша."""
        if not self.search_query:
            page = home_product_page(self.request.GET.get("page"), page_size)
            return page.paginator, page, page.object_list, page.has_other_pages()
        # Поиск не кэшируется. Неверный номер страницы обрабатывает get_page().
        paginator = self.get_paginator(queryset, page_size)
        page = paginator.get_page(self.request.GET.get("page"))
        return paginator, page, page.object_list, page.has_other_pages()

    def get_context_data(self, **kwargs):
        """Готовит обе ленты, историю авторов, подписки и ссылки переключения страниц."""
        if not self.request.user.is_authenticated and not self.request.session.get("blog_viewer_id"):
            self.request.session["blog_viewer_id"] = uuid4().hex
        context = super().get_context_data(**kwargs)
        context["search_query"] = self.search_query
        context["product_query_prefix"] = urlencode({"q": self.search_query}) + "&page="
        context["blog_query_prefix"] = urlencode({"q": self.search_query, "section": "blog"}) + "&blog_page="
        context["recent_sellers"] = get_recent_sellers(self.request)
        context["home_subscriptions"] = (
            AuthorSubscription.objects.filter(
                user=self.request.user, author__is_active=True, author__is_author=True,
            ).select_related("author__profile").order_by("-created_at", "-pk")
            if self.request.user.is_authenticated else AuthorSubscription.objects.none()
        )
        context["found_sellers"] = UserProfile.objects.filter(
            Q(nickname__icontains=self.search_query) | Q(display_name__icontains=self.search_query),
            user__is_active=True, user__is_author=True,
        ).select_related("user").order_by("nickname", "pk") if self.search_query else UserProfile.objects.none()
        page = context["page_obj"]
        context["products"] = page
        context["page_numbers"] = page.paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1)
        posts = BlogPost.objects.filter(is_published=True).select_related("author__seller_profile", "author__profile").order_by("-created_at", "-pk")
        if self.search_query:
            posts = posts.filter(
                Q(title__icontains=self.search_query)
                | Q(content__icontains=self.search_query)
            )
        blog_page = Paginator(posts_with_activity(posts, self.request.user), 20).get_page(self.request.GET.get("blog_page"))
        context["blog_posts"] = blog_page
        context["blog_page_numbers"] = blog_page.paginator.get_elided_page_range(blog_page.number, on_each_side=2, on_ends=1)
        context["section"] = "blog" if self.request.GET.get("section") == "blog" else "products"
        return context
