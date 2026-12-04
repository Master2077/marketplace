from django.contrib.auth.mixins import LoginRequiredMixin
from datetime import timedelta

from django.http import HttpResponseBadRequest, JsonResponse
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.urls import reverse
from django.views.generic import CreateView, UpdateView

from .forms import BlogPostForm
from .models import BlogPost, PostView
from .notifications import queue_view_notifications


class BlogPostFormMixin(LoginRequiredMixin):
    login_url = "seller_login"
    template_name = "blog/post_form.html"
    form_class = BlogPostForm

    def get_success_url(self):
        return reverse("seller") + "?section=blog"


class BlogPostCreateView(BlogPostFormMixin, CreateView):
    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)


class BlogPostUpdateView(BlogPostFormMixin, UpdateView):
    extra_context = {"editing": True}

    def get_queryset(self):
        return BlogPost.objects.filter(author=self.request.user, is_published=False)


class BlogPostDeleteView(LoginRequiredMixin, View):
    login_url = "seller_login"
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        post = get_object_or_404(BlogPost, pk=kwargs["pk"], author=request.user)
        if request.POST.get("confirm_delete") != "yes":
            return HttpResponseBadRequest("Подтвердите удаление поста.")
        post.delete()
        return redirect(reverse("seller") + "?section=blog")


class PostViewCountView(View):
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            viewer_key = f"user:{request.user.pk}"
        else:
            guest_id = request.session.get("blog_viewer_id")
            if not guest_id:
                return JsonResponse({"error": "Откройте ленту, чтобы начать сессию."}, status=400)
            viewer_key = f"guest:{guest_id}"

        # Блокируем пост до завершения учёта: параллельные запросы не
        # смогут одновременно засчитать повторный просмотр в PostgreSQL.
        with transaction.atomic():
            post = get_object_or_404(
                BlogPost.objects.select_for_update(), pk=kwargs["pk"], is_published=True,
            )
            if request.user.is_authenticated and post.author_id == request.user.pk:
                return JsonResponse({"counted": False, "views_count": post.views_count})
            now = timezone.now()
            visit, created = PostView.objects.get_or_create(
                post=post, viewer_key=viewer_key, defaults={"last_viewed_at": now},
            )
            counted = created or visit.last_viewed_at <= now - timedelta(hours=24)
            if counted:
                if not created:
                    visit.last_viewed_at = now
                    visit.save(update_fields=["last_viewed_at"])
                BlogPost.objects.filter(pk=post.pk).update(views_count=F("views_count") + 1)
                post.refresh_from_db(fields=["views_count"])
            queue_view_notifications(post)
        return JsonResponse({"counted": counted, "views_count": post.views_count})
