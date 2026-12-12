from user_profile.access import AuthorRequiredMixin
from datetime import timedelta

from django.http import HttpResponseBadRequest, JsonResponse
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.urls import reverse
from django.views.generic import CreateView, UpdateView, DetailView
from django.core.paginator import Paginator
from uuid import uuid4
from django.template.loader import render_to_string

from .forms import BlogPostForm, CommentForm
from .models import BlogPost, PostView, Comment, CommentLike
from .queries import posts_with_activity, comments_with_likes
from .counts import compact_count
from .notifications import queue_view_notifications


class BlogPostFormMixin(AuthorRequiredMixin):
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


class BlogPostDeleteView(AuthorRequiredMixin, View):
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


class BlogPostDetailView(DetailView):
    template_name = "blog/post_detail.html"
    context_object_name = "post"

    def get_queryset(self):
        return posts_with_activity(BlogPost.objects.filter(is_published=True).select_related("author__profile"), self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if not self.request.user.is_authenticated and not self.request.session.get("blog_viewer_id"):
            self.request.session["blog_viewer_id"] = uuid4().hex
        comments = comments_with_likes(self.request.user).filter(post=self.object, thread__isnull=True).filter(Q(is_deleted=False) | Q(replies_count__gt=0)).order_by("-created_at", "-pk")
        page = Paginator(comments, 30).get_page(self.request.GET.get("page"))
        context.update(
            comment_form=kwargs.get("comment_form", CommentForm()), comments=page, page_obj=page,
            page_numbers=page.paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1),
            post_detail=True, hide_actions=True,
        )
        return context

    def post(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.path, login_url=reverse("login"))
        self.object = self.get_object()
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.user = request.user
            comment.post = self.object
            comment.save()
            if request.headers.get("Accept") == "application/json":
                return JsonResponse(comment_thread_payload(request, comment.pk))
            return redirect(reverse("blog:detail", args=[self.object.pk]) + f"#comment-{comment.pk}")
        if request.headers.get("Accept") == "application/json":
            return JsonResponse({"error": " ".join(str(error) for errors in form.errors.values() for error in errors)}, status=400)
        return self.render_to_response(self.get_context_data(comment_form=form), status=400)


class CommentLikeView(View):
    def post(self, request, pk):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в аккаунт, чтобы поставить лайк."}, status=401)
        action = request.POST.get("action")
        if action not in ("add", "remove"):
            return JsonResponse({"error": "Некорректное действие."}, status=400)
        comment = get_object_or_404(Comment, pk=pk, post__is_published=True, is_deleted=False)
        if action == "add":
            CommentLike.objects.get_or_create(comment=comment, user=request.user)
        else:
            CommentLike.objects.filter(comment=comment, user=request.user).delete()
        count = CommentLike.objects.filter(comment=comment).count()
        return JsonResponse({"liked": action == "add", "count": count, "formatted_count": compact_count(count)})


def comment_thread_payload(request, thread_id, open_replies=False):
    thread = get_object_or_404(comments_with_likes(request.user), pk=thread_id, thread__isnull=True, post__is_published=True)
    replies = comments_with_likes(request.user).filter(thread=thread, is_deleted=False).order_by("created_at", "pk") if open_replies else []
    count = Comment.objects.filter(post_id=thread.post_id, is_deleted=False).count()
    return {
        "html": render_to_string("blog/includes/comment_thread.html", {
            "comment": thread, "post": thread.post, "replies": replies, "thread_open": open_replies,
        }, request=request),
        "thread_id": thread.pk, "comments_count": count, "formatted_comments": compact_count(count),
    }


class CommentThreadView(View):
    def get(self, request, pk):
        return JsonResponse(comment_thread_payload(request, pk, open_replies=True))


class CommentReplyView(View):
    def post(self, request, pk):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в аккаунт, чтобы ответить."}, status=401)
        form = CommentForm(request.POST)
        if not form.is_valid():
            return JsonResponse({"error": " ".join(str(error) for errors in form.errors.values() for error in errors)}, status=400)
        with transaction.atomic():
            target = get_object_or_404(Comment, pk=pk, is_deleted=False, post__is_published=True)
            root_id = target.thread_id or target.pk
            root = get_object_or_404(Comment.objects.select_for_update(), pk=root_id)
            # Адресат берётся из URL, а не из редактируемого текста или скрытого поля.
            target.refresh_from_db()
            if target.is_deleted:
                return JsonResponse({"error": "Этот комментарий уже удалён."}, status=409)
            reply = form.save(commit=False)
            reply.user = request.user
            reply.post_id = root.post_id
            reply.thread = root
            reply.reply_to = target
            reply.save()
        result = comment_thread_payload(request, root.pk, open_replies=True)
        result["focus_id"] = reply.pk
        return JsonResponse(result)


class CommentDeleteView(View):
    def post(self, request, pk):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в аккаунт."}, status=401)
        if request.POST.get("confirm_delete") != "yes":
            return JsonResponse({"error": "Подтвердите удаление комментария."}, status=400)
        with transaction.atomic():
            comment = get_object_or_404(
                Comment.objects.filter(Q(user=request.user) | Q(post__author=request.user)),
                pk=pk, post__is_published=True, is_deleted=False,
            )
            root_id = comment.thread_id or comment.pk
            Comment.objects.select_for_update().get(pk=root_id)
            # Удаляется выбранный текст; ответы других пользователей сохраняются.
            Comment.objects.filter(pk=comment.pk).update(is_deleted=True, content="")
            CommentLike.objects.filter(comment=comment).delete()
        result = comment_thread_payload(request, root_id, open_replies=True)
        root = Comment.objects.get(pk=root_id)
        result["remove_thread"] = root.is_deleted and not root.replies.filter(is_deleted=False).exists()
        return JsonResponse(result)
