from django.urls import path

from .views import BlogPostCreateView, BlogPostUpdateView, BlogPostDeleteView, PostViewCountView, BlogPostDetailView, CommentLikeView, CommentThreadView, CommentReplyView, CommentDeleteView

app_name = "blog"

urlpatterns = [
    path("blog/comments/<int:pk>/replies/", CommentThreadView.as_view(), name="comment_thread"),
    path("blog/comments/<int:pk>/reply/", CommentReplyView.as_view(), name="comment_reply"),
    path("blog/comments/<int:pk>/delete/", CommentDeleteView.as_view(), name="comment_delete"),
    path("blog/<int:pk>/", BlogPostDetailView.as_view(), name="detail"),
    path("blog/comments/<int:pk>/like/", CommentLikeView.as_view(), name="comment_like"),
    path("blog/<int:pk>/view/", PostViewCountView.as_view(), name="count_view"),
    path("seller/blog/add/", BlogPostCreateView.as_view(), name="create"),
    path("seller/blog/<int:pk>/edit/", BlogPostUpdateView.as_view(), name="edit"),
    path("seller/blog/<int:pk>/delete/", BlogPostDeleteView.as_view(), name="delete"),
]
