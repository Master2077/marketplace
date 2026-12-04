from django.urls import path

from . import views

urlpatterns = [
    path("catalog/", views.CatalogView.as_view(), name="catalog"),
    path("catalog/product/<slug:slug>/", views.ProductDetailView.as_view(), name="product_detail"),
]
