from django.urls import path

from . import views

urlpatterns = [
    path("orders/cart/add/<int:pk>/", views.CartAddView.as_view(), name="cart_add"),
    path("orders/cart/<int:pk>/", views.CartUpdateView.as_view(), name="cart_update"),
    path("orders/", views.OrdersView.as_view(), name="orders"),
]
