from django.urls import path

from .views import BlogPostCreateView, BlogPostUpdateView, BlogPostDeleteView, PostViewCountView

app_name = "blog"

urlpatterns = [
    path("blog/<int:pk>/view/", PostViewCountView.as_view(), name="count_view"),
    path("seller/blog/add/", BlogPostCreateView.as_view(), name="create"),
    path("seller/blog/<int:pk>/edit/", BlogPostUpdateView.as_view(), name="edit"),
    path("seller/blog/<int:pk>/delete/", BlogPostDeleteView.as_view(), name="delete"),
]
