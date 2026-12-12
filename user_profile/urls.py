from django.urls import path
from django.views.generic import RedirectView

from . import views

urlpatterns = [
    path("register/check-email/", RedirectView.as_view(pattern_name="register"), name="email_confirmation_pending"),
    path("register/confirm/<str:token>/", RedirectView.as_view(url="/register/"), name="confirm_email"),
    path("register/", views.RegisterView.as_view(), name="register"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("profile/", views.ProfileView.as_view(), name="user_profile"),
]
