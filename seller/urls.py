from django.urls import path
from django.contrib.auth.views import LoginView

from . import views

urlpatterns = [
    path("seller/", views.seller, name="seller"),
    path("seller/login/", LoginView.as_view(template_name="seller/login.html", next_page="seller"), name="seller_login"),
    path("seller/products/add/", views.product_create, name="seller_product_create"),
    path("seller/products/<int:pk>/visibility/", views.product_visibility, name="seller_product_visibility"),
    path("seller/products/<int:pk>/delete/", views.product_delete, name="seller_product_delete"),
]
