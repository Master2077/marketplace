from django.urls import path

from . import views

urlpatterns = [
    path("authors/<int:pk>/", views.AuthorDetailView.as_view(), name="author_detail"),
    path("seller/", views.SellerView.as_view(), name="seller"),
    path("seller/login/", views.SellerLoginView.as_view(), name="seller_login"),
    path("seller/products/add/", views.ProductCreateView.as_view(), name="seller_product_create"),
    path("seller/products/<int:pk>/visibility/", views.ProductVisibilityView.as_view(), name="seller_product_visibility"),
    path("seller/products/<int:pk>/delete/", views.ProductDeleteView.as_view(), name="seller_product_delete"),
]
