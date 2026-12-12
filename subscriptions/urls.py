from django.urls import path
from .views import SubscriptionsView, SubscriptionUpdateView

app_name = "subscriptions"
urlpatterns = [
    path("subscriptions/", SubscriptionsView.as_view(), name="index"),
    path("subscriptions/authors/<int:pk>/", SubscriptionUpdateView.as_view(), name="update"),
]
