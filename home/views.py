from django.views.generic import ListView
from django.core.paginator import Paginator
from uuid import uuid4

from catalog.models import Product
from blog.models import BlogPost


class HomeView(ListView):
    template_name = "home/index.html"
    context_object_name = "products"
    paginate_by = 20

    def get_queryset(self):
        return Product.objects.filter(is_active=True).select_related("category", "owner__seller_profile").order_by("-created_at", "-pk")

    def paginate_queryset(self, queryset, page_size):
        # Сохраняем обработку неверного номера страницы через get_page().
        paginator = self.get_paginator(queryset, page_size)
        page = paginator.get_page(self.request.GET.get("page"))
        return paginator, page, page.object_list, page.has_other_pages()

    def get_context_data(self, **kwargs):
        if not self.request.user.is_authenticated and not self.request.session.get("blog_viewer_id"):
            self.request.session["blog_viewer_id"] = uuid4().hex
        context = super().get_context_data(**kwargs)
        page = context["page_obj"]
        context["products"] = page
        context["page_numbers"] = page.paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1)
        posts = BlogPost.objects.filter(is_published=True).select_related("author__seller_profile").order_by("-created_at", "-pk")
        blog_page = Paginator(posts, 20).get_page(self.request.GET.get("blog_page"))
        context["blog_posts"] = blog_page
        context["blog_page_numbers"] = blog_page.paginator.get_elided_page_range(blog_page.number, on_each_side=2, on_ends=1)
        context["section"] = "blog" if self.request.GET.get("section") == "blog" else "products"
        return context
