from django.contrib.auth import login, logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView as DjangoLoginView
from django.http import JsonResponse, HttpResponseRedirect
from django.db import IntegrityError, transaction
from django.db.models.functions import Lower, Trim
from users.models import CustomUser
from django.urls import reverse_lazy
from django.views.generic import FormView
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from .forms import LoginForm, RegistrationForm, LogoutForm, ProfileForm
from .email_confirmation import (SESSION_KEY, current_code, send_registration_code, verify_registration_code, resend_wait_seconds)
from .emails import send_welcome_email
from favorites.models import FavoriteProduct, FavoritePost
from subscriptions.models import AuthorSubscription


class LoginView(DjangoLoginView):
    template_name = "user_profile/login.html"
    next_page = "user_profile"
    authentication_form = LoginForm

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.request.headers.get("Accept") == "application/json":
            return JsonResponse({"redirect_url": response.url})
        return response

    def form_invalid(self, form):
        if self.request.headers.get("Accept") == "application/json":
            return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
        return super().form_invalid(form)


class ProfileView(LoginRequiredMixin, FormView):
    login_url = "login"
    template_name = "user_profile/profile.html"
    form_class = ProfileForm
    prefix = "profile"
    success_url = reverse_lazy("user_profile")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["instance"] = self.request.user.profile
        return kwargs

    def form_valid(self, form):
        form.save()
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["profile"] = self.request.user.profile
        context["profile_form"] = context["form"]
        user = self.request.user
        context.update(
            subscriptions_count=AuthorSubscription.objects.filter(user=user, author__is_active=True, author__is_author=True).count(),
            favorites_count=FavoriteProduct.objects.filter(user=user).count() + FavoritePost.objects.filter(user=user).count(),
            purchases_count=0, reviews_count=0,
        )
        if user.is_author:
            context.update(
                subscribers_count=AuthorSubscription.objects.filter(author=user, user__is_active=True).count(),
                likes_count=FavoriteProduct.objects.filter(product__owner=user).exclude(user=user).count()
                + FavoritePost.objects.filter(post__author=user).exclude(user=user).count(),
            )
        return context


@method_decorator(never_cache, name="dispatch")
class RegisterView(FormView):
    template_name = "user_profile/register.html"
    form_class = RegistrationForm
    success_url = reverse_lazy("user_profile")
    steps = (
        ("Знакомство", ("display_name", "username", "email")),
        ("Подтверждение почты", ("confirmation_code",)),
        ("Номер телефона", ("phone_number",)),
        ("Дата рождения", ("birth_date",)),
        ("Пароль", ("password1", "password2")),
    )

    def get(self, request, *args, **kwargs):
        if request.headers.get("X-Registration-CSRF") == "refresh":
            return JsonResponse({"csrf_token": get_token(request)})
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["steps"] = [{"title": title, "fields": [context["form"][name] for name in names]} for title, names in self.steps]
        context["registration_restart"] = self.request.session.pop("registration_restart", False)
        return context

    def post(self, request, *args, **kwargs):
        if request.headers.get("Accept") != "application/json":
            # Пошаговая форма работает через JS. Обычный POST (в том числе
            # из старой вкладки) не должен оставлять POST-документ в истории.
            request.session["registration_restart"] = True
            return HttpResponseRedirect(reverse_lazy("register"), status=303)
        if request.headers.get("X-Registration-Step") is not None:
            try:
                step = int(request.headers["X-Registration-Step"])
                if step not in range(len(self.steps)):
                    raise ValueError
            except ValueError:
                return JsonResponse({"error": "Некорректный шаг регистрации."}, status=400)
            form = self.get_form()
            errors = form.errors.get_json_data()
            selected = {name: errors[name] for name in self.steps[step][1] if name in errors}
            if not selected:
                email = form.cleaned_data.get("email")
                if not email:
                    selected = {"email": errors.get("email", [{"message": "Введите электронную почту."}])}
                elif step == 0 or request.headers.get("X-Registration-Resend") == "yes":
                    message = send_registration_code(request, email, resend=request.headers.get("X-Registration-Resend") == "yes")
                    if message:
                        selected = {"confirmation_code" if step == 1 else "email": [{"message": message}]}
                elif step == 1:
                    message = verify_registration_code(request, email, form.cleaned_data.get("confirmation_code", ""))
                    if message:
                        selected = {"confirmation_code": [{"message": message}]}
                else:
                    state = current_code(request, email)
                    if state is None or not state.verified:
                        selected = {"confirmation_code": [{"message": "Подтвердите почту: введите действующий код из письма."}]}
            return JsonResponse({
                "errors": selected,
                "resend_wait": resend_wait_seconds(request, request.POST.get("email", "").strip().lower()),
            }, status=400 if selected else 200)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        if self.request.headers.get("Accept") == "application/json":
            return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
        return super().form_invalid(form)

    def form_valid(self, form):
        try:
            with transaction.atomic():
                state = current_code(self.request, form.cleaned_data["email"], lock=True)
                if state is None or not state.verified:
                    form.add_error("confirmation_code", "Подтвердите почту: введите действующий код из письма.")
                    return self.form_invalid(form)
                user = form.save()
                state.delete()
                transaction.on_commit(lambda: send_welcome_email(user.email))
        except IntegrityError:
            # Другой запрос мог занять email между проверкой и сохранением.
            email = form.cleaned_data.get("email")
            if email and CustomUser.objects.annotate(normalized_email=Lower(Trim("email"))).filter(normalized_email=email).exists():
                form.add_error("email", form.duplicate_email_message)
                return self.form_invalid(form)
            raise
        self.request.session.pop(SESSION_KEY, None)
        login(self.request, user, backend="django.contrib.auth.backends.ModelBackend")
        if self.request.headers.get("Accept") == "application/json":
            return JsonResponse({"redirect_url": str(self.success_url)})
        return super().form_valid(form)


class LogoutView(FormView):
    http_method_names = ["post", "options"]
    form_class = LogoutForm
    success_url = reverse_lazy("home")

    def form_valid(self, form):
        logout(self.request)
        return super().form_valid(form)
