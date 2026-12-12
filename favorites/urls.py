from django.urls import path

from . import views

urlpatterns = [
    path("favorites/<str:kind>/<int:pk>/", views.FavoriteUpdateView.as_view(), name="favorite_update"),
    path("favorites/", views.FavoritesView.as_view(), name="favorites"),
]
