from django.views.generic import TemplateView


class ProfileView(TemplateView):
    template_name = "user_profile/profile.html"
