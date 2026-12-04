from django.urls import path

from . import views

app_name = "product_info"

urlpatterns = [
    path("<slug:slug>/", views.ProductDetailView.as_view(), name="detail"),
]
