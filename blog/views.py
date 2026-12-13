from common.service_responses import service_errors
from .services.posts import save_post, delete_post
from .services.activity import count_post_view
from .services.comments import add_comment, like_comment, reply_to_comment, delete_comment
from user_profile.access import AuthorRequiredMixin

from django.http import HttpResponseBadRequest, JsonResponse
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.urls import reverse
from django.views.generic import CreateView, UpdateView, DetailView
from django.core.paginator import Paginator
from uuid import uuid4
from django.template.loader import render_to_string

from .forms import BlogPostForm, CommentForm
from .models import BlogPost, Comment
from .queries import posts_with_activity, comments_with_likes
from .counts import compact_count


class BlogPostFormMixin(AuthorRequiredMixin):
    """Объединяет права автора, форму поста и возврат в блог кабинета."""
    login_url = "seller_login"
    template_name = "blog/post_form.html"
    form_class = BlogPostForm

    def get_success_url(self):
        """Возвращает адрес кабинета с открытым разделом блога."""
        return reverse("seller") + "?section=blog"


class BlogPostCreateView(BlogPostFormMixin, CreateView):
    """Обрабатывает создание поста через форму автора."""
    def form_valid(self, form):
        """Передаёт проверенный пост сервису и возвращает автора в его блог."""
        self.object = save_post(self.request.user, form.save(commit=False))
        return redirect(self.get_success_url())


class BlogPostUpdateView(BlogPostFormMixin, UpdateView):
    """Позволяет редактировать только собственные черновики."""
    def form_valid(self, form):
        """Сохраняет черновик или публикует его через сервис, затем возвращает в блог."""
        self.object = save_post(self.request.user, form.save(commit=False))
        return redirect(self.get_success_url())

    extra_context = {"editing": True}

    def get_queryset(self):
        """Исключает чужие и уже опубликованные посты из редактора."""
        return BlogPost.objects.filter(author=self.request.user, is_published=False)


class BlogPostDeleteView(AuthorRequiredMixin, View):
    """Принимает подтверждённое удаление собственного поста автора."""
    login_url = "seller_login"
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        """Проверяет владельца и подтверждение, затем удаляет пост через сервис."""
        post = get_object_or_404(BlogPost, pk=kwargs["pk"], author=request.user)
        if request.POST.get("confirm_delete") != "yes":
            return HttpResponseBadRequest("Подтвердите удаление поста.")
        delete_post(request.user, post)
        return redirect(reverse("seller") + "?section=blog")


class PostViewCountView(View):
    """Принимает запрос учёта просмотра от вошедшего пользователя или гостя."""
    http_method_names = ["post"]

    @service_errors
    def post(self, request, *args, **kwargs):
        """Получает идентификатор посетителя из аккаунта или сессии и возвращает результат учёта."""
        if request.user.is_authenticated:
            viewer_key = f"user:{request.user.pk}"
        else:
            guest_id = request.session.get("blog_viewer_id")
            if not guest_id:
                return JsonResponse({"error": "Откройте ленту, чтобы начать сессию."}, status=400)
            viewer_key = f"guest:{guest_id}"

        return JsonResponse(count_post_view(request.user, kwargs["pk"], viewer_key))


class BlogPostDetailView(DetailView):
    """Показывает опубликованный пост, комментарии и форму нового комментария."""
    template_name = "blog/post_detail.html"
    context_object_name = "post"

    def get_queryset(self):
        """Выбирает только опубликованные посты с подготовленными счётчиками активности."""
        return posts_with_activity(BlogPost.objects.filter(is_published=True).select_related("author__profile"), self.request.user)

    def get_context_data(self, **kwargs):
        """Готовит страницу корневых комментариев и идентификатор гостя для учёта просмотров."""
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

    @service_errors
    def post(self, request, *args, **kwargs):
        """Проверяет форму комментария и возвращает новую ветку в JSON либо переход к комментарию."""
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.path, login_url=reverse("login"))
        self.object = self.get_object()
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = add_comment(request.user, self.object.pk, form.cleaned_data["content"])
            if request.headers.get("Accept") == "application/json":
                return JsonResponse(comment_thread_payload(request, comment.pk))
            return redirect(reverse("blog:detail", args=[self.object.pk]) + f"#comment-{comment.pk}")
        if request.headers.get("Accept") == "application/json":
            return JsonResponse({"error": " ".join(str(error) for errors in form.errors.values() for error in errors)}, status=400)
        return self.render_to_response(self.get_context_data(comment_form=form), status=400)


class CommentLikeView(View):
    """Обрабатывает лайк комментария без перезагрузки страницы."""
    @service_errors
    def post(self, request, pk):
        """Проверяет вход и действие, затем возвращает состояние лайка и счётчик."""
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в аккаунт, чтобы поставить лайк."}, status=401)
        action = request.POST.get("action")
        if action not in ("add", "remove"):
            return JsonResponse({"error": "Некорректное действие."}, status=400)
        count = like_comment(request.user, pk, action)
        return JsonResponse({"liked": action == "add", "count": count, "formatted_count": compact_count(count)})


def comment_thread_payload(request, thread_id, open_replies=False):
    """Собирает HTML одной ветки и актуальный счётчик комментариев для ответа JavaScript."""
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
    """Загружает ответы выбранной ветки по запросу пользователя."""
    def get(self, request, pk):
        """Возвращает HTML ветки с раскрытыми ответами."""
        return JsonResponse(comment_thread_payload(request, pk, open_replies=True))


class CommentReplyView(View):
    """Принимает ответ на конкретный комментарий опубликованного поста."""
    @service_errors
    def post(self, request, pk):
        """Проверяет текст, создаёт ответ через сервис и указывает, к какой реплике прокрутить страницу."""
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в аккаунт, чтобы ответить."}, status=401)
        form = CommentForm(request.POST)
        if not form.is_valid():
            return JsonResponse({"error": " ".join(str(error) for errors in form.errors.values() for error in errors)}, status=400)
        reply = reply_to_comment(request.user, pk, form.cleaned_data["content"])
        result = comment_thread_payload(request, reply.thread_id, open_replies=True)
        result["focus_id"] = reply.pk
        return JsonResponse(result)


class CommentDeleteView(View):
    """Обрабатывает подтверждённое мягкое удаление комментария или ответа."""
    @service_errors
    def post(self, request, pk):
        """Проверяет вход и подтверждение, вызывает сервис и обновляет либо убирает пустую ветку."""
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в аккаунт."}, status=401)
        if request.POST.get("confirm_delete") != "yes":
            return JsonResponse({"error": "Подтвердите удаление комментария."}, status=400)
        root_id = delete_comment(request.user, pk)
        result = comment_thread_payload(request, root_id, open_replies=True)
        root = Comment.objects.get(pk=root_id)
        result["remove_thread"] = root.is_deleted and not root.replies.filter(is_deleted=False).exists()
        return JsonResponse(result)
