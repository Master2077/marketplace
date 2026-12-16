from django.urls import path
from django.views.generic import RedirectView

from . import views
from .recovery_views import RecoveryView
from .public_views import PublicProfileView
from users.ban_views import AccountBanView, BanStatusView

urlpatterns = [
    path("accounts/<int:pk>/ban/", AccountBanView.as_view(), name="account_ban"),
    path("accounts/ban-status/", BanStatusView.as_view(), name="account_ban_status"),
    path("profiles/<int:pk>/", PublicProfileView.as_view(), name="public_profile"),
    path("login/recovery/", RecoveryView.as_view(), name="recover_access"),
    path("register/check-email/", RedirectView.as_view(pattern_name="register"), name="email_confirmation_pending"),
    path("register/confirm/<str:token>/", RedirectView.as_view(url="/register/"), name="confirm_email"),
    path("register/", views.RegisterView.as_view(), name="register"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("profile/", views.ProfileView.as_view(), name="user_profile"),
]
