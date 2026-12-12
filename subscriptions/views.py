from blog.queries import posts_with_activity
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.db.models import Q
from urllib.parse import urlencode
from django.shortcuts import get_object_or_404
from django.views import View
from django.views.generic import TemplateView
from blog.models import BlogPost
from catalog.models import Product
from .models import AuthorSubscription


class SubscriptionsView(TemplateView):
    template_name = "subscriptions/subscriptions.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = self.request.GET.get("q", "").strip()
        following = AuthorSubscription.objects.none()
        if self.request.user.is_authenticated:
            following = AuthorSubscription.objects.filter(
                user=self.request.user, author__is_active=True, author__is_author=True,
            )
        authors = list(following.select_related("author__profile"))
        author_ids = following.values("author_id")
        products = Product.objects.filter(is_active=True, owner_id__in=author_ids).select_related(
            "category", "owner__profile",
        ).order_by("-created_at", "-pk")
        posts = BlogPost.objects.filter(is_published=True, author_id__in=author_ids).select_related(
            "author__profile",
        ).order_by("-created_at", "-pk")
        found_authors = following.none()
        if query:
            products = products.filter(Q(name__icontains=query) | Q(description__icontains=query) | Q(owner__profile__nickname__icontains=query) | Q(owner__profile__display_name__icontains=query))
            posts = posts.filter(Q(title__icontains=query) | Q(content__icontains=query))
            found_authors = following.filter(Q(author__profile__nickname__icontains=query) | Q(author__profile__display_name__icontains=query)).select_related("author__profile")
        product_page = Paginator(products, 20).get_page(self.request.GET.get("page"))
        blog_page = Paginator(posts_with_activity(posts, self.request.user), 20).get_page(self.request.GET.get("blog_page"))
        context.update(
            followed_authors=[entry.author for entry in authors[:10]],
            all_followed_authors=[entry.author for entry in authors],
            show_all_authors=len(authors) > 10,
            products=product_page, page_obj=product_page, blog_posts=blog_page,
            page_numbers=product_page.paginator.get_elided_page_range(product_page.number, on_each_side=2, on_ends=1),
            blog_page_numbers=blog_page.paginator.get_elided_page_range(blog_page.number, on_each_side=2, on_ends=1),
            product_query_prefix=urlencode({"q": query}) + "&page=", blog_query_prefix=urlencode({"q": query, "section": "blog"}) + "&blog_page=",
            search_query=query, found_authors=found_authors,
            empty_blog_message="В избранном пока нет постов.", empty_blog_align_left=True,
            section="blog" if self.request.GET.get("section") == "blog" else "products",
            tabs_label="Разделы подписок",
        )
        return context


class SubscriptionUpdateView(View):
    def post(self, request, pk):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в аккаунт, чтобы подписаться на автора."}, status=401)
        action = request.POST.get("action")
        if action not in ("subscribe", "unsubscribe"):
            return JsonResponse({"error": "Некорректное действие."}, status=400)
        if pk == request.user.pk:
            return JsonResponse({"error": "Нельзя подписаться на самого себя."}, status=400)
        if action == "subscribe":
            author = get_object_or_404(get_user_model(), pk=pk, is_active=True, is_author=True)
            AuthorSubscription.objects.get_or_create(user=request.user, author=author)
        else:
            AuthorSubscription.objects.filter(user=request.user, author_id=pk).delete()
        count = AuthorSubscription.objects.filter(author_id=pk, user__is_active=True).count()
        return JsonResponse({"subscribed": action == "subscribe", "subscribers_count": count})
